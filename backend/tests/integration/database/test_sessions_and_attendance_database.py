"""Database-backed tests for sessions and attendance.

Migration under test: 20261216000001_class_sessions_and_attendance.sql.

Covers weekly scheduling with safe retries, the register (with "not recorded" kept distinct from
"absent"), unchanged saves writing no audit events, the recap hint, cancellation rules, and the
lead-teacher write path that the teacher portal will use.
"""

from __future__ import annotations

import asyncio
import uuid
from datetime import date, timedelta
from typing import Any

import psycopg
import pytest
from fastapi.testclient import TestClient
from psycopg.types.json import Jsonb
from support.admin_portal import (
    admitted_application,
    build_admin_app,
    register_admin,
    sign_in_admin,
)
from support.database_target import DatabaseTarget
from support.fixture_ledger import FixtureLedger

from app.infrastructure.database.connection import AsyncConnectionFactory
from app.modules.identity.infrastructure.in_memory import FakeIdentityProvider


def _enrol(client: TestClient, headers: dict[str, str], app_id: uuid.UUID, class_id: str) -> str:
    res = client.post(
        f"/api/v1/admin/applications/{app_id}/enrolment",
        json={"class_id": class_id},
        headers=headers,
    )
    assert res.status_code == 200, res.text
    return str(res.json()["id"])


def _register(client: TestClient, headers: dict[str, str], session_id: str) -> dict[str, Any]:
    res = client.get(f"/api/v1/admin/sessions/{session_id}/attendance", headers=headers)
    assert res.status_code == 200, res.text
    body: dict[str, Any] = res.json()
    return body


