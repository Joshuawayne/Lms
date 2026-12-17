"""Database tests for child sign-in (20261226000001_learner_sign_in).

A verified parent switches on a sign-in for a child aged 6–17 (picture PIN for 6–8, password for
9–17). The child signs in with a username, optionally as a shared device; sees their own home;
and cannot reach parent pages. Pausing signs the child out at once; a reset replaces the secret.
"""

from __future__ import annotations

import uuid
from datetime import date

from support.admin_portal import (
    ORIGIN,
    admitted_application,
    build_admin_app,
    register_admin,
    register_teacher,
    sign_in_admin,
)
from support.database_target import DatabaseTarget
from support.fixture_ledger import FixtureLedger

from app.infrastructure.database.connection import AsyncConnectionFactory
from app.modules.identity.infrastructure.in_memory import FakeIdentityProvider

PARENT_PASSWORD = "our family learns together"


def _csrf(client) -> dict[str, str]:  # type: ignore[no-untyped-def]
    return {"Origin": ORIGIN, "X-CSRF-Token": client.get("/api/v1/auth/csrf").json()["csrf_token"]}


def _sign_in(client, identifier: str, secret: str, *, shared: bool = False):  # type: ignore[no-untyped-def]
    return client.post(
        "/api/v1/auth/sign-in",
        json={"email": identifier, "password": secret, "shared_device": shared},
        headers=_csrf(client),
    )


def _years_ago(years: int) -> str:
    today = date.today()
    return (
        date(today.year - years, 1, 1).isoformat()
        if today.month > 1 or today.day > 1
        else (date(today.year - years - 1, 12, 31).isoformat())
    )


