"""Database tests for the parent portal (20261224000001_parent_portal).

An administrator invites a guardian only after the relationship to the child is verified (and
confirms the guardian's identity). The parent opens the single-use link, sets a password and gets
an active parent account attached to their profile. The family view then shows attendance as
context, upcoming sessions, reviewed work with feedback, goals and conversation starters — and
nothing for a child whose relationship has not been verified.
"""

from __future__ import annotations

import uuid
from datetime import date, timedelta

from support.admin_portal import (
    ORIGIN,
    admitted_application,
    build_admin_app,
    register_admin,
    register_teacher,
    sign_in_admin,
    sign_in_password_only,
)
from support.database_target import DatabaseTarget
from support.fixture_ledger import FixtureLedger

from app.infrastructure.database.connection import AsyncConnectionFactory
from app.modules.identity.infrastructure.in_memory import FakeIdentityProvider

PROJECT_TEMPLATE = "6a1c0f00-0000-4000-8000-000000000001"
PARENT_PASSWORD = "our family learns together"


def _csrf_headers(client) -> dict[str, str]:  # type: ignore[no-untyped-def]
    csrf = client.get("/api/v1/auth/csrf").json()["csrf_token"]
    return {"Origin": ORIGIN, "X-CSRF-Token": csrf}


def _verify_link(admin, h: dict[str, str], link_id: object) -> None:  # type: ignore[no-untyped-def]
    res = admin.post(
        f"/api/v1/admin/guardian-learner-links/{link_id}/decisions",
        json={
            "decision": "verified",
            "verification_method": "birth_cert",
            "evidence_summary": "Birth certificate seen at the office",
            "can_access_records": True,
            "can_pickup": True,
            "can_authorize_medical": False,
        },
        headers=h,
    )
    assert res.status_code == 200, res.text


