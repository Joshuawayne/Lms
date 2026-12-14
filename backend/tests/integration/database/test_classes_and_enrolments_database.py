"""Database-backed tests for classes and enrolments (20261215000001_classes_and_enrolments.sql).

Runs the real FastAPI app against the isolated lms_test database: administrator MFA and CSRF,
SECURITY DEFINER write functions, admin-only RLS reads, audit events and capacity overrides.
"""

from __future__ import annotations

import asyncio
import uuid

import psycopg
import pytest
from support.admin_portal import (
    ORIGIN,
    admitted_application,
    build_admin_app,
    register_admin,
    sign_in_admin,
)
from support.database_target import DatabaseTarget
from support.fixture_ledger import FixtureLedger

from app.infrastructure.database.connection import AsyncConnectionFactory
from app.modules.identity.infrastructure.in_memory import FakeIdentityProvider


def test_class_setup_enrolment_capacity_override_and_withdrawal(
    ledger: FixtureLedger,
    database_target: DatabaseTarget,
    api_factory: AsyncConnectionFactory,
    portal_factory: AsyncConnectionFactory,
) -> None:
    _ = database_target
    provider = FakeIdentityProvider()
    admin_email = register_admin(ledger, provider, "135790")
    teacher_id, _ = ledger.create_account(status="active", roles=("teacher",))
    not_teacher_id, _ = ledger.create_account(status="active", roles=("parent",))

    prog_id = ledger.create_program("classes", "open")
    prog_slug = str(ledger.scalar("SELECT slug FROM lms.programs WHERE id = %s", (prog_id,)))
    with ledger.connect() as conn:
        conn.execute("UPDATE lms.programs SET max_enrolments = 5 WHERE id = %s", (prog_id,))

    with build_admin_app(api_factory, portal_factory, provider) as client:
        headers = sign_in_admin(client, admin_email, "135790")
        classes_url = f"/api/v1/admin/programs/{prog_id}/classes"

        teachers = client.get(f"/api/v1/admin/teachers?program_id={prog_id}", headers=headers)
        assert teachers.status_code == 200
        teacher_ids = {t["account_id"] for t in teachers.json()["items"]}
        assert str(teacher_id) in teacher_ids
        assert str(not_teacher_id) not in teacher_ids

        # Lead teacher must actually hold the teacher role.
        bad_teacher = client.post(
            classes_url,
            json={"name": "Group X", "lead_teacher_account_id": str(not_teacher_id)},
            headers=headers,
        )
        assert bad_teacher.status_code == 422, bad_teacher.text

        created = client.post(
            classes_url,
            json={
                "name": "Saturday Group A",
                "schedule_notes": "Saturdays 09:00-12:00",
                "starts_on": "2027-01-09",
                "ends_on": "2027-03-27",
                "capacity": 1,
                "lead_teacher_account_id": str(teacher_id),
            },
            headers=headers,
        )
        assert created.status_code == 201, created.text
        group = created.json()
        assert group["status"] == "planned"
        assert group["active_enrolment_count"] == 0
        assert group["lead_teacher_account_id"] == str(teacher_id)

        duplicate = client.post(classes_url, json={"name": " saturday group a "}, headers=headers)
        assert duplicate.status_code == 409

        listing = client.get(classes_url, headers=headers).json()
        assert listing["program_capacity"] == 5
        assert [c["name"] for c in listing["items"]] == ["Saturday Group A"]

        # An application that is matched but not approved cannot take a seat.
        pending_app = admitted_application(
            client, ledger, headers, prog_slug, "Pending", approve=False
        )
        pending = client.post(
            f"/api/v1/admin/applications/{pending_app}/enrolment",
            json={"class_id": group["id"]},
            headers=headers,
        )
        assert pending.status_code == 422
        assert "Only approved" in pending.json()["detail"]

        first_app = admitted_application(client, ledger, headers, prog_slug, "Amani")
        enrol_url = f"/api/v1/admin/applications/{first_app}/enrolment"
        first = client.post(
            enrol_url, json={"class_id": group["id"], "notes": "Bring laptop"}, headers=headers
        )
        assert first.status_code == 200, first.text
        first_body = first.json()
        assert first_body["status"] == "active"
        assert first_body["class_name"] == "Saturday Group A"
        assert first_body["learner_name"] == "Amani Wanjiru"
        assert first_body["capacity_override_reason"] is None

        replay = client.post(enrol_url, json={"class_id": group["id"]}, headers=headers)
        assert replay.status_code == 200
        assert replay.json()["id"] == first_body["id"]

        # Class is now full: refused with a distinct title until a reason is recorded.
        second_app = admitted_application(client, ledger, headers, prog_slug, "Baraka")
        second_url = f"/api/v1/admin/applications/{second_app}/enrolment"
        full = client.post(second_url, json={"class_id": group["id"]}, headers=headers)
        assert full.status_code == 409
        assert full.json()["title"] == "Capacity Reached"
        assert "class 1/1" in full.json()["detail"]

        over = client.post(
            second_url,
            json={"class_id": group["id"], "capacity_override_reason": "Sibling of Amani"},
            headers=headers,
        )
        assert over.status_code == 200, over.text
        assert over.json()["capacity_override_reason"] == "Sibling of Amani"

        with ledger.connect() as conn:
            rows = conn.execute(
                "SELECT ev.event_type::text AS event_type, count(*) AS n "
                "FROM lms.enrolment_events ev JOIN lms.enrolments e ON e.id = ev.enrolment_id "
                "WHERE e.class_id = %s GROUP BY 1",
                (uuid.UUID(group["id"]),),
            ).fetchall()
        event_counts = {r["event_type"]: r["n"] for r in rows}
        assert event_counts == {"enrolled": 2, "capacity_overridden": 1}
        # Enrolment never changes the admissions decision.
        assert (
            ledger.scalar(
                "SELECT status::text FROM lms.enrolment_applications WHERE id = %s", (first_app,)
            )
            == "approved"
        )

        # Withdraw keeps the record and frees the seat count.
        withdraw = client.post(
            f"/api/v1/admin/enrolments/{first_body['id']}/withdraw",
            json={"reason": "Family relocated to Mombasa"},
            headers=headers,
        )
        assert withdraw.status_code == 200, withdraw.text
        assert withdraw.json()["status"] == "withdrawn"

        detail = client.get(f"/api/v1/admin/classes/{group['id']}", headers=headers)
        assert detail.status_code == 200
        detail_body = detail.json()
        assert detail_body["program_class"]["active_enrolment_count"] == 1
        assert [e["status"] for e in detail_body["roster"]] == ["active", "withdrawn"]

        by_app = client.get(f"/api/v1/admin/enrolments?application_id={first_app}", headers=headers)
        assert [e["status"] for e in by_app.json()["items"]] == ["withdrawn"]

        # Class edits: stale version -> 409, illegal lifecycle jump -> 422, valid move -> 200.
        put_url = f"/api/v1/admin/classes/{group['id']}"
        current = detail_body["program_class"]
        edit = {
            "name": current["name"],
            "schedule_notes": current["schedule_notes"],
            "starts_on": current["starts_on"],
            "ends_on": current["ends_on"],
            "capacity": 2,
            "lead_teacher_account_id": current["lead_teacher_account_id"],
            "expected_updated_at": current["updated_at"],
        }
        jump = client.put(put_url, json={**edit, "status": "completed"}, headers=headers)
        assert jump.status_code == 422
        activate = client.put(put_url, json={**edit, "status": "active"}, headers=headers)
        assert activate.status_code == 200, activate.text
        assert activate.json()["status"] == "active"
        stale = client.put(put_url, json={**edit, "status": "active"}, headers=headers)
        assert stale.status_code == 409


