"""Database tests for notifications (20261225000001_notifications).

Events write to the outbox in the same transaction (application received/offered, records open,
invitation, live class started); the dispatcher sends due emails and records the result; signed
provider webhooks mark delivery and suppress bounced addresses; the inbox shows each person only
their own messages; and email can be switched off per category.
"""

from __future__ import annotations

import asyncio
import json
import time
import uuid
from datetime import UTC, date, datetime, timedelta

from support.admin_portal import (
    ORIGIN,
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
from app.modules.identity.infrastructure.in_memory import (
    FakeIdentityProvider,
    ReversibleTestCipher,
)
from app.modules.notifications.application.ports import EmailSendError
from app.modules.notifications.application.use_cases import DispatchEmailsUseCase
from app.modules.notifications.domain.delivery import sign_webhook
from app.modules.notifications.infrastructure.email import RecordingEmailSender
from app.modules.notifications.infrastructure.postgres import PostgresNotificationRepository

SECRET = "whsec_" + "c2VjcmV0LWZvci1ub3RpZmljYXRpb24tdGVzdHM="
PARENT_PASSWORD = "our family learns together"


def _rows(ledger: FixtureLedger, sql: str, params: tuple[object, ...]) -> list[dict[str, object]]:
    with ledger.connect() as conn:
        return list(conn.execute(sql, params).fetchall())


def _dispatch(
    portal_factory: AsyncConnectionFactory, sender: RecordingEmailSender
) -> tuple[int, int, int]:
    use_case = DispatchEmailsUseCase(
        PostgresNotificationRepository(portal_factory), sender, ReversibleTestCipher(), ORIGIN
    )
    result = asyncio.run(use_case.execute(batch_size=100))
    return result.sent, result.retried, result.failed


def _webhook(client, kind: str, message_id: str, event_id: str | None = None):  # type: ignore[no-untyped-def]
    body = json.dumps(
        {"type": kind, "created_at": "2026-12-17T08:00:00Z", "data": {"email_id": message_id}}
    ).encode()
    msg_id = event_id or f"msg_{uuid.uuid4().hex}"
    ts = int(time.time())
    return client.post(
        "/api/v1/webhooks/email/resend",
        content=body,
        headers={
            "content-type": "application/json",
            "svix-id": msg_id,
            "svix-timestamp": str(ts),
            "svix-signature": sign_webhook(SECRET, msg_id, ts, body),
        },
    )


def test_outbox_dispatch_webhooks_inbox_and_preferences(
    ledger: FixtureLedger,
    database_target: DatabaseTarget,
    api_factory: AsyncConnectionFactory,
    portal_factory: AsyncConnectionFactory,
) -> None:
    _ = database_target
    provider = FakeIdentityProvider()
    admin_email = register_admin(ledger, provider, "135790")
    lead_id, lead_email = register_teacher(ledger, provider)
    prog_id = ledger.create_program("notify", "open")
    prog_slug = str(ledger.scalar("SELECT slug FROM lms.programs WHERE id = %s", (prog_id,)))
    first = f"Neema{uuid.uuid4().hex[:4]}"
    parent_email = f"{first.lower()}-parent@example.test"
    today = date.today()

    with build_admin_app(
        api_factory, portal_factory, provider, email_webhook_secret=SECRET
    ) as admin:
        h = sign_in_admin(admin, admin_email, "135790")
        klass = admin.post(
            f"/api/v1/admin/programs/{prog_id}/classes",
            json={"name": "Notify Group", "lead_teacher_account_id": str(lead_id)},
            headers=h,
        ).json()
        app_id = admitted_application(admin, ledger, h, prog_slug, first)
        guardian_id = ledger.scalar(
            "SELECT matched_guardian_profile_id FROM lms.enrolment_applications WHERE id = %s",
            (app_id,),
        )
        learner_id = ledger.scalar(
            "SELECT matched_learner_profile_id FROM lms.enrolment_applications WHERE id = %s",
            (app_id,),
        )

        events = [
            r["event_type"]
            for r in _rows(
                ledger,
                "SELECT event_type FROM lms.notifications WHERE dedupe_key LIKE %s "
                "ORDER BY created_at",
                (f"app:{app_id}:%",),
            )
        ]
        assert events[0] == "application_received"
        assert "application_offered" in events

        link_id = ledger.scalar(
            "SELECT id FROM lms.guardian_learner_links WHERE guardian_profile_id = %s",
            (guardian_id,),
        )
        verified = admin.post(
            f"/api/v1/admin/guardian-learner-links/{link_id}/decisions",
            json={
                "decision": "verified",
                "verification_method": "birth_cert",
                "evidence_summary": "Birth certificate seen at the office",
                "can_access_records": True,
                "can_pickup": True,
                "can_authorize_medical": False,
            },
            headers=h,
        )
        assert verified.status_code == 200, verified.text
        opened = _rows(
            ledger,
            "SELECT params FROM lms.notifications WHERE event_type = 'records_open' "
            "AND recipient_email = %s",
            (parent_email,),
        )
        assert len(opened) == 1 and opened[0]["params"]["has_account"] is False  # type: ignore[index]

        invite = admin.post(
            f"/api/v1/admin/guardians/{guardian_id}/invitation",
            json={"identity_note": "National ID seen at office"},
            headers=h,
        )
        assert invite.status_code == 201, invite.text
        assert invite.json()["email_queued"] is True
        token = invite.json()["invite_path"].split("#", 1)[1]
        stored = _rows(
            ledger,
            "SELECT secret_params, params::text AS p FROM lms.notifications "
            "WHERE event_type = 'guardian_invitation' AND recipient_email = %s",
            (parent_email,),
        )
        assert len(stored) == 1
        assert token not in stored[0]["p"]  # type: ignore[operator]
        assert token.encode() not in bytes(stored[0]["secret_params"])  # type: ignore[arg-type]

        # A replaced invitation's email is cancelled and its link wiped.
        replaced = admin.post(
            f"/api/v1/admin/guardians/{guardian_id}/invitation", json={}, headers=h
        )
        assert replaced.status_code == 201
        new_token = replaced.json()["invite_path"].split("#", 1)[1]
        states = {
            (r["email_status"], r["secret_params"] is None)
            for r in _rows(
                ledger,
                "SELECT email_status, secret_params FROM lms.notifications "
                "WHERE event_type = 'guardian_invitation' AND recipient_email = %s",
                (parent_email,),
            )
        }
        assert ("cancelled", True) in states and ("pending", False) in states

        enrolment = admin.post(
            f"/api/v1/admin/applications/{app_id}/enrolment",
            json={"class_id": klass["id"]},
            headers=h,
        ).json()
        sessions = admin.post(
            f"/api/v1/admin/classes/{klass['id']}/sessions",
            json={"first_date": today.isoformat(), "starts_at": "09:00", "ends_at": "11:00"},
            headers=h,
        ).json()["items"]
        assert enrolment["id"]

    # Dispatch: everything for this parent is sent; the invitation email carries the new link.
    sender = RecordingEmailSender()
    sent, retried, failed = _dispatch(portal_factory, sender)
    mine = [e for e in sender.sent if e.to == parent_email]
    subjects = [e.subject for e in mine]
    assert any("received your application" in s for s in subjects)
    assert any("offered" in s or "A place for" in s for s in subjects)
    invitation = next(e for e in mine if "invitation" in e.subject)
    assert f"{ORIGIN}/invite#{new_token}" in invitation.text
    assert token not in invitation.text
    assert sent >= 4 and failed == 0 and retried == 0
    wiped = ledger.scalar(
        "SELECT bool_and(secret_params IS NULL) FROM lms.notifications WHERE recipient_email = %s",
        (parent_email,),
    )
    assert wiped is True
    message_id = str(
        ledger.scalar(
            "SELECT provider_message_id FROM lms.notifications "
            "WHERE recipient_email = %s AND event_type = 'application_received'",
            (parent_email,),
        )
    )
    assert _dispatch(portal_factory, RecordingEmailSender()) == (0, 0, 0)  # nothing twice

    with build_admin_app(
        api_factory, portal_factory, provider, email_webhook_secret=SECRET
    ) as public:
        # Webhooks: bad signature refused; delivered recorded once; bounce suppresses.
        bad = public.post(
            "/api/v1/webhooks/email/resend",
            content=b"{}",
            headers={
                "svix-id": "x",
                "svix-timestamp": str(int(time.time())),
                "svix-signature": "v1,AAAA",
            },
        )
        assert bad.status_code == 401
        event_id = f"msg_{uuid.uuid4().hex}"
        first_hit = _webhook(public, "email.delivered", message_id, event_id)
        assert first_hit.status_code == 200 and first_hit.json()["duplicate"] is False
        assert _webhook(public, "email.delivered", message_id, event_id).json()["duplicate"] is True
        assert (
            ledger.scalar(
                "SELECT email_status FROM lms.notifications WHERE provider_message_id = %s",
                (message_id,),
            )
            == "delivered"
        )

        accept = public.post(
            "/api/v1/invitations/accept",
            json={
                "token": new_token,
                "email": parent_email,
                "display_name": "Mama Neema",
                "password": PARENT_PASSWORD,
            },
            headers={
                "Origin": ORIGIN,
                "X-CSRF-Token": public.get("/api/v1/auth/csrf").json()["csrf_token"],
            },
        )
        assert accept.status_code == 201, accept.text
        assert (
            ledger.scalar(
                "SELECT count(*) FROM lms.notifications WHERE event_type = 'guardian_invitation' "
                "AND recipient_email = %s AND secret_params IS NOT NULL",
                (parent_email,),
            )
            == 0
        )
        ledger.register_supabase_user(provider.users_by_email[parent_email].supabase_user_id)

    # Teacher opens a live room today → the parent (now with an account) is notified.
    with build_admin_app(api_factory, portal_factory, provider) as teacher:
        th = sign_in_password_only(teacher, lead_email)
        session_id = sessions[0]["id"]
        set_room = teacher.put(
            f"/api/v1/teacher/live-classes/{session_id}/room",
            json={"join_url": "https://meet.example.test/notify-group"},
            headers=th,
        )
        assert set_room.status_code == 200, set_room.text
        open_room = teacher.post(f"/api/v1/teacher/live-classes/{session_id}/open", headers=th)
        assert open_room.status_code == 200, open_room.text

    with build_admin_app(api_factory, portal_factory, provider) as parent:
        csrf = parent.get("/api/v1/auth/csrf").json()["csrf_token"]
        signed = parent.post(
            "/api/v1/auth/sign-in",
            json={"email": parent_email, "password": PARENT_PASSWORD},
            headers={"Origin": ORIGIN, "X-CSRF-Token": csrf},
        )
        assert signed.status_code == 200, signed.text
        ph = {"Origin": ORIGIN, "X-CSRF-Token": signed.json()["csrf_token"]}

        inbox = parent.get("/api/v1/me/notifications", headers=ph)
        assert inbox.status_code == 200, inbox.text
        body = inbox.json()
        live = next(i for i in body["items"] if i["event_type"] == "live_class_started")
        assert live["link_url"] == "https://meet.example.test/notify-group"
        assert live["link_is_external"] is True
        assert body["unread"] >= 1
        # The invitation never appears in the inbox (no account at the time; no link either).
        assert all(i["event_type"] != "guardian_invitation" for i in body["items"])
        # Earlier email-only messages joined the inbox (already read) when the account appeared.
        history = {i["event_type"] for i in body["items"]}
        assert {"application_received", "application_offered", "records_open"} <= history

        marked = parent.post("/api/v1/me/notifications/read", json={}, headers=ph)
        assert marked.status_code == 200 and marked.json()["marked"] >= 1
        assert parent.get("/api/v1/me/notifications", headers=ph).json()["unread"] == 0

        prefs = parent.get("/api/v1/me/notification-preferences", headers=ph).json()["items"]
        assert {p["category"]: p["email_enabled"] for p in prefs} == {
            "applications": True,
            "live_classes": True,
        }
        off = parent.put(
            "/api/v1/me/notification-preferences/live_classes",
            json={"email_enabled": False},
            headers=ph,
        )
        assert off.status_code == 200
        assert {p["category"]: p["email_enabled"] for p in off.json()["items"]}[
            "live_classes"
        ] is False

        # The teacher sees only their own (empty) inbox.
    with build_admin_app(api_factory, portal_factory, provider) as teacher:
        th = sign_in_password_only(teacher, lead_email)
        assert teacher.get("/api/v1/me/notifications", headers=th).json()["items"] == []

    # The live-class email is skipped (switched off); a bounce suppresses the next email.
    quiet = RecordingEmailSender()
    _dispatch(portal_factory, quiet)
    assert all("live class" not in e.subject for e in quiet.sent if e.to == parent_email)
    assert (
        ledger.scalar(
            "SELECT email_status FROM lms.notifications "
            "WHERE recipient_email = %s AND event_type = 'live_class_started'",
            (parent_email,),
        )
        == "skipped"
    )
    with build_admin_app(
        api_factory, portal_factory, provider, email_webhook_secret=SECRET
    ) as public:
        assert _webhook(public, "email.bounced", message_id).status_code == 200
    assert (
        ledger.scalar("SELECT reason FROM lms.email_suppressions WHERE email = %s", (parent_email,))
        == "bounced"
    )
    with ledger.connect() as conn:
        conn.execute(
            "SELECT lms.enqueue_notification('application_received', 'applications', %s, "
            "NULL, %s, 'x', '{}'::jsonb)",
            (f"test:{uuid.uuid4()}", parent_email),
        )
    blocked = RecordingEmailSender()
    _dispatch(portal_factory, blocked)
    assert all(e.to != parent_email for e in blocked.sent)

    # Transient failure retries later; the admin log shows it; permanent failure can be retried.
    with ledger.connect() as conn:
        conn.execute("DELETE FROM lms.email_suppressions WHERE email = %s", (parent_email,))
        conn.execute(
            "SELECT lms.enqueue_notification('application_received', 'applications', %s, "
            "NULL, %s, 'x', %s::jsonb)",
            (f"test:{uuid.uuid4()}", parent_email, json.dumps({"learner_first_name": "Neema"})),
        )
    flaky = RecordingEmailSender(fail_with=EmailSendError("timeout", permanent=False))
    s2, r2, f2 = _dispatch(portal_factory, flaky)
    assert r2 >= 1
    retry_at = ledger.scalar(
        "SELECT min(next_attempt_at) FROM lms.notifications "
        "WHERE recipient_email = %s AND email_status = 'pending'",
        (parent_email,),
    )
    assert retry_at is not None and retry_at > datetime.now(tz=UTC) + timedelta(seconds=30)

    with ledger.connect() as conn:
        conn.execute(
            "UPDATE lms.notifications SET next_attempt_at = now() "
            "WHERE recipient_email = %s AND email_status = 'pending'",
            (parent_email,),
        )
    hard = RecordingEmailSender(fail_with=EmailSendError("bad address", permanent=True))
    _, _, f3 = _dispatch(portal_factory, hard)
    assert f3 >= 1
    failed_id = ledger.scalar(
        "SELECT id FROM lms.notifications WHERE recipient_email = %s AND email_status = 'failed' "
        "LIMIT 1",
        (parent_email,),
    )
    with build_admin_app(api_factory, portal_factory, provider) as admin:
        h = sign_in_admin(admin, admin_email, "135790")
        log = admin.get("/api/v1/admin/email-deliveries?status=failed", headers=h)
        assert log.status_code == 200, log.text
        assert any(i["id"] == str(failed_id) for i in log.json()["items"])
        again = admin.post(f"/api/v1/admin/email-deliveries/{failed_id}/retry", headers=h)
        assert again.status_code == 204, again.text
        twice = admin.post(f"/api/v1/admin/email-deliveries/{failed_id}/retry", headers=h)
        assert twice.status_code == 409
    assert learner_id
