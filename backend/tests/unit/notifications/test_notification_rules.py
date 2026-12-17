"""Unit tests for notification wording, retries, webhook verification and dispatch."""

from __future__ import annotations

import asyncio
import json
import uuid
from datetime import UTC, datetime, timedelta
from typing import Any

import pytest

from app.modules.identity.infrastructure.in_memory import ReversibleTestCipher
from app.modules.notifications.application.ports import ClaimedEmail, EmailSendError
from app.modules.notifications.application.use_cases import DispatchEmailsUseCase
from app.modules.notifications.domain.delivery import (
    WebhookVerificationError,
    next_attempt,
    parse_resend_event,
    sign_webhook,
    verify_webhook,
)
from app.modules.notifications.domain.messages import MessageRenderError, render
from app.modules.notifications.infrastructure.email import RecordingEmailSender

APP = "https://lms.jjengacode.test"
NOW = datetime(2026, 12, 17, 8, 0, tzinfo=UTC)
SECRET = "whsec_" + "c2VjcmV0LWZvci1ub3RpZmljYXRpb24tdGVzdHM="


# ─── wording ────────────────────────────────────────────────────────────────


def test_invitation_needs_our_link_and_keeps_it_out_of_the_inbox() -> None:
    params = {
        "guardian_first_name": "Amina",
        "children": ["Amani", "Imani"],
        "expires_at": "2026-12-24T08:00:00+00:00",
    }
    with pytest.raises(MessageRenderError):
        render("guardian_invitation", params, app_url=APP)
    with pytest.raises(MessageRenderError):
        render("guardian_invitation", params, app_url=APP, secret_link="https://evil.test/invite#x")
    r = render("guardian_invitation", params, app_url=APP, secret_link=f"{APP}/invite#tok")
    assert "Amani and Imani" in r.text and f"{APP}/invite#tok" in r.html
    assert "24 December 2026" in r.text
    assert r.link_url is None and r.link_label is None


def test_html_is_escaped() -> None:
    r = render(
        "application_received",
        {
            "guardian_first_name": "<b>A</b>",
            "learner_first_name": "Amani",
            "program_title": "Club & Co",
        },
        app_url=APP,
    )
    assert "<b>A</b>" not in r.html and "&lt;b&gt;" in r.html
    assert "Club &amp; Co" in r.html
    assert r.link_url == f"{APP}/parent"


def test_records_open_links_to_the_child_only_with_an_account() -> None:
    lid = str(uuid.uuid4())
    with_account = render(
        "records_open",
        {"learner_first_name": "Amani", "learner_id": lid, "has_account": True},
        app_url=APP,
    )
    assert with_account.link_url == f"{APP}/parent/children/{lid}"
    without = render(
        "records_open", {"learner_first_name": "Amani", "has_account": False}, app_url=APP
    )
    assert without.link_url is None and "invitation" in without.text


def test_live_class_requires_https_and_speaks_to_learner_or_parent() -> None:
    base: dict[str, Any] = {
        "class_name": "Group A",
        "learner_first_name": "Amani",
        "topic": "Loops",
    }
    with pytest.raises(MessageRenderError):
        render("live_class_started", {**base, "join_url": "http://meet.test/x"}, app_url=APP)
    parent = render("live_class_started", {**base, "join_url": "https://meet.test/x"}, app_url=APP)
    assert parent.title == "Amani's live class has started" and parent.link_is_external
    learner = render(
        "live_class_started",
        {**base, "join_url": "https://meet.test/x", "for_learner": True},
        app_url=APP,
    )
    assert learner.title == "Your live class has started"


def test_not_offered_is_kind_and_unknown_events_refused() -> None:
    r = render("application_not_offered", {"learner_first_name": "Amani"}, app_url=APP)
    assert "apply again" in r.text and r.link_url is None
    with pytest.raises(MessageRenderError):
        render("something_else", {}, app_url=APP)


# ─── retries and webhooks ───────────────────────────────────────────────────


def test_backoff_then_give_up() -> None:
    assert next_attempt(1, NOW, permanent=False) == NOW + timedelta(minutes=1)
    assert next_attempt(5, NOW, permanent=False) == NOW + timedelta(hours=4)
    assert next_attempt(6, NOW, permanent=False) is None
    assert next_attempt(1, NOW, permanent=True) is None


def _headers(body: bytes, ts: int, msg: str = "msg_1") -> dict[str, str]:
    return {
        "svix-id": msg,
        "svix-timestamp": str(ts),
        "svix-signature": sign_webhook(SECRET, msg, ts, body),
    }


