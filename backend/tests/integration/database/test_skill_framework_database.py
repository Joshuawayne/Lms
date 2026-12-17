"""Database tests for the program skill framework (20261228000001_skill_framework).

A teacher of the program proposes; the lead teacher (or an admin) approves, and their own changes
apply at once. Names stay unique, skills cannot build on themselves in a loop, tags stay inside
one program's framework, merging moves tags and history, and the admin meeting view counts
stuck learners by skill without naming anyone. Teachers outside the program see nothing.
"""

from __future__ import annotations

from datetime import date

from support.admin_portal import (
    build_admin_app,
    register_teacher,
    sign_in_admin,
    sign_in_password_only,
)
from support.database_target import DatabaseTarget
from support.fixture_ledger import FixtureLedger
from support.learner_portal import build_learner_world, sign_in

from app.infrastructure.database.connection import AsyncConnectionFactory
from app.modules.identity.infrastructure.in_memory import FakeIdentityProvider

QUIZ_TEMPLATE = "6a1c0f00-0000-4000-8000-000000000002"


def test_skill_framework_lifecycle(
    ledger: FixtureLedger,
    database_target: DatabaseTarget,
    api_factory: AsyncConnectionFactory,
    portal_factory: AsyncConnectionFactory,
) -> None:
    _ = database_target
    provider = FakeIdentityProvider()
    world = build_learner_world(ledger, provider, api_factory, portal_factory, age=10)
    program_id = str(
        ledger.scalar("SELECT program_id FROM lms.program_classes WHERE id = %s", (world.class_id,))
    )
    _, colleague_email = register_teacher(ledger, provider)
    outsider_id, outsider_email = register_teacher(ledger, provider)
    other_program = ledger.create_program("elsewhere", "open")
    with ledger.connect() as conn:
        conn.execute(
            "UPDATE lms.account_role_assignments SET program_id = %s WHERE account_id = %s",
            (other_program, outsider_id),
        )
    base = f"/api/v1/skills/programs/{program_id}"

    # A colleague (teacher of the program, not a lead) proposes; nothing applies yet.
    with build_admin_app(api_factory, portal_factory, provider) as colleague:
        ch = sign_in_password_only(colleague, colleague_email)
        res = colleague.post(
            f"{base}/changes",
            json={"kind": "add", "name": "  Loops ", "area": "technical", "reason": "Week 1"},
            headers=ch,
        )
        assert res.status_code == 201, res.text
        body = res.json()
        assert body["applied"] is False and body["framework"]["skills"] == []
        assert body["framework"]["can_approve"] is False
        loops_change = body["change_id"]
        bad = colleague.post(f"{base}/changes", json={"kind": "add", "name": "X"}, headers=ch)
        assert bad.status_code == 422
        self_decide = colleague.post(
            f"/api/v1/skills/changes/{loops_change}/decision",
            json={"decision": "approve"},
            headers=ch,
        )
        assert self_decide.status_code == 403
        extra = colleague.post(
            f"{base}/changes",
            json={"kind": "add", "name": "Pitching", "area": "business"},
            headers=ch,
        ).json()["change_id"]
        assert (
            colleague.post(f"/api/v1/skills/changes/{extra}/withdraw", headers=ch).status_code
            == 204
        )
        spam = colleague.post(
            f"{base}/changes",
            json={"kind": "add", "name": "Juggling", "area": "creative"},
            headers=ch,
        ).json()["change_id"]

    # A teacher of another program sees and changes nothing.
    with build_admin_app(api_factory, portal_factory, provider) as outsider:
        oh = sign_in_password_only(outsider, outsider_email)
        assert outsider.get(base, headers=oh).status_code == 403
        assert (
            outsider.post(
                f"{base}/changes",
                json={"kind": "add", "name": "Hacking", "area": "technical"},
                headers=oh,
            ).status_code
            == 403
        )
        assert all(
            p["program_id"] != program_id
            for p in outsider.get("/api/v1/skills/programs", headers=oh).json()["items"]
        )

    # The lead teacher approves, rejects with a reason, and edits directly.
    with build_admin_app(api_factory, portal_factory, provider) as lead:
        lh = sign_in_password_only(lead, world.teacher_email)
        mine = lead.get("/api/v1/skills/programs", headers=lh).json()["items"]
        assert any(
            p["program_id"] == program_id and p["can_approve"] and p["pending_count"] == 2
            for p in mine
        )
        ok = lead.post(
            f"/api/v1/skills/changes/{loops_change}/decision",
            json={"decision": "approve"},
            headers=lh,
        )
        assert ok.status_code == 200, ok.text
        loops = ok.json()["skill_id"]
        assert [s["name"] for s in ok.json()["framework"]["skills"]] == ["Loops"]
        again = lead.post(
            f"/api/v1/skills/changes/{loops_change}/decision",
            json={"decision": "approve"},
            headers=lh,
        )
        assert again.status_code == 409
        assert (
            lead.post(
                f"/api/v1/skills/changes/{spam}/decision", json={"decision": "reject"}, headers=lh
            ).status_code
            == 422
        )
        rejected = lead.post(
            f"/api/v1/skills/changes/{spam}/decision",
            json={"decision": "reject", "note": "Not part of this program"},
            headers=lh,
        ).json()
        assert (
            next(c for c in rejected["framework"]["changes"] if c["change_id"] == spam)["status"]
            == "rejected"
        )

        direct = lead.post(
            f"{base}/changes",
            json={
                "kind": "add",
                "name": "Debugging",
                "area": "technical",
                "builds_on_skill_id": loops,
            },
            headers=lh,
        ).json()
        assert direct["applied"] is True
        debugging = direct["skill_id"]
        dup = lead.post(
            f"{base}/changes", json={"kind": "add", "name": "loops", "area": "creative"}, headers=lh
        )
        assert dup.status_code == 422 and "already has" in dup.json()["detail"]
        loop = lead.post(
            f"{base}/changes",
            json={"kind": "edit", "skill_id": loops, "builds_on_skill_id": debugging},
            headers=lh,
        )
        assert loop.status_code == 422
        renamed = lead.post(
            f"{base}/changes",
            json={"kind": "edit", "skill_id": loops, "name": "Loops and repeats"},
            headers=lh,
        ).json()
        assert any(
            s["skill_id"] == loops and s["name"] == "Loops and repeats"
            for s in renamed["framework"]["skills"]
        )

        # Tag the quiz template for this program: whole activity → Loops, question q1 → Debugging.
        tags_url = f"/api/v1/skills/activities/{QUIZ_TEMPLATE}/tags"
        res = lead.put(tags_url, json={"program_id": program_id, "skill_ids": [loops]}, headers=lh)
        assert res.status_code == 200, res.text
        res = lead.put(
            tags_url,
            json={"program_id": program_id, "block_id": "q1", "skill_ids": [debugging]},
            headers=lh,
        )
        assert {(t["block_id"], t["skill_id"]) for t in res.json()["tags"]} == {
            ("", loops),
            ("q1", debugging),
        }
        assert any(f["program_id"] == program_id for f in res.json()["frameworks"])
        assert (
            lead.put(
                tags_url,
                json={"program_id": program_id, "block_id": "nope", "skill_ids": [loops]},
                headers=lh,
            ).status_code
            == 422
        )
        assert (
            lead.put(
                tags_url, json={"program_id": str(other_program), "skill_ids": [loops]}, headers=lh
            ).status_code
            == 422
        )

        tpl = lead.get(f"/api/v1/teacher/activities/{QUIZ_TEMPLATE}", headers=lh).json()
        assignment = lead.post(
            f"/api/v1/teacher/classes/{world.class_id}/assignments",
            json={"activity_version_id": tpl["versions"][0]["id"], "title": "Loops quiz"},
            headers=lh,
        ).json()["id"]

    # The learner checks q1 wrong twice: they are stuck on Debugging.
    with build_admin_app(api_factory, portal_factory, provider) as kid:
        kh = sign_in(kid, world.username, world.child_secret)
        for _ in range(2):
            res = kid.post(
                f"/api/v1/learner/assignments/{assignment}/check",
                json={"answers": {"q1": "b"}},
                headers=kh,
            )
            assert res.status_code == 200, res.text

    with build_admin_app(api_factory, portal_factory, provider) as admin:
        ah = sign_in_admin(admin, world.admin_email, world.admin_code)
        view = admin.get(f"/api/v1/admin/programs/{program_id}/skill-meeting", headers=ah)
        assert view.status_code == 200, view.text
        v = view.json()
        assert [(s["name"], s["learners"]) for s in v["stuck"]] == [("Debugging", 1)]
        gap = next(c for c in v["class_gaps"] if c["class_id"] == world.class_id)
        assert gap["covered"] == 2 and gap["missing"] == []
        assert any("stuck on Debugging" in a for a in v["agenda"])
        assert v["last_meeting_on"] is None and v["pending"] == []

        # Admin merges Debugging into Loops: the tag and the stuck learner move with it.
        merged = admin.post(
            f"{base}/changes",
            json={"kind": "merge", "skill_id": debugging, "into_skill_id": loops},
            headers=ah,
        ).json()
        assert merged["applied"] is True
        assert [s["name"] for s in merged["framework"]["skills"]] == ["Loops and repeats"]
        assert ledger.scalar("SELECT lms.resolve_skill(%s)", (debugging,)) == ledger.scalar(
            "SELECT %s::uuid", (loops,)
        )
        v = admin.get(f"/api/v1/admin/programs/{program_id}/skill-meeting", headers=ah).json()
        assert [(s["name"], s["learners"]) for s in v["stuck"]] == [("Loops and repeats", 1)]
        retire_merged = admin.post(
            f"{base}/changes", json={"kind": "retire", "skill_id": debugging}, headers=ah
        )
        assert retire_merged.status_code == 404

        recorded = admin.post(
            f"/api/v1/admin/programs/{program_id}/skill-meetings",
            json={"held_on": date.today().isoformat(), "notes": "Agreed first skills"},
            headers=ah,
        )
        assert recorded.status_code == 200, recorded.text
        assert recorded.json()["last_meeting_on"] == date.today().isoformat()
        assert recorded.json()["meetings"][0]["notes"] == "Agreed first skills"

    with build_admin_app(api_factory, portal_factory, provider) as lead:
        lh = sign_in_password_only(lead, world.teacher_email)
        assert (
            lead.get(f"/api/v1/admin/programs/{program_id}/skill-meeting", headers=lh).status_code
            == 403
        )
        tags = lead.get(f"/api/v1/skills/activities/{QUIZ_TEMPLATE}/tags", headers=lh).json()[
            "tags"
        ]
        assert {(t["block_id"], t["skill_id"]) for t in tags} == {("", loops), ("q1", loops)}