def test_invitation_acceptance_and_family_view(
    ledger: FixtureLedger,
    database_target: DatabaseTarget,
    api_factory: AsyncConnectionFactory,
    portal_factory: AsyncConnectionFactory,
) -> None:
    _ = database_target
    provider = FakeIdentityProvider()
    admin_email = register_admin(ledger, provider, "246810")
    lead_id, lead_email = register_teacher(ledger, provider)
    prog_id = ledger.create_program("parent-portal", "open")
    prog_slug = str(ledger.scalar("SELECT slug FROM lms.programs WHERE id = %s", (prog_id,)))
    today = date.today()
    first = f"Zawadi{uuid.uuid4().hex[:4]}"
    sibling = f"Jabali{uuid.uuid4().hex[:4]}"
    parent_email = f"{first.lower()}-parent@example.test"

    with build_admin_app(api_factory, portal_factory, provider) as admin:
        h = sign_in_admin(admin, admin_email, "246810")
        klass = admin.post(
            f"/api/v1/admin/programs/{prog_id}/classes",
            json={"name": "Family Group", "lead_teacher_account_id": str(lead_id)},
            headers=h,
        ).json()
        app_id = admitted_application(admin, ledger, h, prog_slug, first)
        guardian_id = ledger.scalar(
            "SELECT matched_guardian_profile_id FROM lms.enrolment_applications WHERE id = %s",
            (app_id,),
        )
        learner_id = ledger.scalar(
            "SELECT matched_learner_profile_id FROM lms.enrolment_applications WHERE id = %s",
            (app_id,),
        )
        link_id = ledger.scalar(
            "SELECT id FROM lms.guardian_learner_links WHERE guardian_profile_id = %s",
            (guardian_id,),
        )

        # A second child with a link that stays pending: never visible to the parent.
        other = admin.post(
            "/api/v1/admin/learners",
            json={"first_name": sibling, "last_name": "Wanjiru", "date_of_birth": "2017-05-05"},
            headers=h,
        )
        sibling_id = uuid.UUID(other.json()["id"])
        ledger.register_learner_profile(sibling_id)
        pending = admin.post(
            "/api/v1/admin/guardian-learner-links",
            json={
                "guardian_profile_id": str(guardian_id),
                "learner_profile_id": str(sibling_id),
                "relationship": "parent",
                "authority_scope": "full_legal_guardian",
            },
            headers=h,
        )
        assert pending.status_code in (200, 201), pending.text

        status_before = admin.get(f"/api/v1/admin/guardians/{guardian_id}/invitation", headers=h)
        assert status_before.status_code == 200, status_before.text
        assert status_before.json()["state"] == "none"
        assert status_before.json()["can_invite"] is False

        # No invitation until the relationship is verified.
        early = admin.post(
            f"/api/v1/admin/guardians/{guardian_id}/invitation",
            json={"identity_note": "National ID seen at office"},
            headers=h,
        )
        assert early.status_code == 422, early.text
        assert "relationship" in early.json()["detail"]

        _verify_link(admin, h, link_id)

        # Identity must be confirmed (with how) when it was not confirmed before.
        no_identity = admin.post(
            f"/api/v1/admin/guardians/{guardian_id}/invitation", json={}, headers=h
        )
        assert no_identity.status_code == 422
        assert "identity" in no_identity.json()["detail"]

        first_invite = admin.post(
            f"/api/v1/admin/guardians/{guardian_id}/invitation",
            json={"identity_note": "National ID seen at office", "valid_days": 3},
            headers=h,
        )
        assert first_invite.status_code == 201, first_invite.text
        first_token = first_invite.json()["invite_path"].split("#", 1)[1]
        assert first_invite.json()["email"] == parent_email
        # A new invitation replaces the old one.
        second = admin.post(f"/api/v1/admin/guardians/{guardian_id}/invitation", json={}, headers=h)
        assert second.status_code == 201, second.text
        token = second.json()["invite_path"].split("#", 1)[1]
        state = admin.get(f"/api/v1/admin/guardians/{guardian_id}/invitation", headers=h).json()
        assert state["state"] == "pending" and state["identity_verified"] is True

        enrolment = admin.post(
            f"/api/v1/admin/applications/{app_id}/enrolment",
            json={"class_id": klass["id"]},
            headers=h,
        ).json()
        sessions = admin.post(
            f"/api/v1/admin/classes/{klass['id']}/sessions",
            json={
                "first_date": (today - timedelta(days=7)).isoformat(),
                "repeat_weekly_until": (today + timedelta(days=7)).isoformat(),
            },
            headers=h,
        ).json()["items"]

    with ledger.connect() as conn:
        conn.execute(
            "UPDATE lms.enrolments SET enrolled_at = now() - interval '30 days' WHERE id = %s",
            (enrolment["id"],),
        )

    # Teacher: attendance for the past session, a reviewed project with feedback.
    with build_admin_app(api_factory, portal_factory, provider) as teacher:
        th = sign_in_password_only(teacher, lead_email)
        past = next(s for s in sessions if s["scheduled_on"] < today.isoformat())
        mark = teacher.put(
            f"/api/v1/teacher/sessions/{past['id']}/attendance",
            json={"entries": [{"enrolment_id": enrolment["id"], "status": "present"}]},
            headers=th,
        )
        assert mark.status_code == 200, mark.text
        tpl = teacher.get(f"/api/v1/teacher/activities/{PROJECT_TEMPLATE}", headers=th).json()
        board = teacher.post(
            f"/api/v1/teacher/classes/{klass['id']}/assignments",
            json={"activity_version_id": tpl["versions"][0]["id"], "title": "Traffic light"},
            headers=th,
        ).json()
        recorded = teacher.post(
            f"/api/v1/teacher/assignments/{board['id']}/learners/{enrolment['id']}/submissions",
            json={"evidence_note": "Built and demonstrated the traffic light."},
            headers=th,
        ).json()
        row = next(lr for lr in recorded["learners"] if lr["enrolment_id"] == enrolment["id"])
        reviewed = teacher.post(
            f"/api/v1/teacher/submissions/{row['attempts'][0]['id']}/review",
            json={
                "decision": "reviewed",
                "feedback": "You tested each light before joining them — great debugging habit.",
                "next_step": "Add a pedestrian button",
            },
            headers=th,
        )
        assert reviewed.status_code == 200, reviewed.text

    with build_admin_app(api_factory, portal_factory, provider) as public:
        # Preview: first names and a masked email only; the replaced token is revoked.
        old = public.post("/api/v1/invitations/preview", json={"token": first_token}).json()
        assert old["state"] == "revoked" and old["guardian_first_name"] is None
        assert (
            public.post("/api/v1/invitations/preview", json={"token": "x"}).json()["state"]
            == "invalid"
        )
        preview = public.post("/api/v1/invitations/preview", json={"token": token})
        assert preview.status_code == 200
        body = preview.json()
        assert body["state"] == "valid"
        assert body["children_first_names"] == [first]
        assert parent_email not in body["masked_email"] and "•••@" in body["masked_email"]
        assert preview.headers["cache-control"].startswith("no-store")

        accept = {
            "token": token,
            "email": parent_email,
            "display_name": "Mama Zawadi",
            "password": PARENT_PASSWORD,
        }
        no_csrf = public.post("/api/v1/invitations/accept", json=accept)
        assert no_csrf.status_code == 403
        hdrs = _csrf_headers(public)
        wrong_email = public.post(
            "/api/v1/invitations/accept",
            json={**accept, "email": "someone-else@example.test"},
            headers=hdrs,
        )
        assert wrong_email.status_code == 422
        assert "someone-else@example.test" not in provider.users_by_email  # rolled back
        weak = public.post(
            "/api/v1/invitations/accept", json={**accept, "password": "short"}, headers=hdrs
        )
        assert weak.status_code == 422
        done = public.post("/api/v1/invitations/accept", json=accept, headers=hdrs)
        assert done.status_code == 201, done.text
        new_user = provider.users_by_email[parent_email]
        ledger.register_supabase_user(new_user.supabase_user_id)
        again = public.post("/api/v1/invitations/accept", json=accept, headers=hdrs)
        assert again.status_code == 409

    account = ledger.scalar(
        "SELECT a.status::text || '/' || a.guardian_verified::text || '/' || r.role::text "
        "FROM lms.accounts a JOIN lms.account_role_assignments r ON r.account_id = a.id "
        "WHERE a.supabase_user_id = %s",
        (new_user.supabase_user_id,),
    )
    assert account == "active/true/parent"
    assert ledger.scalar(
        "SELECT account_id IS NOT NULL FROM lms.guardian_profiles WHERE id = %s", (guardian_id,)
    )

    with build_admin_app(api_factory, portal_factory, provider) as parent:
        ph = sign_in_password_only_as(parent, parent_email, PARENT_PASSWORD)
        family = parent.get("/api/v1/parent/family", headers=ph)
        assert family.status_code == 200, family.text
        fam = family.json()
        assert [c["learner_id"] for c in fam["children"]] == [str(learner_id)]
        assert fam["children"][0]["enrolments"][0]["class_name"] == "Family Group"
        app_row = next(a for a in fam["applications"] if a["application_id"] == str(app_id))
        assert app_row["stage"] == "records_open"
        assert app_row["learner_id"] == str(learner_id)

        child = parent.get(f"/api/v1/parent/children/{learner_id}", headers=ph)
        assert child.status_code == 200, child.text
        view = child.json()
        assert view["attendance"]["held"] >= 1 and view["attendance"]["attended"] >= 1
        assert "%" not in view["attendance"]["sentence"]
        assert view["upcoming_sessions"], "the next scheduled session is listed"
        assert [w["assignment_title"] for w in view["work"]] == ["Traffic light"]
        assert "debugging habit" in view["work"][0]["feedback"]
        assert view["goals"][0]["text"] == "Add a pedestrian button"
        assert any("Traffic light" in p for p in view["conversation_prompts"])
        assert view["reports"] == []
        assert "observations" not in view and "score" not in str(view)

        # The pending sibling and a random id look the same: not linked.
        assert parent.get(f"/api/v1/parent/children/{sibling_id}", headers=ph).status_code == 404
        assert parent.get(f"/api/v1/parent/children/{uuid.uuid4()}", headers=ph).status_code == 404
        # Parents cannot issue invitations.
        assert (
            parent.post(
                f"/api/v1/admin/guardians/{guardian_id}/invitation", json={}, headers=ph
            ).status_code
            == 403
        )

    with build_admin_app(api_factory, portal_factory, provider) as teacher:
        th = sign_in_password_only(teacher, lead_email)
        assert teacher.get("/api/v1/parent/family", headers=th).status_code == 403


def sign_in_password_only_as(client, email: str, password: str) -> dict[str, str]:  # type: ignore[no-untyped-def]
    hdrs = _csrf_headers(client)
    res = client.post(
        "/api/v1/auth/sign-in", json={"email": email, "password": password}, headers=hdrs
    )
    assert res.status_code == 200, res.text
    return {"Origin": ORIGIN, "X-CSRF-Token": res.json()["csrf_token"]}
