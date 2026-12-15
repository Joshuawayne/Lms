"""Database tests for versioned rubrics and project assessment (20261219000001_project_assessments).

A lead teacher assesses a project per criterion against the built-in rubric, publishes their own
rubric and a second version of it, and follows up the assessment's next step. Old versions stay
unchanged, nothing is totalled, and learners outside their classes are not found.
"""

from __future__ import annotations

import asyncio
import uuid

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

BUILT_IN = "5f0b6a8e-1c3d-4e2f-9a7b-000000000001"


def test_teacher_assesses_projects_with_versioned_rubrics(
    ledger: FixtureLedger,
    database_target: DatabaseTarget,
    api_factory: AsyncConnectionFactory,
    portal_factory: AsyncConnectionFactory,
) -> None:
    _ = database_target
    provider = FakeIdentityProvider()
    admin_email = register_admin(ledger, provider, "314159")
    lead_id, lead_email = register_teacher(ledger, provider)
    other_id, other_email = register_teacher(ledger, provider)
    prog_id = ledger.create_program("project-assessment", "open")
    prog_slug = str(ledger.scalar("SELECT slug FROM lms.programs WHERE id = %s", (prog_id,)))

    with build_admin_app(api_factory, portal_factory, provider) as admin:
        h = sign_in_admin(admin, admin_email, "314159")
        mine = admin.post(
            f"/api/v1/admin/programs/{prog_id}/classes",
            json={"name": "Builders", "lead_teacher_account_id": str(lead_id)},
            headers=h,
        ).json()
        theirs = admin.post(
            f"/api/v1/admin/programs/{prog_id}/classes",
            json={"name": "Elsewhere", "lead_teacher_account_id": str(other_id)},
            headers=h,
        ).json()
        enrolled: dict[str, str] = {}
        for name, class_id in (("Amani", mine["id"]), ("Chebet", theirs["id"])):
            app_id = admitted_application(admin, ledger, h, prog_slug, name)
            res = admin.post(
                f"/api/v1/admin/applications/{app_id}/enrolment",
                json={"class_id": class_id},
                headers=h,
            )
            assert res.status_code == 200, res.text
            enrolled[name] = res.json()["id"]

    with build_admin_app(api_factory, portal_factory, provider) as teacher:
        th = sign_in_password_only(teacher, lead_email)

        listing = teacher.get("/api/v1/teacher/rubrics", headers=th).json()
        assert [lv["value"] for lv in listing["levels"]] == [
            "beginning",
            "developing",
            "achieving",
            "exceeding",
        ]
        built_in = next(r for r in listing["items"] if r["id"] == BUILT_IN)
        assert len(built_in["criteria"]) == 7
        criteria = {c["label"]: c["id"] for c in built_in["criteria"]}

        recorded = teacher.post(
            f"/api/v1/teacher/learners/{enrolled['Amani']}/assessments",
            json={
                "rubric_id": BUILT_IN,
                "project_title": "Arduino traffic light",
                "ratings": [
                    {"criterion_id": criteria["Functionality"], "level": "exceeding"},
                    {
                        "criterion_id": criteria["Problem solving"],
                        "level": "developing",
                        "comment": "Found the loose wire with help.",
                    },
                ],
                "group_project": True,
                "contribution": "Wrote the timing code and tested each LED.",
                "overall_feedback": "The timing is spot on.",
                "next_step": "Add a pedestrian button",
            },
            headers=th,
        )
        assert recorded.status_code == 201, recorded.text
        growth = recorded.json()["growth"]
        assessment = growth["assessments"][0]
        assert assessment["rated"] == 2
        assert len(assessment["criteria"]) == 7
        levels = {c["label"]: c["level"] for c in assessment["criteria"]}
        assert levels["Functionality"] == "exceeding"
        assert levels["Creativity"] is None  # not assessed — not "beginning"
        for forbidden in ("score", "total", "grade", "average"):
            assert forbidden not in assessment
        # Assessments are kept apart from the competency/value coverage map.
        assert all(c["observations"] == 0 for c in growth["coverage"])
        follow_up = growth["suggestions"][0]
        assert follow_up["kind"] == "follow_up_next_step"
        assert follow_up["source"] == "assessment"
        assert follow_up["item_id"] == assessment["id"]

        steps = teacher.get("/api/v1/teacher/next-steps", headers=th).json()["items"]
        assert [(s["source"], s["next_step"]) for s in steps] == [
            ("assessment", "Add a pedestrian button")
        ]
        guidance = teacher.get(f"/api/v1/teacher/classes/{mine['id']}/guidance", headers=th)
        assert guidance.json()["learners"][0]["open_next_steps"][0]["source"] == "assessment"

        recent = teacher.get("/api/v1/teacher/assessments", headers=th).json()["items"]
        assert [(a["project_title"], a["rated"], a["criteria"]) for a in recent] == [
            ("Arduino traffic light", 2, 7)
        ]
        detail = teacher.get(f"/api/v1/teacher/assessments/{assessment['id']}", headers=th)
        assert detail.status_code == 200
        assert detail.json()["contribution"] == "Wrote the timing code and tested each LED."

        # Database-enforced rules.
        group_without_contribution = teacher.post(
            f"/api/v1/teacher/learners/{enrolled['Amani']}/assessments",
            json={
                "rubric_id": BUILT_IN,
                "project_title": "Group robot",
                "ratings": [{"criterion_id": criteria["Creativity"], "level": "achieving"}],
                "group_project": True,
            },
            headers=th,
        )
        assert group_without_contribution.status_code == 422

        # Publish a rubric, then a second version; version 1 stays as it was.
        v1 = teacher.post(
            "/api/v1/teacher/rubrics",
            json={
                "title": "Scratch game",
                "criteria": [
                    {"label": "Playable", "look_for": "The game starts, runs and ends."},
                    {"label": "Debugging", "look_for": "Finds a bug and explains the fix."},
                ],
            },
            headers=th,
        )
        assert v1.status_code == 201, v1.text
        v1_body = v1.json()
        v2 = teacher.post(
            "/api/v1/teacher/rubrics",
            json={
                "title": "Scratch game",
                "criteria": [
                    {"label": "Playable", "look_for": "The game starts, runs and ends."},
                    {"label": "Debugging", "look_for": "Finds a bug and explains the fix."},
                    {"label": "Story", "look_for": "The game has a clear goal or story."},
                ],
                "based_on_rubric_id": v1_body["id"],
            },
            headers=th,
        ).json()
        assert (v2["family_id"], v2["version"]) == (v1_body["family_id"], 2)
        latest = teacher.get("/api/v1/teacher/rubrics", headers=th).json()["items"]
        family = [r for r in latest if r["family_id"] == v1_body["family_id"]]
        assert [r["version"] for r in family] == [2]
        old = teacher.get(f"/api/v1/teacher/rubrics/{v1_body['id']}", headers=th).json()
        assert len(old["criteria"]) == 2 and old["is_latest"] is False

        # A criterion from another rubric version is refused.
        mixed = teacher.post(
            f"/api/v1/teacher/learners/{enrolled['Amani']}/assessments",
            json={
                "rubric_id": v1_body["id"],
                "project_title": "Maze game",
                "ratings": [{"criterion_id": v2["criteria"][2]["id"], "level": "achieving"}],
            },
            headers=th,
        )
        assert mixed.status_code == 422

        # Follow up the assessment's next step.
        closed = teacher.post(
            f"/api/v1/teacher/assessments/{assessment['id']}/next-step",
            json={"status": "done", "note": "Added it the next week."},
            headers=th,
        )
        assert closed.status_code == 200, closed.text
        assert closed.json()["assessments"][0]["next_step_status"] == "done"
        assert teacher.get("/api/v1/teacher/next-steps", headers=th).json()["items"] == []

        # Not theirs → not found.
        assert (
            teacher.post(
                f"/api/v1/teacher/learners/{enrolled['Chebet']}/assessments",
                json={
                    "rubric_id": BUILT_IN,
                    "project_title": "Somebody else's",
                    "ratings": [{"criterion_id": criteria["Creativity"], "level": "achieving"}],
                },
                headers=th,
            ).status_code
            == 404
        )

    with build_admin_app(api_factory, portal_factory, provider) as other:
        oh = sign_in_password_only(other, other_email)
        assert (
            other.get(f"/api/v1/teacher/assessments/{assessment['id']}", headers=oh)
        ).status_code == 404
        # Rubrics are shared across teachers.
        shared = other.get("/api/v1/teacher/rubrics", headers=oh).json()["items"]
        assert any(r["family_id"] == v1_body["family_id"] for r in shared)

    async def probe() -> None:
        async with portal_factory() as conn:
            cur = await conn.execute("SELECT count(*) FROM lms.project_assessments")
            row = await cur.fetchone()
            assert row is not None and row[0] == 0
        async with api_factory() as conn:
            with pytest.raises(psycopg.errors.InsufficientPrivilege):
                await conn.execute("SELECT count(*) FROM lms.rubrics")

    asyncio.run(probe())
    _ = uuid
