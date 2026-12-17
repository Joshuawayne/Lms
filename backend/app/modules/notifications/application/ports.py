"""Ports for notifications: the outbox/inbox store, the email sender and secret encryption."""

from __future__ import annotations

import uuid
from dataclasses import dataclass
from datetime import datetime
from typing import Any, Protocol


@dataclass(frozen=True, slots=True)
class PortalScope:
    """The signed-in caller, as the people module passes it to repositories."""

    account_id: uuid.UUID
    supabase_user_id: uuid.UUID
    session_token_hash: str


@dataclass(frozen=True, slots=True)
class ClaimedEmail:
    id: uuid.UUID
    event_type: str
    recipient_email: str
    recipient_name: str | None
    params: dict[str, Any]
    secret_params: bytes | None
    attempts: int


@dataclass(frozen=True, slots=True)
class InboxItem:
    id: uuid.UUID
    event_type: str
    category: str
    params: dict[str, Any]
    created_at: datetime
    read_at: datetime | None


@dataclass(frozen=True, slots=True)
class Inbox:
    unread: int
    items: list[InboxItem]


@dataclass(frozen=True, slots=True)
class Preference:
    category: str
    email_enabled: bool


@dataclass(frozen=True, slots=True)
class DeliveryRow:
    id: uuid.UUID
    event_type: str
    recipient_email: str
    email_status: str
    email_attempts: int
    last_error: str | None
    created_at: datetime
    sent_at: datetime | None
    delivered_at: datetime | None
    suppressed: bool


class NotificationRepositoryPort(Protocol):
    # worker
    async def claim_emails(self, limit: int, lease_seconds: int) -> list[ClaimedEmail]: ...
    async def mark_sent(self, notification_id: uuid.UUID, provider_message_id: str) -> None: ...
    async def mark_failed(
        self, notification_id: uuid.UUID, error: str, retry_at: datetime | None
    ) -> None: ...

    # webhooks
    async def record_delivery_event(
        self,
        provider: str,
        provider_event_id: str,
        provider_message_id: str | None,
        kind: str,
        occurred_at: datetime | None,
    ) -> bool: ...

    # inbox
    async def inbox(self, scope: PortalScope, limit: int, before: datetime | None) -> Inbox: ...
    async def mark_read(self, scope: PortalScope, ids: list[uuid.UUID] | None) -> int: ...
    async def preferences(self, scope: PortalScope) -> list[Preference]: ...
    async def set_preference(self, scope: PortalScope, category: str, enabled: bool) -> None: ...

    # administrator
    async def deliveries(
        self, scope: PortalScope, status: str | None, limit: int
    ) -> list[DeliveryRow]: ...
    async def retry(self, scope: PortalScope, notification_id: uuid.UUID) -> None: ...


@dataclass(frozen=True, slots=True)
class OutgoingEmail:
    idempotency_key: str
    to: str
    subject: str
    text: str
    html: str


class EmailSendError(Exception):
    def __init__(self, message: str, *, permanent: bool) -> None:
        super().__init__(message)
        self.message = message
        self.permanent = permanent


class EmailSenderPort(Protocol):
    """Sends one email; returns the provider's message id. Raises EmailSendError."""

    name: str

    async def send(self, email: OutgoingEmail) -> str: ...


class SecretCipherPort(Protocol):
    def encrypt(self, plaintext: str) -> bytes: ...
    def decrypt(self, ciphertext: bytes) -> str: ...