def test_class_and_enrolment_access_is_admin_only(
    ledger: FixtureLedger,
    database_target: DatabaseTarget,
    api_factory: AsyncConnectionFactory,
    portal_factory: AsyncConnectionFactory,
) -> None:
    _ = database_target
    provider = FakeIdentityProvider()
    admin_email = register_admin(ledger, provider, "246802")
    prog_id = ledger.create_program("classes-sec", "open")

    with build_admin_app(api_factory, portal_factory, provider) as client:
        headers = sign_in_admin(client, admin_email, "246802")
        created = client.post(
            f"/api/v1/admin/programs/{prog_id}/classes",
            json={"name": "Security Group"},
            headers=headers,
        )
        assert created.status_code == 201
        class_id = uuid.UUID(created.json()["id"])

        # Writes need the CSRF token even for a signed-in administrator.
        no_csrf = client.post(
            f"/api/v1/admin/programs/{prog_id}/classes",
            json={"name": "No CSRF Group"},
            headers={"Origin": ORIGIN},
        )
        assert no_csrf.status_code == 403

    async def probe() -> None:
        # lms_portal without an administrator session: RLS hides rows, functions refuse.
        async with portal_factory() as conn:
            cur = await conn.execute(
                "SELECT count(*) FROM lms.program_classes WHERE id = %s", (class_id,)
            )
            row = await cur.fetchone()
            assert row is not None and row[0] == 0
            with pytest.raises(psycopg.errors.InsufficientPrivilege):
                await conn.execute(
                    "SELECT * FROM lms.create_program_class(%s, 'Sneaky', NULL, NULL, NULL, "
                    "NULL::smallint, NULL)",
                    (prog_id,),
                )
        # lms_api (public website) has no access to class or enrolment data at all.
        async with api_factory() as conn:
            with pytest.raises(psycopg.errors.InsufficientPrivilege):
                await conn.execute("SELECT count(*) FROM lms.enrolments")

    asyncio.run(probe())
    assert (
        ledger.scalar(
            "SELECT count(*) FROM lms.program_classes WHERE program_id = %s AND name = 'Sneaky'",
            (prog_id,),
        )
        == 0
    )
