"""Database tests for observations and teacher guidance (20261218000001_learner_observations).

A lead teacher records observations with next steps, sees explainable suggestions and a fair
observation focus, follows a next step up, and gets "not found" for learners outside their classes.
Observations carry no rating, and lms_api cannot read them.
"""

from __future__ import annotations

import asyncio
import uuid
from datetime import date, timedelta

import psycopg
import pytest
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


def test_teacher_observes_follows_up_and_gets_explainable_guidance(
    ledger: FixtureLedger,
    database_target: DatabaseTarget,
    api_factory: AsyncConnectionFactory,
    portal_factory: AsyncConnectionFactory,
) -> None:
    _ = database_target
    provider = FakeIdentityProvider()
    admin_email = register_admin(ledger, provider, "271828")
    lead_id, lead_email = register_teacher(ledger, provider)
    other_id, other_email = register_teacher(ledger, provider)
    prog_id = ledger.create_program("teacher-guidance", "open")
    prog_slug = str(ledger.scalar("SELECT slug FROM lms.programs WHERE id = %s", (prog_id,)))
    today = date.today()

    with build_admin_app(api_factory, portal_factory, provider) as admin:
        h = sign_in_admin(admin, admin_email, "271828")
        mine = admin.post(
            f"/api/v1/admin/programs/{prog_id}/classes",
            json={"name": "Guided Group", "lead_teacher_account_id": str(lead_id)},
            headers=h,
        ).json()
        theirs = admin.post(
            f"/api/v1/admin/programs/{prog_id}/classes",
            json={"name": "Elsewhere Group", "lead_teacher_account_id": str(other_id)},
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
        sessions = admin.post(
            f"/api/v1/admin/classes/{mine['id']}/sessions",
            json={
                "first_date": (today - timedelta(days=14)).isoformat(),
                "repeat_weekly_until": (today + timedelta(days=7)).isoformat(),
            },
            headers=h,
        ).json()["items"]
        assert len(sessions) == 4  # two weeks ago, last week, today, next week

    # Enrolments were created today; back-date them so the past sessions count as theirs.
    with ledger.connect() as conn:
        conn.execute(
            "UPDATE lms.enrolments SET enrolled_at = now() - interval '30 days' WHERE id = ANY(%s)",
            ([uuid.UUID(v) for v in enrolled.values()],),
        )

    with build_admin_app(api_factory, portal_factory, provider) as teacher:
        th = sign_in_password_only(teacher, lead_email)

        framework = teacher.get("/api/v1/teacher/observation-framework", headers=th).json()
        assert len(framework["competencies"]) == 7
        assert len(framework["values"]) == 8

        # Amani attends three sessions; Baraka is absent from the two most recent.
        for session, baraka in zip(sessions[:3], ("present", "absent", "absent"), strict=True):
            res = teacher.put(
                f"/api/v1/teacher/sessions/{session['id']}/attendance",
                json={
                    "entries": [
                        {"enrolment_id": enrolled["Amani"], "status": "present"},
                        {"enrolment_id": enrolled["Baraka"], "status": baraka},
                    ]
                },
                headers=th,
            )
            assert res.status_code == 200, res.text

        guidance = teacher.get(f"/api/v1/teacher/classes/{mine['id']}/guidance", headers=th)
        assert guidance.status_code == 200, guidance.text
        body = guidance.json()
        assert body["class_name"] == "Guided Group"
        # Fair rotation: nobody observed yet, so the learner who attended most comes first.
        assert [f["learner_name"] for f in body["focus"]] == ["Amani Wanjiru", "Baraka Wanjiru"]
        assert body["focus"][0]["reason"] == "Not observed yet; attended 3 sessions."
        assert body["focus"][0]["suggested_area"]["code"] == "communication_collaboration"
        by_name = {lg["learner_name"]: lg for lg in body["learners"]}
        baraka_kinds = [s["kind"] for s in by_name["Baraka Wanjiru"]["suggestions"]]
        # Absent last time (recap) and at 2 of the last 3 recorded sessions (friendly check-in).
        assert baraka_kinds == ["recap_after_absence", "check_in_attendance"]
        assert by_name["Baraka Wanjiru"]["attendance"]["absent"] == 2
        assert [s["kind"] for s in by_name["Amani Wanjiru"]["suggestions"]] == ["first_observation"]

        # Record an observation in today's session, with a next step.
        recorded = teacher.post(
            f"/api/v1/teacher/learners/{enrolled['Amani']}/observations",
            json={
                "session_id": sessions[2]["id"],
                "domain": "competency",
                "focus": "critical_thinking_problem_solving",
                "observation": "Tested one LED at a time to find the wiring fault.",
                "feedback_given": "Testing one change at a time is exactly how engineers debug.",
                "next_step": "Explain the debugging steps to a partner",
            },
            headers=th,
        )
        assert recorded.status_code == 201, recorded.text
        growth = recorded.json()["growth"]
        observation = growth["observations"][0]
        assert observation["observed_on"] == today.isoformat()
        assert observation["focus_label"] == "Critical thinking and problem solving"
        assert observation["next_step_status"] == "open"
        assert "rating" not in observation and "score" not in observation
        assert growth["attendance_summary"] == {
            "held_sessions": 3,
            "present": 3,
            "late": 0,
            "absent": 0,
            "excused": 0,
            "not_recorded": 0,
        }
        coverage = {c["code"]: c["observations"] for c in growth["coverage"]}
        assert coverage["critical_thinking_problem_solving"] == 1
        assert coverage["integrity"] == 0  # not yet observed, not "low"
        assert [s["kind"] for s in growth["suggestions"]] == ["follow_up_next_step"]

        # The follow-up appears on the teacher's list across classes.
        steps = teacher.get("/api/v1/teacher/next-steps", headers=th).json()["items"]
        assert [s["next_step"] for s in steps] == ["Explain the debugging steps to a partner"]
        assert steps[0]["class_name"] == "Guided Group"

        # Rules the database enforces.
        bad_focus = teacher.post(
            f"/api/v1/teacher/learners/{enrolled['Amani']}/observations",
            json={"domain": "value", "focus": "grit", "observation": "Kept going for ages."},
            headers=th,
        )
        assert bad_focus.status_code == 422
        future = teacher.post(
            f"/api/v1/teacher/learners/{enrolled['Amani']}/observations",
            json={
                "session_id": sessions[3]["id"],
                "domain": "value",
                "focus": "respect",
                "observation": "Listened to a partner's idea.",
            },
            headers=th,
        )
        assert future.status_code == 422, future.text
        other_class_session = teacher.post(
            f"/api/v1/teacher/learners/{enrolled['Baraka']}/observations",
            json={
                "session_id": str(uuid.uuid4()),
                "domain": "value",
                "focus": "respect",
                "observation": "Listened to a partner's idea.",
            },
            headers=th,
        )
        assert other_class_session.status_code == 422

        # Close the next step with a note; a replay is safe; reopening as the other status is a
        # conflict.
        obs_id = observation["id"]
        closed = teacher.post(
            f"/api/v1/teacher/observations/{obs_id}/next-step",
            json={"status": "done", "note": "Explained it clearly to Baraka."},
            headers=th,
        )
        assert closed.status_code == 200, closed.text
        assert closed.json()["observations"][0]["next_step_status"] == "done"
        assert closed.json()["suggestions"] == []
        replay = teacher.post(
            f"/api/v1/teacher/observations/{obs_id}/next-step",
            json={"status": "done"},
            headers=th,
        )
        assert replay.status_code == 200
        conflict = teacher.post(
            f"/api/v1/teacher/observations/{obs_id}/next-step",
            json={"status": "dropped"},
            headers=th,
        )
        assert conflict.status_code == 409
        assert teacher.get("/api/v1/teacher/next-steps", headers=th).json()["items"] == []

        # Rotation moves on: Baraka (never observed) is now first; Amani has nothing new to see.
        focus = teacher.get(f"/api/v1/teacher/classes/{mine['id']}/guidance", headers=th).json()
        assert [f["learner_name"] for f in focus["focus"]] == ["Baraka Wanjiru"]

        # Not theirs → not found, for reads and writes alike.
        assert (
            teacher.get(f"/api/v1/teacher/learners/{enrolled['Chebet']}/growth", headers=th)
        ).status_code == 404
        assert (
            teacher.get(f"/api/v1/teacher/classes/{theirs['id']}/guidance", headers=th)
        ).status_code == 404
        assert (
            teacher.post(
                f"/api/v1/teacher/learners/{enrolled['Chebet']}/observations",
                json={"domain": "value", "focus": "unity", "observation": "Shared the kit."},
                headers=th,
            )
        ).status_code == 404

    # The other teacher cannot see or close this class's observations.
    with build_admin_app(api_factory, portal_factory, provider) as other:
        oh = sign_in_password_only(other, other_email)
        assert (
            other.get(f"/api/v1/teacher/learners/{enrolled['Amani']}/growth", headers=oh)
        ).status_code == 404
        assert (
            other.post(
                f"/api/v1/teacher/observations/{obs_id}/next-step",
                json={"status": "dropped"},
                headers=oh,
            )
        ).status_code == 404
        assert other.get("/api/v1/teacher/next-steps", headers=oh).json()["items"] == []

    # Audit events were written in the same transactions.
    with ledger.connect() as conn:
        events = conn.execute(
            "SELECT event_type FROM lms.observation_events WHERE observation_id = %s "
            "ORDER BY occurred_at",
            (uuid.UUID(obs_id),),
        ).fetchall()
        assert [e["event_type"] for e in events] == ["recorded", "next_step_closed"]

    async def probe() -> None:
        # lms_portal with no session: RLS hides every observation; writes are refused.
        async with portal_factory() as conn:
            cur = await conn.execute("SELECT count(*) FROM lms.learner_observations")
            row = await cur.fetchone()
            assert row is not None and row[0] == 0
            with pytest.raises(psycopg.errors.InsufficientPrivilege):
                await conn.execute(
                    "SELECT lms.record_learner_observation(%s, NULL, 'value', 'unity', "
                    "'Sneaky note', NULL, NULL, NULL)",
                    (uuid.UUID(enrolled["Amani"]),),
                )
        # lms_api (public website) has no access to observations at all.
        async with api_factory() as conn:
            with pytest.raises(psycopg.errors.InsufficientPrivilege):
                await conn.execute("SELECT count(*) FROM lms.learner_observations")

    asyncio.run(probe())
