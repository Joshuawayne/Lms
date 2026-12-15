"""Database tests for the activity library, assignments and submissions
(20261222000001_activities_assignments_submissions).

A teacher duplicates a template, edits and publishes versions, assigns version 1 to their class,
records learners' work, reviews it with feedback and requests a revision. The assignment keeps
version 1 after version 2 is published; drafts stay private; other teachers see nothing.
"""

from __future__ import annotations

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

QUIZ_TEMPLATE = "6a1c0f00-0000-4000-8000-000000000002"


def test_activity_versions_assignments_and_review(
    ledger: FixtureLedger,
    database_target: DatabaseTarget,
    api_factory: AsyncConnectionFactory,
    portal_factory: AsyncConnectionFactory,
) -> None:
    _ = database_target
    provider = FakeIdentityProvider()
    admin_email = register_admin(ledger, provider, "141421")
    lead_id, lead_email = register_teacher(ledger, provider)
    other_id, other_email = register_teacher(ledger, provider)
    prog_id = ledger.create_program("activities-work", "open")
    prog_slug = str(ledger.scalar("SELECT slug FROM lms.programs WHERE id = %s", (prog_id,)))

    with build_admin_app(api_factory, portal_factory, provider) as admin:
        h = sign_in_admin(admin, admin_email, "141421")
        klass = admin.post(
            f"/api/v1/admin/programs/{prog_id}/classes",
            json={"name": "Builders", "lead_teacher_account_id": str(lead_id)},
            headers=h,
        ).json()
        other_class = admin.post(
            f"/api/v1/admin/programs/{prog_id}/classes",
            json={"name": "Others", "lead_teacher_account_id": str(other_id)},
            headers=h,
        ).json()
        enrolled = {}
        for name in ("Amani", "Baraka"):
            app_id = admitted_application(admin, ledger, h, prog_slug, name)
            enrolled[name] = admin.post(
                f"/api/v1/admin/applications/{app_id}/enrolment",
                json={"class_id": klass["id"]},
                headers=h,
            ).json()["id"]

    with build_admin_app(api_factory, portal_factory, provider) as teacher:
        th = sign_in_password_only(teacher, lead_email)
        library = teacher.get("/api/v1/teacher/activities", headers=th)
        assert library.status_code == 200
        body = library.json()
        assert body["contract"]["contract_version"] == 1
        assert len(body["contract"]["block_types"]) == 8
        templates = [i for i in body["items"] if i["is_template"]]
        assert len(templates) == 3 and all(t["latest_version"] == 1 for t in templates)

        # Duplicate the quiz template into my own draft; the template itself is read-only.
        tpl = teacher.get(f"/api/v1/teacher/activities/{QUIZ_TEMPLATE}", headers=th).json()
        assert tpl["can_edit"] is False and tpl["draft"] is None
        dup = teacher.post(
            f"/api/v1/teacher/activities/{QUIZ_TEMPLATE}/duplicate", json={}, headers=th
        )
        assert dup.status_code == 201, dup.text
        mine = dup.json()
        assert mine["can_edit"] is True and mine["versions"] == []
        assert mine["draft"]["title"] == "Copy of Loops check-in quiz"
        assert mine["based_on_version_id"] == tpl["versions"][0]["id"]
        draft = mine["draft"]

        # Autosave with the template's blocks unchanged (they meet the contract), then publish v1.
        saved = teacher.put(
            f"/api/v1/teacher/activities/{mine['id']}/draft",
            json={
                "expected_updated_at": draft["updated_at"],
                "title": "Loops quiz",
                "summary": draft["summary"],
                "category": "quiz",
                "blocks": draft["blocks"],
            },
            headers=th,
        )
        assert saved.status_code == 200, saved.text
        stamp = saved.json()["updated_at"]
        stale = teacher.put(
            f"/api/v1/teacher/activities/{mine['id']}/draft",
            json={
                "expected_updated_at": draft["updated_at"],
                "title": "Loops quiz",
                "category": "quiz",
                "blocks": draft["blocks"],
            },
            headers=th,
        )
        assert stale.status_code == 409
        broken = teacher.put(
            f"/api/v1/teacher/activities/{mine['id']}/draft",
            json={
                "expected_updated_at": stamp,
                "title": "Loops quiz",
                "category": "quiz",
                "blocks": [{"id": "x", "type": "hologram", "data": {}}],
            },
            headers=th,
        )
        assert broken.status_code == 422
        v1 = teacher.post(
            f"/api/v1/teacher/activities/{mine['id']}/publish",
            json={"expected_updated_at": stamp},
            headers=th,
        ).json()
        assert [v["version"] for v in v1["versions"]] == [1]
        assert v1["has_unpublished_changes"] is False
        v1_id = v1["versions"][0]["id"]

        # Assign v1 to my class; not to someone else's.
        due = (date.today() + timedelta(days=7)).isoformat()
        created = teacher.post(
            f"/api/v1/teacher/classes/{klass['id']}/assignments",
            json={"activity_version_id": v1_id, "title": "Loops check", "due_on": due},
            headers=th,
        )
        assert created.status_code == 201, created.text
        board = created.json()
        assert board["activity_version"] == 1
        assert {lr["progress"] for lr in board["learners"]} == {"not_started"}
        assert (
            teacher.post(
                f"/api/v1/teacher/classes/{other_class['id']}/assignments",
                json={"activity_version_id": v1_id, "title": "Sneaky"},
                headers=th,
            ).status_code
            == 404
        )

        # Change the draft and publish v2: the assignment still uses v1.
        detail = teacher.get(f"/api/v1/teacher/activities/{mine['id']}", headers=th).json()
        more = [
            *detail["draft"]["blocks"],
            {"id": "r9", "type": "reflection", "data": {"prompts": ["What did you learn?"]}},
        ]
        stamp2 = teacher.put(
            f"/api/v1/teacher/activities/{mine['id']}/draft",
            json={
                "expected_updated_at": detail["draft"]["updated_at"],
                "title": "Loops quiz",
                "category": "quiz",
                "blocks": more,
            },
            headers=th,
        ).json()["updated_at"]
        teacher.post(
            f"/api/v1/teacher/activities/{mine['id']}/publish",
            json={"expected_updated_at": stamp2},
            headers=th,
        )
        board = teacher.get(f"/api/v1/teacher/assignments/{board['id']}", headers=th).json()
        assert board["activity_version"] == 1
        assert [b["id"] for b in board["blocks"]] == ["q1", "q2", "q3"]

        # Record Amani's answers (checked for feedback only) and Baraka's in-person work.
        amani = teacher.post(
            f"/api/v1/teacher/assignments/{board['id']}/learners/{enrolled['Amani']}/submissions",
            json={"answers": {"q1": "a", "q2": "a", "q3": "Washing machine cycles"}},
            headers=th,
        )
        assert amani.status_code == 201, amani.text
        a_row = next(
            lr for lr in amani.json()["learners"] if lr["enrolment_id"] == enrolled["Amani"]
        )
        checks = a_row["attempts"][0]["answer_checks"]
        assert checks["q1"]["correct"] is True and checks["q2"]["correct"] is False
        assert checks["q3"]["correct"] is None
        assert "score" not in a_row["attempts"][0]
        bad_answer = teacher.post(
            f"/api/v1/teacher/assignments/{board['id']}/learners/{enrolled['Baraka']}/submissions",
            json={"answers": {"q1": "z"}},
            headers=th,
        )
        assert bad_answer.status_code == 422
        baraka = teacher.post(
            f"/api/v1/teacher/assignments/{board['id']}/learners/{enrolled['Baraka']}/submissions",
            json={
                "evidence_note": "Answered aloud in class.",
                "evidence_url": "https://scratch.mit.edu/projects/1",
            },
            headers=th,
        ).json()
        b_row = next(lr for lr in baraka["learners"] if lr["enrolment_id"] == enrolled["Baraka"])
        b_sub = b_row["attempts"][0]
        twice = teacher.post(
            f"/api/v1/teacher/assignments/{board['id']}/learners/{enrolled['Baraka']}/submissions",
            json={"evidence_note": "Again"},
            headers=th,
        )
        assert twice.status_code == 409

        # Review: feedback is required; a revision request allows attempt 2 and keeps attempt 1.
        vague = teacher.post(
            f"/api/v1/teacher/submissions/{b_sub['id']}/review",
            json={"decision": "reviewed", "feedback": "ok"},
            headers=th,
        )
        assert vague.status_code == 422
        revise = teacher.post(
            f"/api/v1/teacher/submissions/{b_sub['id']}/review",
            json={
                "decision": "revision_requested",
                "feedback": "Your forever loop works; add a wait so the sprite is visible.",
                "next_step": "Add a wait block inside the loop",
            },
            headers=th,
        )
        assert revise.status_code == 200, revise.text
        again = teacher.post(
            f"/api/v1/teacher/assignments/{board['id']}/learners/{enrolled['Baraka']}/submissions",
            json={"evidence_note": "Added wait 0.5 seconds."},
            headers=th,
        ).json()
        b_row = next(lr for lr in again["learners"] if lr["enrolment_id"] == enrolled["Baraka"])
        assert [a["attempt"] for a in b_row["attempts"]] == [2, 1]
        assert b_row["progress"] == "submitted"
        assert b_row["attempts"][1]["status"] == "revision_requested"

        summary = teacher.get(
            f"/api/v1/teacher/classes/{klass['id']}/assignments", headers=th
        ).json()
        row = summary["items"][0]
        assert (row["submitted"], row["not_started"], row["active_learners"]) == (2, 0, 2)

        closed = teacher.post(f"/api/v1/teacher/assignments/{board['id']}/close", headers=th)
        assert closed.json()["status"] == "closed"

    with build_admin_app(api_factory, portal_factory, provider) as other:
        oh = sign_in_password_only(other, other_email)
        # My published versions are shared; my draft and my class's assignment are not.
        shared = other.get(f"/api/v1/teacher/activities/{mine['id']}", headers=oh).json()
        assert shared["can_edit"] is False and shared["draft"] is None
        assert len(shared["versions"]) == 2
        assert (
            other.get(f"/api/v1/teacher/assignments/{board['id']}", headers=oh).status_code == 404
        )
        fresh = other.post(
            "/api/v1/teacher/activities",
            json={"title": "Private idea", "category": "lesson", "blocks": []},
            headers=oh,
        ).json()
        assert (
            other.post(
                f"/api/v1/teacher/activities/{fresh['id']}/publish",
                json={"expected_updated_at": fresh["draft"]["updated_at"]},
                headers=oh,
            ).status_code
            == 422
        )

    with build_admin_app(api_factory, portal_factory, provider) as teacher:
        th = sign_in_password_only(teacher, lead_email)
        listing = teacher.get("/api/v1/teacher/activities", headers=th).json()["items"]
        assert all(i["activity_id"] != fresh["id"] for i in listing)  # unpublished draft hidden
        assert (
            teacher.get(f"/api/v1/teacher/activities/{fresh['id']}", headers=th).status_code == 404
        )