def test_weekly_sessions_register_and_recap_hint(
    ledger: FixtureLedger,
    database_target: DatabaseTarget,
    api_factory: AsyncConnectionFactory,
    portal_factory: AsyncConnectionFactory,
) -> None:
    _ = database_target
    provider = FakeIdentityProvider()
    admin_email = register_admin(ledger, provider, "314159")
    prog_id = ledger.create_program("attendance", "open")
    prog_slug = str(ledger.scalar("SELECT slug FROM lms.programs WHERE id = %s", (prog_id,)))
    today = date.today()

    with build_admin_app(api_factory, portal_factory, provider) as client:
        headers = sign_in_admin(client, admin_email, "314159")
        group = client.post(
            f"/api/v1/admin/programs/{prog_id}/classes",
            json={"name": "Register Group"},
            headers=headers,
        ).json()
        amani = _enrol(
            client,
            headers,
            admitted_application(client, ledger, headers, prog_slug, "Amani"),
            group["id"],
        )
        baraka = _enrol(
            client,
            headers,
            admitted_application(client, ledger, headers, prog_slug, "Baraka"),
            group["id"],
        )

        sessions_url = f"/api/v1/admin/classes/{group['id']}/sessions"
        weekly = {
            "first_date": (today - timedelta(days=14)).isoformat(),
            "repeat_weekly_until": today.isoformat(),
            "starts_at": "09:00",
            "ends_at": "12:00",
            "topic": "Loops with robots",
        }
        first = client.post(sessions_url, json=weekly, headers=headers)
        assert first.status_code == 201, first.text
        assert first.json()["created"] == 3
        retry = client.post(sessions_url, json=weekly, headers=headers).json()
        assert (retry["created"], retry["skipped"]) == (0, 3)

        future = client.post(
            sessions_url,
            json={"first_date": (today + timedelta(days=7)).isoformat()},
            headers=headers,
        ).json()["items"][0]

        listing = client.get(sessions_url, headers=headers).json()
        dates = [s["scheduled_on"] for s in listing["items"]]
        assert dates == sorted(dates) and len(dates) == 4
        s1, s2 = listing["items"][0], listing["items"][1]
        assert s1["counts"]["not_recorded"] == 2 and s1["counts"]["recorded"] == 0

        # Before anything is saved, everyone is "not recorded", never "absent".
        register = _register(client, headers, s1["id"])
        assert {e["status"] for e in register["entries"]} == {None}

        save_url = f"/api/v1/admin/sessions/{s1['id']}/attendance"
        saved = client.put(
            save_url,
            json={
                "entries": [
                    {"enrolment_id": amani, "status": "present"},
                    {"enrolment_id": baraka, "status": "absent", "note": "Unwell"},
                ]
            },
            headers=headers,
        )
        assert saved.status_code == 200, saved.text
        assert saved.json()["changed"] == 2
        assert saved.json()["session"]["status"] == "held"
        assert saved.json()["session"]["counts"]["absent"] == 1

        # Saving the same register again changes nothing and writes no audit events.
        again = client.put(
            save_url,
            json={
                "entries": [
                    {"enrolment_id": amani, "status": "present"},
                    {"enrolment_id": baraka, "status": "absent", "note": "Unwell"},
                ]
            },
            headers=headers,
        )
        assert again.json()["changed"] == 0
        with ledger.connect() as conn:
            row = conn.execute(
                "SELECT count(*) AS n FROM lms.attendance_events ev "
                "JOIN lms.attendance_records ar ON ar.id = ev.record_id "
                "WHERE ar.session_id = %s",
                (uuid.UUID(s1["id"]),),
            ).fetchone()
        assert row is not None and row["n"] == 2

        # Next session: Baraka missed the previous held session, so a recap is suggested.
        next_register = _register(client, headers, s2["id"])
        hints = {e["learner_name"]: e["recap_suggested"] for e in next_register["entries"]}
        assert hints == {"Amani Wanjiru": False, "Baraka Wanjiru": True}

        # Correcting a record is audited with from/to.
        client.put(
            save_url,
            json={
                "entries": [{"enrolment_id": baraka, "status": "excused", "note": "Doctor's note"}]
            },
            headers=headers,
        )
        with ledger.connect() as conn:
            last = conn.execute(
                "SELECT ev.from_status::text AS f, ev.to_status::text AS t "
                "FROM lms.attendance_events ev "
                "JOIN lms.attendance_records ar ON ar.id = ev.record_id "
                "WHERE ar.enrolment_id = %s ORDER BY ev.occurred_at DESC LIMIT 1",
                (uuid.UUID(baraka),),
            ).fetchone()
        assert last is not None and (last["f"], last["t"]) == ("absent", "excused")

        # Rules: no attendance before the session date, cancellation only without records,
        # and only active enrolments of this class.
        early = client.put(
            f"/api/v1/admin/sessions/{future['id']}/attendance",
            json={"entries": [{"enrolment_id": amani, "status": "present"}]},
            headers=headers,
        )
        assert early.status_code == 422
        held_cancel = client.post(
            f"/api/v1/admin/sessions/{s1['id']}/cancel",
            json={"reason": "Venue unavailable"},
            headers=headers,
        )
        assert held_cancel.status_code == 422
        cancelled = client.post(
            f"/api/v1/admin/sessions/{future['id']}/cancel",
            json={"reason": "Public holiday"},
            headers=headers,
        )
        assert cancelled.status_code == 200 and cancelled.json()["status"] == "cancelled"
        stranger = client.put(
            f"/api/v1/admin/sessions/{s2['id']}/attendance",
            json={"entries": [{"enrolment_id": str(uuid.uuid4()), "status": "present"}]},
            headers=headers,
        )
        assert stranger.status_code == 422

        # A withdrawn learner leaves the register of later sessions but keeps their history.
        client.post(
            f"/api/v1/admin/enrolments/{amani}/withdraw",
            json={"reason": "Moved to another program"},
            headers=headers,
        )
        later = _register(client, headers, s2["id"])
        assert [e["learner_name"] for e in later["entries"]] == ["Baraka Wanjiru"]
        earlier = _register(client, headers, s1["id"])
        assert len(earlier["entries"]) == 2


