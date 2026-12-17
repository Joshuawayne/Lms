"""Notification use cases: dispatching the email outbox, the inbox, and provider webhooks."""

from __future__ import annotations

import logging
import uuid
from dataclasses import dataclass
from datetime import UTC, datetime

from app.modules.notifications.application.ports import (
    ClaimedEmail,
    EmailSenderPort,
    EmailSendError,
    Inbox,
    NotificationRepositoryPort,
    OutgoingEmail,
    PortalScope,
    SecretCipherPort,
)
from app.modules.notifications.domain.delivery import (
    DeliveryEvent,
    next_attempt,
    parse_resend_event,
    verify_webhook,
)
from app.modules.notifications.domain.messages import MessageRenderError, Rendered, render

logger = logging.getLogger("app.notifications")


class NotificationError(Exception):
    def __init__(self, message: str = "The request could not be completed.") -> None:
        super().__init__(message)
        self.message = message


class NotificationNotFoundError(NotificationError):
    pass


class NotificationForbiddenError(NotificationError):
    pass


class NotificationConflictError(NotificationError):
    pass


class NotificationValidationError(NotificationError):
    pass


class NotificationUnavailableError(NotificationError):
    def __init__(self, message: str = "The service is temporarily unavailable.") -> None:
        super().__init__(message)


@dataclass(frozen=True, slots=True)
class DispatchResult:
    sent: int
    retried: int
    failed: int


class DispatchEmailsUseCase:
    """Claim due emails, render, send and record each outcome."""

    def __init__(
        self,
        repository: NotificationRepositoryPort,
        sender: EmailSenderPort,
        cipher: SecretCipherPort | None,
        app_url: str,
    ) -> None:
        self._repo = repository
        self._sender = sender
        self._cipher = cipher
        self._app_url = app_url

    def _render(self, item: ClaimedEmail) -> Rendered:
        secret: str | None = None
        if item.secret_params is not None:
            if self._cipher is None:
                raise MessageRenderError("No key is configured to read the invitation link.")
            try:
                secret = self._cipher.decrypt(item.secret_params)
            except Exception as err:  # noqa: BLE001 - any decrypt failure is permanent
                raise MessageRenderError("The invitation link could not be decrypted.") from err
        return render(item.event_type, item.params, app_url=self._app_url, secret_link=secret)

    async def execute(self, batch_size: int = 20, now: datetime | None = None) -> DispatchResult:
        sent = retried = failed = 0
        for item in await self._repo.claim_emails(batch_size, lease_seconds=120):
            try:
                message = self._render(item)
            except MessageRenderError as err:
                await self._repo.mark_failed(item.id, str(err), None)
                failed += 1
                continue
            try:
                message_id = await self._sender.send(
                    OutgoingEmail(
                        idempotency_key=f"notification-{item.id}",
                        to=item.recipient_email,
                        subject=message.subject,
                        text=message.text,
                        html=message.html,
                    )
                )
            except EmailSendError as err:
                when = next_attempt(
                    item.attempts, now or datetime.now(tz=UTC), permanent=err.permanent
                )
                await self._repo.mark_failed(item.id, err.message, when)
                if when is None:
                    failed += 1
                else:
                    retried += 1
                logger.warning(
                    "email send failed",
                    extra={"notification_id": str(item.id), "permanent": err.permanent},
                )
                continue
            await self._repo.mark_sent(item.id, message_id)
            sent += 1
        return DispatchResult(sent=sent, retried=retried, failed=failed)


@dataclass(frozen=True, slots=True)
class InboxEntry:
    id: uuid.UUID
    event_type: str
    category: str
    title: str
    body: str
    link_url: str | None
    link_label: str | None
    link_is_external: bool
    created_at: datetime
    read_at: datetime | None


class InboxUseCase:
    def __init__(self, repository: NotificationRepositoryPort, app_url: str) -> None:
        self._repo = repository
        self._app_url = app_url

    async def execute(
        self, scope: PortalScope, limit: int, before: datetime | None
    ) -> tuple[int, list[InboxEntry]]:
        inbox: Inbox = await self._repo.inbox(scope, limit, before)
        entries: list[InboxEntry] = []
        for item in inbox.items:
            try:
                r = render(item.event_type, item.params, app_url=self._app_url)
            except MessageRenderError:
                continue
            link = r.link_url
            # In-app links to our own pages are kept relative so the SPA can route them.
            if link and not r.link_is_external and link.startswith(self._app_url.rstrip("/")):
                link = link[len(self._app_url.rstrip("/")) :] or "/"
            entries.append(
                InboxEntry(
                    id=item.id,
                    event_type=item.event_type,
                    category=item.category,
                    title=r.title,
                    body=r.body,
                    link_url=link,
                    link_label=r.link_label,
                    link_is_external=r.link_is_external,
                    created_at=item.created_at,
                    read_at=item.read_at,
                )
            )
        return inbox.unread, entries


class ProcessEmailWebhookUseCase:
    """Verify a provider webhook and record it once."""

    def __init__(self, repository: NotificationRepositoryPort, secret: str) -> None:
        self._repo = repository
        self._secret = secret

    async def execute(self, headers: dict[str, str], body: bytes, now: datetime) -> bool:
        verify_webhook(self._secret, headers, body, now)
        msg_id = headers.get("svix-id") or headers.get("webhook-id") or ""
        event: DeliveryEvent = parse_resend_event(msg_id, body)
        return await self._repo.record_delivery_event(
            "resend",
            event.provider_event_id,
            event.provider_message_id,
            event.kind,
            event.occurred_at,
        )
