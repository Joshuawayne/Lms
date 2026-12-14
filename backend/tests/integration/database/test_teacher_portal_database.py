"""Database-backed tests for the teacher portal (20261217000001_teacher_portal_reads.sql).

A teacher signs in with a password (no MFA), sees only the classes they lead, sees learners' names
and attendance only, takes the register, and gets "not found" for anything that is not theirs.
"""

from __future__ import annotations

import uuid
from datetime import date, timedelta

from support.admin_portal import (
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


def test_teacher_sees_only_their_classes_and_takes_the_register(
    ledger: FixtureLedger,
    database_target: DatabaseTarget,
    api_factory: AsyncConnectionFactory,
    portal_factory: AsyncConnectionFactory,
) -> None:
    _ = database_target
    provider = FakeIdentityProvider()
    admin_email = register_admin(ledger, provider, "161803")
    lead_id, lead_email = register_teacher(ledger, provider)
    other_id, _ = register_teacher(ledger, provider)
    prog_id = ledger.create_program("teacher-portal", "open")
    prog_slug = str(ledger.scalar("SELECT slug FROM lms.programs WHERE id = %s", (prog_id,)))
    today = date.today()

    # ── Administrator sets up two classes, each with its own lead teacher ──
    with build_admin_app(api_factory, portal_factory, provider) as admin:
        h = sign_in_admin(admin, admin_email, "161803")
        mine = admin.post(
            f"/api/v1/admin/programs/{prog_id}/classes",
            json={"name": "Lead Group", "lead_teacher_account_id": str(lead_id)},
            headers=h,
        ).json()
        theirs = admin.post(
            f"/api/v1/admin/programs/{prog_id}/classes",
            json={"name": "Other Group", "lead_teacher_account_id": str(other_id)},
            headers=h,
        ).json()
        enrolled: dict[str, str] = {}
        for name, class_id in (
            ("Amani", mine["id"]),
            ("Baraka", mine["id"]),
            ("Chebet", theirs["id"]),
        ):
            app_id = admitted_application(admin, ledger, h, prog_slug, name)
            res = admin.post(
                f"/api/v1/admin/applications/{app_id}/enrolment",
                json={"class_id": class_id},
                headers=h,
            )
            assert res.status_code == 200, res.text
            enrolled[name] = res.json()["id"]
        my_sessions = admin.post(
            f"/api/v1/admin/classes/{mine['id']}/sessions",
            json={
                "first_date": (today - timedelta(days=7)).isoformat(),
                "repeat_weekly_until": (today + timedelta(days=7)).isoformat(),
            },
            headers=h,
        ).json()["items"]
        their_session = admin.post(
            f"/api/v1/admin/classes/{theirs['id']}/sessions",
            json={"first_date": today.isoformat()},
            headers=h,
        ).json()["items"][0]

    # A learner with a preferred name is shown by it.
    with ledger.connect() as conn:
        conn.execute(
            "UPDATE lms.learner_profiles SET preferred_name = 'Ami' "
            "WHERE id = (SELECT learner_profile_id FROM lms.enrolments WHERE id = %s)",
            (uuid.UUID(enrolled["Amani"]),),
        )

    # ── The lead teacher's view ──
    with build_admin_app(api_factory, portal_factory, provider) as teacher:
        th = sign_in_password_only(teacher, lead_email)

        classes = teacher.get("/api/v1/teacher/classes", headers=th)
        assert classes.status_code == 200, classes.text
        items = classes.json()["items"]
        assert [c["class_name"] for c in items] == ["Lead Group"]
        assert items[0]["active_learners"] == 2
        assert items[0]["registers_to_take"] == 2  # last week's and today's
        assert items[0]["next_session_on"] == today.isoformat()

        sessions = teacher.get(f"/api/v1/teacher/classes/{mine['id']}/sessions", headers=th)
        assert sessions.status_code == 200
        assert len(sessions.json()["items"]) == 3

        first = my_sessions[0]["id"]
        register = teacher.get(f"/api/v1/teacher/sessions/{first}/attendance", headers=th)
        assert register.status_code == 200, register.text
        body = register.json()
        assert sorted(e["learner_name"] for e in body["entries"]) == [
            "Ami Wanjiru",
            "Baraka Wanjiru",
        ]
        # Names and attendance only: no profile ids or other personal fields leak to teachers.
        assert set(body["entries"][0]) == {
            "enrolment_id",
            "learner_name",
            "enrolment_status",
            "status",
            "note",
            "recorded_at",
            "recap_suggested",
        }
        assert "program_id" not in body

        saved = teacher.put(
            f"/api/v1/teacher/sessions/{first}/attendance",
            json={
                "entries": [
                    {"enrolment_id": enrolled["Amani"], "status": "present"},
                    {"enrolment_id": enrolled["Baraka"], "status": "absent"},
                ]
            },
            headers=th,
        )
        assert saved.status_code == 200, saved.text
        assert saved.json()["changed"] == 2
        assert saved.json()["session"]["status"] == "held"

        after = teacher.get("/api/v1/teacher/classes", headers=th).json()["items"][0]
        assert after["registers_to_take"] == 1

        today_register = teacher.get(
            f"/api/v1/teacher/sessions/{my_sessions[1]['id']}/attendance", headers=th
        ).json()
        hints = {e["learner_name"]: e["recap_suggested"] for e in today_register["entries"]}
        assert hints == {"Ami Wanjiru": False, "Baraka Wanjiru": True}

        # Someone else's class and session look like they do not exist.
        assert (
            teacher.get(f"/api/v1/teacher/classes/{theirs['id']}/sessions", headers=th).status_code
            == 404
        )
        assert (
            teacher.get(
                f"/api/v1/teacher/sessions/{their_session['id']}/attendance", headers=th
            ).status_code
            == 404
        )
        sneaky = teacher.put(
            f"/api/v1/teacher/sessions/{their_session['id']}/attendance",
            json={"entries": [{"enrolment_id": enrolled["Chebet"], "status": "absent"}]},
            headers=th,
        )
        assert sneaky.status_code == 404

        # Writes need CSRF; administrator endpoints stay closed to teachers.
        no_csrf = teacher.put(
            f"/api/v1/teacher/sessions/{first}/attendance",
            json={"entries": [{"enrolment_id": enrolled["Amani"], "status": "late"}]},
            headers={"Origin": th["Origin"]},
        )
        assert no_csrf.status_code == 403
        assert teacher.get(f"/api/v1/admin/classes/{mine['id']}", headers=th).status_code == 403

    assert (
        ledger.scalar(
            "SELECT count(*) FROM lms.attendance_records WHERE enrolment_id = %s",
            (uuid.UUID(enrolled["Chebet"]),),
        )
        == 0
    )


def test_non_teacher_cannot_open_the_teacher_portal(
    ledger: FixtureLedger,
    database_target: DatabaseTarget,
    api_factory: AsyncConnectionFactory,
    portal_factory: AsyncConnectionFactory,
) -> None:
    _ = database_target
    provider = FakeIdentityProvider()
    teacher_id, teacher_email = register_teacher(ledger, provider)
    # Same person, but now only a parent: revoke the teacher role.
    with ledger.connect() as conn:
        conn.execute(
            "UPDATE lms.account_role_assignments SET status = 'revoked', revoked_at = now() "
            "WHERE account_id = %s",
            (teacher_id,),
        )
        conn.execute(
            "INSERT INTO lms.account_role_assignments (account_id, role, status) "
            "VALUES (%s, 'parent', 'active')",
            (teacher_id,),
        )
    with build_admin_app(api_factory, portal_factory, provider) as client:
        headers = sign_in_password_only(client, teacher_email)
        res = client.get("/api/v1/teacher/classes", headers=headers)
        assert res.status_code == 403
        assert "teacher" in res.json()["detail"].lower()