def test_webhook_signature_and_replay_window() -> None:
    body = b'{"type":"email.delivered","data":{"email_id":"abc"}}'
    ts = int(NOW.timestamp())
    verify_webhook(SECRET, _headers(body, ts), body, NOW)
    # rotated secrets: any listed v1 signature may match
    h = _headers(body, ts)
    h["svix-signature"] = "v1,bm9wZQ== " + h["svix-signature"]
    verify_webhook(SECRET, h, body, NOW)
    with pytest.raises(WebhookVerificationError):
        verify_webhook(SECRET, _headers(body, ts), body + b" ", NOW)
    with pytest.raises(WebhookVerificationError):
        verify_webhook(SECRET, _headers(body, ts), body, NOW + timedelta(minutes=6))
    with pytest.raises(WebhookVerificationError):
        verify_webhook(SECRET, {"svix-id": "m"}, body, NOW)


def test_parse_resend_event() -> None:
    body = json.dumps(
        {"type": "email.bounced", "created_at": "2026-12-17T08:00:00Z", "data": {"email_id": "e1"}}
    ).encode()
    ev = parse_resend_event("msg_9", body)
    assert (ev.kind, ev.provider_message_id, ev.provider_event_id) == ("bounced", "e1", "msg_9")
    assert parse_resend_event("m", b'{"type":"email.opened","data":{}}').kind == "other"


# ─── dispatch ───────────────────────────────────────────────────────────────


class _Repo:
    def __init__(self, items: list[ClaimedEmail]) -> None:
        self.items = items
        self.sent: dict[uuid.UUID, str] = {}
        self.failed: dict[uuid.UUID, tuple[str, datetime | None]] = {}

    async def claim_emails(self, limit: int, lease_seconds: int) -> list[ClaimedEmail]:
        out, self.items = self.items, []
        return out

    async def mark_sent(self, notification_id: uuid.UUID, provider_message_id: str) -> None:
        self.sent[notification_id] = provider_message_id

    async def mark_failed(
        self, notification_id: uuid.UUID, error: str, retry_at: datetime | None
    ) -> None:
        self.failed[notification_id] = (error, retry_at)


def _claimed(
    event: str, params: dict[str, Any], secret: bytes | None = None, attempts: int = 1
) -> ClaimedEmail:
    return ClaimedEmail(uuid.uuid4(), event, "p@example.test", "P", params, secret, attempts)


def test_dispatch_sends_decrypts_retries_and_fails() -> None:
    cipher = ReversibleTestCipher()
    invite = _claimed(
        "guardian_invitation", {"children": ["Amani"]}, cipher.encrypt(f"{APP}/invite#tok")
    )
    broken = _claimed("live_class_started", {"join_url": "ftp://x"})
    repo = _Repo([invite, broken])
    sender = RecordingEmailSender()
    result = asyncio.run(DispatchEmailsUseCase(repo, sender, cipher, APP).execute(now=NOW))  # type: ignore[arg-type]
    assert (result.sent, result.failed) == (1, 1)
    assert sender.sent[0].idempotency_key == f"notification-{invite.id}"
    assert f"{APP}/invite#tok" in sender.sent[0].text
    assert repo.failed[broken.id][1] is None

    flaky = _claimed("application_received", {"learner_first_name": "A"}, attempts=2)
    repo = _Repo([flaky])
    failing = RecordingEmailSender(fail_with=EmailSendError("timeout", permanent=False))
    result = asyncio.run(DispatchEmailsUseCase(repo, failing, None, APP).execute(now=NOW))  # type: ignore[arg-type]
    assert result.retried == 1 and repo.failed[flaky.id][1] == NOW + timedelta(minutes=5)


def test_invitation_without_a_key_fails_instead_of_sending_nothing_useful() -> None:
    invite = _claimed("guardian_invitation", {}, b"enc:whatever")
    repo = _Repo([invite])
    result = asyncio.run(
        DispatchEmailsUseCase(repo, RecordingEmailSender(), None, APP).execute(now=NOW)
    )  # type: ignore[arg-type]
    assert result.failed == 1 and "key" in repo.failed[invite.id][0]


def test_worker_drains_then_stops_cleanly() -> None:
    from app.modules.notifications.infrastructure.worker import EmailDispatchWorker

    cipher = ReversibleTestCipher()
    repo = _Repo([_claimed("application_received", {"learner_first_name": "A"})])
    sender = RecordingEmailSender()
    use_case = DispatchEmailsUseCase(repo, sender, cipher, APP)  # type: ignore[arg-type]

    async def run() -> None:
        worker = EmailDispatchWorker(use_case, interval_seconds=1.0)
        worker.start()
        for _ in range(50):
            if sender.sent:
                break
            await asyncio.sleep(0.01)
        await worker.stop()

    asyncio.run(run())
    assert len(sender.sent) == 1
