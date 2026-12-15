"""Database tests for private teacher reflections (20261220000001_teacher_reflections).

Only the author can read or change a reflection: another teacher and even an administrator see
nothing. Links are limited to classes the author leads; recent held sessions without a reflection
are offered as prompts.
"""

from __future__ import annotations

import asyncio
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


def test_reflections_are_private_to_their_author(
    ledger: FixtureLedger,
    database_target: DatabaseTarget,
    api_factory: AsyncConnectionFactory,
    portal_factory: AsyncConnectionFactory,
) -> None:
    _ = database_target
    provider = FakeIdentityProvider()
    admin_email = register_admin(ledger, provider, "161803")
    lead_id, lead_email = register_teacher(ledger, provider)
    other_id, other_email = register_teacher(ledger, provider)
    prog_id = ledger.create_program("teacher-reflection", "open")
    prog_slug = str(ledger.scalar("SELECT slug FROM lms.programs WHERE id = %s", (prog_id,)))
    today = date.today()

    with build_admin_app(api_factory, portal_factory, provider) as admin:
        h = sign_in_admin(admin, admin_email, "161803")
        mine = admin.post(
            f"/api/v1/admin/programs/{prog_id}/classes",
            json={"name": "Reflective Group", "lead_teacher_account_id": str(lead_id)},
            headers=h,
        ).json()
        theirs = admin.post(
            f"/api/v1/admin/programs/{prog_id}/classes",
            json={"name": "Other Group", "lead_teacher_account_id": str(other_id)},
            headers=h,
        ).json()
        app_id = admitted_application(admin, ledger, h, prog_slug, "Amani")
        enrolment = admin.post(
            f"/api/v1/admin/applications/{app_id}/enrolment",
            json={"class_id": mine["id"]},
            headers=h,
        ).json()
        sessions = admin.post(
            f"/api/v1/admin/classes/{mine['id']}/sessions",
            json={
                "first_date": (today - timedelta(days=7)).isoformat(),
                "repeat_weekly_until": (today + timedelta(days=7)).isoformat(),
            },
            headers=h,
        ).json()["items"]
        other_session = admin.post(
            f"/api/v1/admin/classes/{theirs['id']}/sessions",
            json={"first_date": today.isoformat()},
            headers=h,
        ).json()["items"][0]

    with ledger.connect() as conn:
        conn.execute(
            "UPDATE lms.enrolments SET enrolled_at = now() - interval '30 days' WHERE id = %s",
            (enrolment["id"],),
        )

    with build_admin_app(api_factory, portal_factory, provider) as teacher:
        th = sign_in_password_only(teacher, lead_email)
        # Take last week's register so that session is "held".
        res = teacher.put(
            f"/api/v1/teacher/sessions/{sessions[0]['id']}/attendance",
            json={"entries": [{"enrolment_id": enrolment["id"], "status": "present"}]},
            headers=th,
        )
        assert res.status_code == 200, res.text

        listing = teacher.get("/api/v1/teacher/reflections", headers=th)
        assert listing.status_code == 200
        assert listing.headers["cache-control"].startswith("no-store")
        body = listing.json()
        assert {p["kind"] for p in body["prompts"]} == {"session", "learner_support", "general"}
        assert [s["session_id"] for s in body["sessions_to_reflect"]] == [sessions[0]["id"]]

        session_note = teacher.post(
            "/api/v1/teacher/reflections",
            json={
                "kind": "session",
                "session_id": sessions[0]["id"],
                "what_worked": "Pair debugging: learners explained bugs to each other.",
                "what_to_change": "Shorter demo at the start.",
            },
            headers=th,
        )
        assert session_note.status_code == 201, session_note.text
        note = session_note.json()
        assert note["class_name"] == "Reflective Group"
        assert note["session_on"] == sessions[0]["scheduled_on"]
        assert note["reflected_on"] == sessions[0]["scheduled_on"]
        assert (
            teacher.get("/api/v1/teacher/reflections", headers=th).json()["sessions_to_reflect"]
            == []
        )

        support = teacher.post(
            "/api/v1/teacher/reflections",
            json={
                "kind": "learner_support",
                "enrolment_id": enrolment["id"],
                "what_worked": "Gave Amani a worked example first; she finished alone.",
            },
            headers=th,
        )
        assert support.status_code == 201
        assert support.json()["learner_name"] == "Amani Wanjiru"
        filtered = teacher.get(
            "/api/v1/teacher/reflections",
            params={"enrolment_id": enrolment["id"]},
            headers=th,
        ).json()["items"]
        assert [r["kind"] for r in filtered] == ["learner_support"]

        # Future session, other teacher's session, missing text → refused.
        future = teacher.post(
            "/api/v1/teacher/reflections",
            json={"kind": "session", "session_id": sessions[2]["id"], "notes": "Plan ahead"},
            headers=th,
        )
        assert future.status_code == 422
        not_mine = teacher.post(
            "/api/v1/teacher/reflections",
            json={"kind": "session", "session_id": other_session["id"], "notes": "Peek"},
            headers=th,
        )
        assert not_mine.status_code == 404
        empty = teacher.post(
            "/api/v1/teacher/reflections", json={"kind": "general", "notes": " "}, headers=th
        )
        assert empty.status_code == 422

        # Edit with optimistic lock; a stale version conflicts.
        edited = teacher.put(
            f"/api/v1/teacher/reflections/{note['id']}",
            json={
                "expected_updated_at": note["updated_at"],
                "what_worked": "Pair debugging worked well.",
                "what_to_change": "Shorter demo at the start.",
            },
            headers=th,
        )
        assert edited.status_code == 200, edited.text
        assert edited.json()["what_worked"] == "Pair debugging worked well."
        assert edited.json()["session_id"] == sessions[0]["id"]  # links unchanged
        stale = teacher.put(
            f"/api/v1/teacher/reflections/{note['id']}",
            json={"expected_updated_at": note["updated_at"], "notes": "again"},
            headers=th,
        )
        assert stale.status_code == 409

        archived = teacher.post(f"/api/v1/teacher/reflections/{note['id']}/archive", headers=th)
        assert archived.status_code == 204
        active = teacher.get("/api/v1/teacher/reflections", headers=th).json()
        assert [r["kind"] for r in active["items"]] == ["learner_support"]
        assert [s["session_id"] for s in active["sessions_to_reflect"]] == [sessions[0]["id"]]
        everything = teacher.get(
            "/api/v1/teacher/reflections", params={"include_archived": True}, headers=th
        ).json()["items"]
        assert len(everything) == 2

    with build_admin_app(api_factory, portal_factory, provider) as other:
        oh = sign_in_password_only(other, other_email)
        assert other.get("/api/v1/teacher/reflections", headers=oh).json()["items"] == []
        assert (
            other.put(
                f"/api/v1/teacher/reflections/{note['id']}",
                json={"expected_updated_at": note["updated_at"], "notes": "hijack"},
                headers=oh,
            ).status_code
            == 404
        )
        assert (
            other.post(f"/api/v1/teacher/reflections/{note['id']}/archive", headers=oh)
        ).status_code == 404

    # Even an administrator's portal session reads nothing from the table.
    with build_admin_app(api_factory, portal_factory, provider) as admin:
        h = sign_in_admin(admin, admin_email, "161803")
        assert admin.get("/api/v1/teacher/reflections", headers=h).status_code == 403

    async def probe() -> None:
        async with portal_factory() as conn:
            cur = await conn.execute("SELECT count(*) FROM lms.teacher_reflections")
            row = await cur.fetchone()
            assert row is not None and row[0] == 0

    asyncio.run(probe())
