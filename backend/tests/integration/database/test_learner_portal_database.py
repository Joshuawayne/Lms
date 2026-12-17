"""Database tests for the learner portal core (20261227000001_learner_portal_core).

A child sees their class's assignments, opens one without answer keys, autosaves a draft, checks
answers (logged, never scored), hands in, sees feedback after review, resubmits only when asked,
keeps goals and tells the story of finished work. Another child cannot reach any of it.
"""

from __future__ import annotations

from support.admin_portal import build_admin_app, sign_in_password_only
from support.database_target import DatabaseTarget
from support.fixture_ledger import FixtureLedger
from support.learner_portal import build_learner_world, sign_in

from app.infrastructure.database.connection import AsyncConnectionFactory
from app.modules.identity.infrastructure.in_memory import FakeIdentityProvider

QUIZ_TEMPLATE = "6a1c0f00-0000-4000-8000-000000000002"


def test_learner_works_on_assignments(
    ledger: FixtureLedger,
    database_target: DatabaseTarget,
    api_factory: AsyncConnectionFactory,
    portal_factory: AsyncConnectionFactory,
) -> None:
    _ = database_target
    provider = FakeIdentityProvider()
    world = build_learner_world(ledger, provider, api_factory, portal_factory)
    other = build_learner_world(ledger, provider, api_factory, portal_factory, age=12)

    with build_admin_app(api_factory, portal_factory, provider) as teacher:
        th = sign_in_password_only(teacher, world.teacher_email)
        tpl = teacher.get(f"/api/v1/teacher/activities/{QUIZ_TEMPLATE}", headers=th).json()
        created = teacher.post(
            f"/api/v1/teacher/classes/{world.class_id}/assignments",
            json={"activity_version_id": tpl["versions"][0]["id"], "title": "Loops quiz"},
            headers=th,
        )
        assert created.status_code in (200, 201), created.text
        assignment_id = created.json()["id"]

    with build_admin_app(api_factory, portal_factory, provider) as kid:
        kh = sign_in(kid, world.username, world.child_secret, shared=True)
        listing = kid.get("/api/v1/learner/assignments", headers=kh)
        assert listing.status_code == 200, listing.text
        item = listing.json()["items"][0]
        assert (
            item["title"] == "Loops quiz"
            and item["state"] == "to_do"
            and item["is_lesson"] is False
        )

        detail = kid.get(f"/api/v1/learner/assignments/{assignment_id}", headers=kh)
        assert detail.status_code == 200, detail.text
        doc = detail.json()
        assert doc["can_submit"] is True
        questions = [b for b in doc["blocks"] if b["type"] == "question"]
        assert questions and all("correct_option_id" not in q["data"] for q in questions)
        assert all("feedback" not in q["data"] for q in questions)
        q1 = questions[0]["id"]

        assert (
            kid.put(
                f"/api/v1/learner/assignments/{assignment_id}/draft",
                json={"answers": {q1: "b"}, "evidence_note": "Working on it"},
                headers=kh,
            ).status_code
            == 200
        )
        bad = kid.put(
            f"/api/v1/learner/assignments/{assignment_id}/draft",
            json={"answers": {q1: "zz"}},
            headers=kh,
        )
        assert bad.status_code == 422
        again = kid.get(f"/api/v1/learner/assignments/{assignment_id}", headers=kh).json()
        assert again["draft"]["answers"] == {q1: "b"}
        assert (
            kid.get("/api/v1/learner/assignments", headers=kh).json()["items"][0]["state"]
            == "in_progress"
        )

        check = kid.post(
            f"/api/v1/learner/assignments/{assignment_id}/check",
            json={"answers": {q1: "b"}, "elapsed_ms": {q1: 900}},
            headers=kh,
        )
        assert check.status_code == 200, check.text
        assert check.json()["results"][q1]["correct"] is False
        assert "repeats" in check.json()["results"][q1]["feedback"]

        events = kid.post(
            "/api/v1/learner/events",
            json={"events": [{"event_type": "activity_opened", "assignment_id": assignment_id}]},
            headers=kh,
        )
        assert events.json()["recorded"] == 1
        assert (
            kid.post(
                "/api/v1/learner/events", json={"events": [{"event_type": "submitted"}]}, headers=kh
            ).status_code
            == 422
        )

        empty = kid.post(
            f"/api/v1/learner/assignments/{assignment_id}/submissions", json={}, headers=kh
        )
        assert empty.status_code == 422
        handed = kid.post(
            f"/api/v1/learner/assignments/{assignment_id}/submissions",
            json={"answers": {q1: "a"}, "evidence_note": "I fixed my loop"},
            headers=kh,
        )
        assert handed.status_code == 201, handed.text
        twice = kid.post(
            f"/api/v1/learner/assignments/{assignment_id}/submissions",
            json={"answers": {q1: "a"}},
            headers=kh,
        )
        assert twice.status_code == 409
        after = kid.get(f"/api/v1/learner/assignments/{assignment_id}", headers=kh).json()
        assert after["draft"] is None and after["can_submit"] is False

    logged = {
        r["event_type"]: r
        for r in ledger_rows(
            ledger,
            "SELECT event_type, correct, elapsed_ms, shared_device FROM lms.learning_events "
            "WHERE learner_profile_id = %s",
            (world.learner_id,),
        )
    }
    assert (
        logged["answer_checked"]["correct"] is False
        and logged["answer_checked"]["elapsed_ms"] == 900
    )
    assert logged["submitted"]["shared_device"] is True
    assert "activity_opened" in logged

    with build_admin_app(api_factory, portal_factory, provider) as teacher:
        th = sign_in_password_only(teacher, world.teacher_email)
        board = teacher.get(f"/api/v1/teacher/assignments/{assignment_id}", headers=th)
        assert board.status_code == 200, board.text
        row = next(x for x in board.json()["learners"] if x["enrolment_id"] == world.enrolment_id)
        sid = row["attempts"][0]["id"]
        teacher.post(
            f"/api/v1/teacher/submissions/{sid}/review",
            json={
                "decision": "revision_requested",
                "feedback": "Good start",
                "next_step": "Explain q2",
            },
            headers=th,
        )

    with build_admin_app(api_factory, portal_factory, provider) as kid:
        kh = sign_in(kid, world.username, world.child_secret)
        assert (
            kid.get("/api/v1/learner/assignments", headers=kh).json()["items"][0]["state"]
            == "improve"
        )
        fb = kid.get("/api/v1/learner/feedback", headers=kh).json()["items"]
        assert fb[0]["feedback"] == "Good start"
        goals = kid.get("/api/v1/learner/goals", headers=kh).json()
        assert goals["from_teacher"][0]["next_step"] == "Explain q2"
        added = kid.post("/api/v1/learner/goals", json={"text": "Finish my maze game"}, headers=kh)
        assert added.status_code == 201
        gid = added.json()["mine"][0]["goal_id"]
        done = kid.post(f"/api/v1/learner/goals/{gid}/status", json={"status": "done"}, headers=kh)
        assert done.json()["mine"][0]["status"] == "done"
        second = kid.post(
            f"/api/v1/learner/assignments/{assignment_id}/submissions",
            json={"answers": {q1: "a"}, "evidence_note": "q2: forever repeats"},
            headers=kh,
        )
        assert second.status_code == 201

    with build_admin_app(api_factory, portal_factory, provider) as teacher:
        th = sign_in_password_only(teacher, world.teacher_email)
        board = teacher.get(f"/api/v1/teacher/assignments/{assignment_id}", headers=th).json()
        row = next(x for x in board["learners"] if x["enrolment_id"] == world.enrolment_id)
        teacher.post(
            f"/api/v1/teacher/submissions/{row['attempts'][0]['id']}/review",
            json={"decision": "reviewed", "feedback": "Clear explanation!"},
            headers=th,
        )
        sid2 = row["attempts"][0]["id"]

    with build_admin_app(api_factory, portal_factory, provider) as kid:
        kh = sign_in(kid, world.username, world.child_secret)
        portfolio = kid.get("/api/v1/learner/portfolio", headers=kh).json()["items"]
        assert [p["submission_id"] for p in portfolio] == [sid2]
        story = kid.put(
            f"/api/v1/learner/portfolio/{sid2}",
            json={"problem": "Loops were confusing", "what_i_changed": "I explained forever"},
            headers=kh,
        )
        assert (
            story.status_code == 200
            and story.json()["items"][0]["problem"] == "Loops were confusing"
        )
        assert kid.put(f"/api/v1/learner/portfolio/{sid}", json={}, headers=kh).status_code == 404

    # Another child (different class) cannot see or touch this assignment.
    with build_admin_app(api_factory, portal_factory, provider) as stranger:
        sh = sign_in(stranger, other.username, other.child_secret)
        assert stranger.get("/api/v1/learner/assignments", headers=sh).json()["items"] == []
        assert (
            stranger.get(f"/api/v1/learner/assignments/{assignment_id}", headers=sh).status_code
            == 404
        )
        assert (
            stranger.post(
                f"/api/v1/learner/assignments/{assignment_id}/submissions",
                json={"evidence_note": "not mine"},
                headers=sh,
            ).status_code
            == 404
        )
        assert (
            stranger.put(f"/api/v1/learner/portfolio/{sid2}", json={}, headers=sh).status_code
            == 404
        )
    # A parent cannot use learner routes.
    with build_admin_app(api_factory, portal_factory, provider) as parent:
        ph = sign_in(parent, world.parent_email, "our family learns together")
        assert parent.get("/api/v1/learner/assignments", headers=ph).status_code == 403

    with ledger.connect() as conn:
        conn.execute(
            "UPDATE lms.learning_events SET occurred_at = now() - interval '13 months' "
            "WHERE learner_profile_id = %s AND event_type = 'activity_opened'",
            (world.learner_id,),
        )
    assert ledger.scalar("SELECT lms.purge_learning_events()") >= 1
    remaining = ledger_rows(
        ledger,
        "SELECT event_type FROM lms.learning_events WHERE learner_profile_id = %s",
        (world.learner_id,),
    )
    assert "activity_opened" not in {r["event_type"] for r in remaining}


def ledger_rows(
    ledger: FixtureLedger, sql: str, params: tuple[object, ...]
) -> list[dict[str, object]]:
    with ledger.connect() as conn:
        return list(conn.execute(sql, params).fetchall())
