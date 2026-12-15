"""Database tests for learner reports (20261221000001_learner_reports).

The lead teacher assembles a draft from records, edits it, writes their own comment and submits;
an administrator returns it with a note, then releases it. Released reports never change, a new
version links to the previous one, and other teachers cannot see the report.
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


def test_report_draft_review_and_release(
    ledger: FixtureLedger,
    database_target: DatabaseTarget,
    api_factory: AsyncConnectionFactory,
    portal_factory: AsyncConnectionFactory,
) -> None:
    _ = database_target
    provider = FakeIdentityProvider()
    admin_email = register_admin(ledger, provider, "577215")
    lead_id, lead_email = register_teacher(ledger, provider)
    _, other_email = register_teacher(ledger, provider)
    prog_id = ledger.create_program("learner-reports", "open")
    prog_slug = str(ledger.scalar("SELECT slug FROM lms.programs WHERE id = %s", (prog_id,)))
    today = date.today()

    with build_admin_app(api_factory, portal_factory, provider) as admin:
        h = sign_in_admin(admin, admin_email, "577215")
        klass = admin.post(
            f"/api/v1/admin/programs/{prog_id}/classes",
            json={"name": "Report Group", "lead_teacher_account_id": str(lead_id)},
            headers=h,
        ).json()
        app_id = admitted_application(admin, ledger, h, prog_slug, "Amani")
        enrolment = admin.post(
            f"/api/v1/admin/applications/{app_id}/enrolment",
            json={"class_id": klass["id"]},
            headers=h,
        ).json()
        sessions = admin.post(
            f"/api/v1/admin/classes/{klass['id']}/sessions",
            json={
                "first_date": (today - timedelta(days=7)).isoformat(),
                "repeat_weekly_until": today.isoformat(),
            },
            headers=h,
        ).json()["items"]

    with ledger.connect() as conn:
        conn.execute(
            "UPDATE lms.enrolments SET enrolled_at = now() - interval '30 days' WHERE id = %s",
            (enrolment["id"],),
        )

    with build_admin_app(api_factory, portal_factory, provider) as teacher:
        th = sign_in_password_only(teacher, lead_email)
        for session, mark in zip(sessions, ("present", "late"), strict=True):
            res = teacher.put(
                f"/api/v1/teacher/sessions/{session['id']}/attendance",
                json={"entries": [{"enrolment_id": enrolment["id"], "status": mark}]},
                headers=th,
            )
            assert res.status_code == 200, res.text
        teacher.post(
            f"/api/v1/teacher/learners/{enrolment['id']}/observations",
            json={
                "session_id": sessions[1]["id"],
                "domain": "value",
                "focus": "integrity",
                "observation": "Credited her partner's idea when presenting.",
                "next_step": "Explain the circuit to a younger learner",
            },
            headers=th,
        )

        overview = teacher.get(f"/api/v1/teacher/classes/{klass['id']}/reports", headers=th)
        assert overview.status_code == 200
        assert overview.json()["items"][0]["teacher_report"] is None

        created = teacher.post(
            f"/api/v1/teacher/learners/{enrolment['id']}/reports",
            json={"audience": "parent"},
            headers=th,
        )
        assert created.status_code == 201, created.text
        report = created.json()
        assert report["status"] == "draft" and report["version"] == 1
        assert report["sources"] == {"attendance_sessions": 2, "observations": 1, "assessments": 0}
        by_key = {s["key"]: s["body"] for s in report["sections"]}
        assert by_key["attendance"].startswith("Attended 2 of 2 sessions")
        assert "Credited her partner" in by_key["values"]
        assert by_key["conversation_prompt"].startswith("Ask Amani")
        assert by_key["teacher_comment"] == ""
        assert created.headers["cache-control"].startswith("no-store")

        # Only one report in progress per audience.
        again = teacher.post(
            f"/api/v1/teacher/learners/{enrolment['id']}/reports",
            json={"audience": "parent"},
            headers=th,
        )
        assert again.status_code == 409

        # Submitting without the teacher's own comment is refused.
        early = teacher.post(
            f"/api/v1/teacher/reports/{report['id']}/submit",
            json={"expected_updated_at": report["updated_at"]},
            headers=th,
        )
        assert early.status_code == 422

        edits = [
            {"key": s["key"], "body": s["body"]}
            for s in report["sections"]
            if s["key"] != "teacher_comment"
        ] + [{"key": "teacher_comment", "body": "Amani has grown in confidence this term."}]
        saved = teacher.put(
            f"/api/v1/teacher/reports/{report['id']}/sections",
            json={"expected_updated_at": report["updated_at"], "sections": edits},
            headers=th,
        )
        assert saved.status_code == 200, saved.text
        saved_body = saved.json()
        stale = teacher.put(
            f"/api/v1/teacher/reports/{report['id']}/sections",
            json={"expected_updated_at": report["updated_at"], "sections": edits},
            headers=th,
        )
        assert stale.status_code == 409
        reordered = teacher.put(
            f"/api/v1/teacher/reports/{report['id']}/sections",
            json={"expected_updated_at": saved_body["updated_at"], "sections": edits[::-1]},
            headers=th,
        )
        assert reordered.status_code == 422

        # Refresh from records keeps the teacher's comment.
        refreshed = teacher.post(
            f"/api/v1/teacher/reports/{report['id']}/refresh",
            json={"expected_updated_at": saved_body["updated_at"]},
            headers=th,
        )
        assert refreshed.status_code == 200, refreshed.text
        refreshed_body = refreshed.json()
        comment = next(s for s in refreshed_body["sections"] if s["key"] == "teacher_comment")
        assert comment["body"] == "Amani has grown in confidence this term."

        submitted = teacher.post(
            f"/api/v1/teacher/reports/{report['id']}/submit",
            json={"expected_updated_at": refreshed_body["updated_at"]},
            headers=th,
        )
        assert submitted.status_code == 200, submitted.text
        assert submitted.json()["status"] == "submitted"
        assert submitted.json()["editable"] is False
        locked = teacher.put(
            f"/api/v1/teacher/reports/{report['id']}/sections",
            json={"expected_updated_at": submitted.json()["updated_at"], "sections": edits},
            headers=th,
        )
        assert locked.status_code == 422

    with build_admin_app(api_factory, portal_factory, provider) as other:
        oh = sign_in_password_only(other, other_email)
        assert other.get(f"/api/v1/teacher/reports/{report['id']}", headers=oh).status_code == 404
        assert other.get("/api/v1/admin/reports", headers=oh).status_code == 403

    with build_admin_app(api_factory, portal_factory, provider) as admin:
        h = sign_in_admin(admin, admin_email, "577215")
        queue = admin.get("/api/v1/admin/reports", headers=h).json()["items"]
        assert [r["id"] for r in queue] == [report["id"]]
        bare_return = admin.post(
            f"/api/v1/admin/reports/{report['id']}/review",
            json={"decision": "return"},
            headers=h,
        )
        assert bare_return.status_code == 422
        returned = admin.post(
            f"/api/v1/admin/reports/{report['id']}/review",
            json={"decision": "return", "note": "Please add one sentence about projects."},
            headers=h,
        )
        assert returned.status_code == 200, returned.text
        assert returned.json()["status"] == "returned"

    with build_admin_app(api_factory, portal_factory, provider) as teacher:
        th = sign_in_password_only(teacher, lead_email)
        current = teacher.get(f"/api/v1/teacher/reports/{report['id']}", headers=th).json()
        assert current["review_note"] == "Please add one sentence about projects."
        assert current["editable"] is True
        resubmitted = teacher.post(
            f"/api/v1/teacher/reports/{report['id']}/submit",
            json={"expected_updated_at": current["updated_at"]},
            headers=th,
        )
        assert resubmitted.status_code == 200

    with build_admin_app(api_factory, portal_factory, provider) as admin:
        h = sign_in_admin(admin, admin_email, "577215")
        released = admin.post(
            f"/api/v1/admin/reports/{report['id']}/review",
            json={"decision": "release"},
            headers=h,
        )
        assert released.status_code == 200
        assert released.json()["status"] == "released"
        assert released.json()["released_at"] is not None
        again = admin.post(
            f"/api/v1/admin/reports/{report['id']}/review",
            json={"decision": "return", "note": "Too late to return."},
            headers=h,
        )
        assert again.status_code == 409

    with build_admin_app(api_factory, portal_factory, provider) as teacher:
        th = sign_in_password_only(teacher, lead_email)
        v2 = teacher.post(
            f"/api/v1/teacher/learners/{enrolment['id']}/reports",
            json={"audience": "parent"},
            headers=th,
        )
        assert v2.status_code == 201
        assert v2.json()["version"] == 2
        assert v2.json()["previous_report_id"] == report["id"]
        rows = teacher.get(f"/api/v1/teacher/classes/{klass['id']}/reports", headers=th).json()
        parent = rows["items"][0]["parent_report"]
        assert (parent["version"], parent["status"]) == (2, "draft")
        future = teacher.post(
            f"/api/v1/teacher/learners/{enrolment['id']}/reports",
            json={"audience": "teacher", "period_end": (today + timedelta(days=1)).isoformat()},
            headers=th,
        )
        assert future.status_code == 422

    with ledger.connect() as conn:
        events = conn.execute(
            "SELECT event_type FROM lms.report_events WHERE report_id = %s ORDER BY occurred_at",
            (report["id"],),
        ).fetchall()
        assert [e["event_type"] for e in events] == [
            "created",
            "edited",
            "refreshed",
            "submitted",
            "returned",
            "submitted",
            "released",
        ]