def test_lead_teacher_can_record_only_their_own_class(
    ledger: FixtureLedger,
    database_target: DatabaseTarget,
    api_factory: AsyncConnectionFactory,
    portal_factory: AsyncConnectionFactory,
) -> None:
    _ = database_target
    provider = FakeIdentityProvider()
    admin_email = register_admin(ledger, provider, "271828")
    lead_id, lead_supa = ledger.create_account(status="active", roles=("teacher",))
    other_id, other_supa = ledger.create_account(status="active", roles=("teacher",))
    prog_id = ledger.create_program("attendance-teacher", "open")
    prog_slug = str(ledger.scalar("SELECT slug FROM lms.programs WHERE id = %s", (prog_id,)))

    with build_admin_app(api_factory, portal_factory, provider) as client:
        headers = sign_in_admin(client, admin_email, "271828")
        group = client.post(
            f"/api/v1/admin/programs/{prog_id}/classes",
            json={"name": "Teacher Group", "lead_teacher_account_id": str(lead_id)},
            headers=headers,
        ).json()
        enrolment = _enrol(
            client,
            headers,
            admitted_application(client, ledger, headers, prog_slug, "Chebet"),
            group["id"],
        )
        session = client.post(
            f"/api/v1/admin/classes/{group['id']}/sessions",
            json={"first_date": date.today().isoformat()},
            headers=headers,
        ).json()["items"][0]

    lead_token = ledger.create_session(account_id=lead_id, supabase_user_id=lead_supa, aal="aal1")
    other_token = ledger.create_session(
        account_id=other_id, supabase_user_id=other_supa, aal="aal1"
    )
    entries = Jsonb([{"enrolment_id": enrolment, "status": "late", "note": "Traffic"}])

    async def as_teacher(account_id: uuid.UUID, supa_id: uuid.UUID, token: str) -> int:
        async with portal_factory() as conn, conn.transaction():
            await conn.execute(
                "SELECT set_config('lms.account_id', %s, true), "
                "set_config('lms.supabase_user_id', %s, true), "
                "set_config('lms.session_token_hash', %s, true)",
                (str(account_id), str(supa_id), token),
            )
            visible = await (
                await conn.execute(
                    "SELECT count(*) FROM lms.class_sessions WHERE id = %s",
                    (uuid.UUID(session["id"]),),
                )
            ).fetchone()
            changed = await (
                await conn.execute(
                    "SELECT lms.record_session_attendance(%s, %s)",
                    (uuid.UUID(session["id"]), entries),
                )
            ).fetchone()
            assert visible is not None and visible[0] == 1
            return int(changed[0]) if changed else 0

    async def visible_to(account_id: uuid.UUID, supa_id: uuid.UUID, token: str) -> int:
        async with portal_factory() as conn, conn.transaction():
            await conn.execute(
                "SELECT set_config('lms.account_id', %s, true), "
                "set_config('lms.supabase_user_id', %s, true), "
                "set_config('lms.session_token_hash', %s, true)",
                (str(account_id), str(supa_id), token),
            )
            row = await (
                await conn.execute(
                    "SELECT count(*) FROM lms.class_sessions WHERE id = %s",
                    (uuid.UUID(session["id"]),),
                )
            ).fetchone()
            return int(row[0]) if row else 0

    async def scenario() -> None:
        assert await as_teacher(lead_id, lead_supa, lead_token) == 1
        # Another teacher can neither see the class's sessions nor record attendance.
        assert await visible_to(other_id, other_supa, other_token) == 0
        with pytest.raises(psycopg.errors.InsufficientPrivilege):
            await as_teacher(other_id, other_supa, other_token)

    asyncio.run(scenario())
    assert (
        ledger.scalar(
            "SELECT status::text FROM lms.attendance_records WHERE enrolment_id = %s",
            (uuid.UUID(enrolment),),
        )
        == "late"
    )
