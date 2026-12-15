"""Database tests for live class rooms (20261223000001_live_classes)."""

from __future__ import annotations

from datetime import date, timedelta

from support.admin_portal import (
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


def test_teacher_runs_a_live_class(
    ledger: FixtureLedger,
    database_target: DatabaseTarget,
    api_factory: AsyncConnectionFactory,
    portal_factory: AsyncConnectionFactory,
) -> None:
    _ = database_target
    provider = FakeIdentityProvider()
    admin_email = register_admin(ledger, provider, "173205")
    lead_id, lead_email = register_teacher(ledger, provider)
    _, other_email = register_teacher(ledger, provider)
    prog_id = ledger.create_program("live-classes", "open")
    today = date.today()

    with build_admin_app(api_factory, portal_factory, provider) as admin:
        h = sign_in_admin(admin, admin_email, "173205")
        klass = admin.post(
            f"/api/v1/admin/programs/{prog_id}/classes",
            json={"name": "Online Group", "lead_teacher_account_id": str(lead_id)},
            headers=h,
        ).json()
        sessions = admin.post(
            f"/api/v1/admin/classes/{klass['id']}/sessions",
            json={
                "first_date": today.isoformat(),
                "repeat_weekly_until": (today + timedelta(days=7)).isoformat(),
                "starts_at": "16:00",
                "ends_at": "17:00",
            },
            headers=h,
        ).json()["items"]
    today_id, next_id = sessions[0]["id"], sessions[1]["id"]

    with build_admin_app(api_factory, portal_factory, provider) as teacher:
        th = sign_in_password_only(teacher, lead_email)
        listing = teacher.get("/api/v1/teacher/live-classes", headers=th).json()
        assert listing["bigbluebutton_configured"] is False
        assert [s["session_id"] for s in listing["items"]] == [today_id, next_id]
        assert listing["items"][0]["room"] is None

        no_link = teacher.post(f"/api/v1/teacher/live-classes/{today_id}/open", headers=th)
        assert no_link.status_code == 422
        insecure = teacher.put(
            f"/api/v1/teacher/live-classes/{today_id}/room",
            json={"join_url": "http://meet.example/abc"},
            headers=th,
        )
        assert insecure.status_code == 422
        bbb = teacher.put(
            f"/api/v1/teacher/live-classes/{today_id}/room",
            json={"provider": "bigbluebutton", "join_url": "https://bbb.example/r"},
            headers=th,
        )
        assert bbb.status_code == 422
        room = teacher.put(
            f"/api/v1/teacher/live-classes/{today_id}/room",
            json={"join_url": "https://meet.example/abc-defg-hij", "notes": "Cameras optional"},
            headers=th,
        )
        assert room.status_code == 200, room.text
        assert room.json()["room"]["status"] == "ready"

        teacher.put(
            f"/api/v1/teacher/live-classes/{next_id}/room",
            json={"join_url": "https://meet.example/next"},
            headers=th,
        )
        too_early = teacher.post(f"/api/v1/teacher/live-classes/{next_id}/open", headers=th)
        assert too_early.status_code == 422

        opened = teacher.post(f"/api/v1/teacher/live-classes/{today_id}/open", headers=th)
        assert opened.status_code == 200
        assert opened.json()["room"]["status"] == "open"
        assert (
            teacher.post(f"/api/v1/teacher/live-classes/{today_id}/open", headers=th).status_code
            == 200
        )

        ended = teacher.post(
            f"/api/v1/teacher/live-classes/{today_id}/end",
            json={"recording_url": "https://video.example/rec1"},
            headers=th,
        )
        assert ended.status_code == 200
        assert ended.json()["room"]["status"] == "ended"
        assert ended.json()["room"]["recording_url"] == "https://video.example/rec1"
        relink = teacher.put(
            f"/api/v1/teacher/live-classes/{today_id}/room",
            json={"join_url": "https://meet.example/again"},
            headers=th,
        )
        assert relink.status_code == 409

    with build_admin_app(api_factory, portal_factory, provider) as other:
        oh = sign_in_password_only(other, other_email)
        assert other.get("/api/v1/teacher/live-classes", headers=oh).json()["items"] == []
        assert (
            other.put(
                f"/api/v1/teacher/live-classes/{next_id}/room",
                json={"join_url": "https://evil.example/x"},
                headers=oh,
            ).status_code
            == 404
        )