def test_parent_switches_on_child_sign_in(
    ledger: FixtureLedger,
    database_target: DatabaseTarget,
    api_factory: AsyncConnectionFactory,
    portal_factory: AsyncConnectionFactory,
) -> None:
    _ = database_target
    provider = FakeIdentityProvider()
    admin_email = register_admin(ledger, provider, "864201")
    lead_id, _lead_email = register_teacher(ledger, provider)
    prog_id = ledger.create_program("signin", "open")
    prog_slug = str(ledger.scalar("SELECT slug FROM lms.programs WHERE id = %s", (prog_id,)))
    first = f"Wema{uuid.uuid4().hex[:4]}"
    parent_email = f"{first.lower()}-parent@example.test"
    username = f"wema{uuid.uuid4().hex[:6]}"

    with build_admin_app(api_factory, portal_factory, provider) as admin:
        h = sign_in_admin(admin, admin_email, "864201")
        klass = admin.post(
            f"/api/v1/admin/programs/{prog_id}/classes",
            json={"name": "Young Makers", "lead_teacher_account_id": str(lead_id)},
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
        assert (
            admin.post(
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
            ).status_code
            == 200
        )
        admin.post(
            f"/api/v1/admin/applications/{app_id}/enrolment",
            json={"class_id": klass["id"]},
            headers=h,
        )
        invite = admin.post(
            f"/api/v1/admin/guardians/{guardian_id}/invitation",
            json={"identity_note": "National ID seen at office", "send_email": False},
            headers=h,
        )
        token = invite.json()["invite_path"].split("#", 1)[1]

    with ledger.connect() as conn:
        conn.execute(
            "UPDATE lms.learner_profiles SET date_of_birth = %s WHERE id = %s",
            (_years_ago(19), learner_id),
        )

    with build_admin_app(api_factory, portal_factory, provider) as public:
        accepted = public.post(
            "/api/v1/invitations/accept",
            json={
                "token": token,
                "email": parent_email,
                "display_name": "Mama Wema",
                "password": PARENT_PASSWORD,
            },
            headers=_csrf(public),
        )
        assert accepted.status_code == 201, accepted.text
        ledger.register_supabase_user(provider.users_by_email[parent_email].supabase_user_id)

    with build_admin_app(api_factory, portal_factory, provider) as parent:
        signed = _sign_in(parent, parent_email, PARENT_PASSWORD)
        assert signed.status_code == 200, signed.text
        ph = {"Origin": ORIGIN, "X-CSRF-Token": signed.json()["csrf_token"]}

        logins = parent.get("/api/v1/parent/learner-logins", headers=ph)
        assert logins.status_code == 200, logins.text
        # An adult record is not a child's: no sign-in, and (without adult authority) no records.
        assert logins.json()["items"] == []
        assert len(logins.json()["pictures"]) == 12

        with ledger.connect() as conn:
            conn.execute(
                "UPDATE lms.learner_profiles SET date_of_birth = %s WHERE id = %s",
                (_years_ago(7), learner_id),
            )
        child = parent.get("/api/v1/parent/learner-logins", headers=ph).json()["items"][0]
        assert child["eligible"] is True and child["required_kind"] == "picture_pin"

        url = f"/api/v1/parent/children/{learner_id}/sign-in"
        wrong_kind = parent.post(
            url, json={"username": username, "password": "rainbow42!"}, headers=ph
        )
        assert wrong_kind.status_code == 422
        same = parent.post(
            url, json={"username": username, "pictures": ["sun", "sun", "sun", "sun"]}, headers=ph
        )
        assert same.status_code == 422
        bad_name = parent.post(
            url, json={"username": "1x", "pictures": ["sun", "cat", "tree", "boat"]}, headers=ph
        )
        assert bad_name.status_code == 422
        created = parent.post(
            url, json={"username": username, "pictures": ["sun", "cat", "tree", "boat"]}, headers=ph
        )
        assert created.status_code == 201, created.text
        assert created.json()["username"] == username and created.json()["status"] == "active"
        child_user = provider.users_by_email[f"{username}@learners.jjengacode.test"]
        ledger.register_supabase_user(child_user.supabase_user_id)
        again = parent.post(
            url,
            json={"username": username + "x", "pictures": ["sun", "cat", "tree", "boat"]},
            headers=ph,
        )
        assert again.status_code == 422 and "already" in again.json()["detail"]
        taken = parent.get(f"/api/v1/parent/username-available?username={username}", headers=ph)
        assert taken.json()["available"] is False

    role = ledger.scalar(
        "SELECT r.role::text FROM lms.accounts a JOIN lms.account_role_assignments r "
        "ON r.account_id = a.id WHERE a.supabase_user_id = %s",
        (child_user.supabase_user_id,),
    )
    assert role == "learner"

    with build_admin_app(api_factory, portal_factory, provider) as kid:
        wrong = _sign_in(kid, username, "pp:sun-cat-tree-bird")
        assert wrong.status_code == 401
        ok = _sign_in(kid, username.upper(), "pp:sun-cat-tree-boat", shared=True)
        assert ok.status_code == 200, ok.text
        cookies = ok.headers.get_list("set-cookie")
        session_cookie = next(
            c for c in cookies if c.startswith("jjenga_session=") or "session" in c.split("=")[0]
        )
        assert "Max-Age" not in session_cookie
        assert any(c.startswith("jjenga_shared_device=1") for c in cookies)
        kh = {"Origin": ORIGIN, "X-CSRF-Token": ok.json()["csrf_token"]}
        home = kid.get("/api/v1/learner/home", headers=kh)
        assert home.status_code == 200, home.text
        assert home.json()["first_name"] == first
        assert home.json()["classes"][0]["class_name"] == "Young Makers"
        assert home.json()["greeting"].startswith(f"Hi {first}")
        # /me keeps the browser-session cookie on a shared device.
        me = kid.get("/api/v1/me", headers=kh)
        assert all("Max-Age" not in c for c in me.headers.get_list("set-cookie") if "session" in c)
        assert kid.get("/api/v1/parent/family", headers=kh).status_code == 403

        # Parent pauses → the child's session ends at once.
        with build_admin_app(api_factory, portal_factory, provider) as parent:
            ph = {
                "Origin": ORIGIN,
                "X-CSRF-Token": _sign_in(parent, parent_email, PARENT_PASSWORD).json()[
                    "csrf_token"
                ],
            }
            paused = parent.post(
                f"/api/v1/parent/children/{learner_id}/sign-in/status",
                json={"status": "paused"},
                headers=ph,
            )
            assert paused.status_code == 200 and paused.json()["status"] == "paused"
        assert kid.get("/api/v1/learner/home", headers=kh).status_code == 401

    with build_admin_app(api_factory, portal_factory, provider) as kid:
        blocked = _sign_in(kid, username, "pp:sun-cat-tree-boat")
        if blocked.status_code == 200:
            kh = {"Origin": ORIGIN, "X-CSRF-Token": blocked.json()["csrf_token"]}
            assert blocked.json()["account_status"] == "suspended"
            assert kid.get("/api/v1/learner/home", headers=kh).status_code == 403
        else:
            assert blocked.status_code in (401, 403)

    with build_admin_app(api_factory, portal_factory, provider) as parent:
        ph = {
            "Origin": ORIGIN,
            "X-CSRF-Token": _sign_in(parent, parent_email, PARENT_PASSWORD).json()["csrf_token"],
        }
        resumed = parent.post(
            f"/api/v1/parent/children/{learner_id}/sign-in/status",
            json={"status": "active"},
            headers=ph,
        )
        assert resumed.json()["status"] == "active"
        reset = parent.put(
            f"/api/v1/parent/children/{learner_id}/sign-in/secret",
            json={"pictures": ["moon", "dog", "fish", "car"]},
            headers=ph,
        )
        assert reset.status_code == 200, reset.text

    with build_admin_app(api_factory, portal_factory, provider) as kid:
        assert _sign_in(kid, username, "pp:sun-cat-tree-boat").status_code == 401
        fresh = _sign_in(kid, username, "pp:moon-dog-fish-car")
        assert fresh.status_code == 200
        kh = {"Origin": ORIGIN, "X-CSRF-Token": fresh.json()["csrf_token"]}
        assert kid.get("/api/v1/learner/home", headers=kh).status_code == 200
