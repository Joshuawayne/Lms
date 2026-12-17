"""PostgreSQL adapter for notifications (lms_portal).

Worker and webhook calls run without a user session; inbox, preference and admin calls run in the
caller's portal scope.
"""

from __future__ import annotations

import uuid
from collections.abc import Generator
from contextlib import contextmanager
from datetime import datetime
from typing import Any

import psycopg
from psycopg.rows import dict_row

from app.infrastructure.database.connection import AsyncConnectionFactory
from app.infrastructure.database.portal_scope import apply_portal_tx_scope
from app.modules.notifications.application.ports import (
    ClaimedEmail,
    DeliveryRow,
    Inbox,
    InboxItem,
    NotificationRepositoryPort,
    PortalScope,
    Preference,
)
from app.modules.notifications.application.use_cases import (
    NotificationConflictError,
    NotificationError,
    NotificationForbiddenError,
    NotificationNotFoundError,
    NotificationUnavailableError,
    NotificationValidationError,
)

_CONNECTIVITY_ERRORS = (
    psycopg.OperationalError,
    psycopg.errors.ConnectionException,
    psycopg.errors.QueryCanceled,
    psycopg.errors.AdminShutdown,
    OSError,
)


def _message(err: Exception) -> str:
    diag = getattr(err, "diag", None)
    if diag is not None and getattr(diag, "message_primary", None):
        return str(diag.message_primary)
    return str(err).splitlines()[0].strip()


def _translate(err: psycopg.Error) -> NotificationError:
    msg = _message(err)
    if isinstance(err, psycopg.errors.InsufficientPrivilege):
        return NotificationForbiddenError()
    if isinstance(err, psycopg.errors.NoDataFound):
        return NotificationNotFoundError(msg)
    if "conflict" in msg.lower():
        return NotificationConflictError(msg.replace("Email conflict: ", ""))
    if isinstance(err, (psycopg.errors.CheckViolation, psycopg.errors.RaiseException)):
        return NotificationValidationError(msg)
    raise err


@contextmanager
def _database_errors() -> Generator[None]:
    try:
        yield
    except _CONNECTIVITY_ERRORS as err:
        raise NotificationUnavailableError() from err
    except psycopg.Error as err:
        raise _translate(err) from err


class PostgresNotificationRepository(NotificationRepositoryPort):
    def __init__(self, portal_connection_factory: AsyncConnectionFactory) -> None:
        self._factory = portal_connection_factory

    async def _run(
        self,
        sql: str,
        params: dict[str, Any],
        *,
        scope: PortalScope | None = None,
        fetch: str = "none",
    ) -> Any:
        with _database_errors():
            async with (
                self._factory() as conn,
                conn.transaction(),
                conn.cursor(row_factory=dict_row) as cur,
            ):
                if scope is not None:
                    await apply_portal_tx_scope(
                        cur,
                        session_token_hash=scope.session_token_hash,
                        account_id=scope.account_id,
                        supabase_user_id=scope.supabase_user_id,
                    )
                await cur.execute(sql, params)
                if fetch == "all":
                    return await cur.fetchall()
                if fetch == "one":
                    return await cur.fetchone()
                return None

    # ── worker ──
    async def claim_emails(self, limit: int, lease_seconds: int) -> list[ClaimedEmail]:
        rows = await self._run(
            "SELECT * FROM lms.claim_notification_emails(%(l)s, %(s)s)",
            {"l": limit, "s": lease_seconds},
            fetch="all",
        )
        return [
            ClaimedEmail(
                id=r["id"],
                event_type=r["event_type"],
                recipient_email=r["recipient_email"],
                recipient_name=r["recipient_name"],
                params=dict(r["params"] or {}),
                secret_params=bytes(r["secret_params"]) if r["secret_params"] else None,
                attempts=int(r["attempts"]),
            )
            for r in rows
        ]

    async def mark_sent(self, notification_id: uuid.UUID, provider_message_id: str) -> None:
        await self._run(
            "SELECT lms.mark_notification_sent(%(i)s, %(m)s)",
            {"i": notification_id, "m": provider_message_id},
        )

    async def mark_failed(
        self, notification_id: uuid.UUID, error: str, retry_at: datetime | None
    ) -> None:
        await self._run(
            "SELECT lms.mark_notification_failed(%(i)s, %(e)s, %(r)s)",
            {"i": notification_id, "e": error[:500], "r": retry_at},
        )

    # ── webhooks ──
    async def record_delivery_event(
        self,
        provider: str,
        provider_event_id: str,
        provider_message_id: str | None,
        kind: str,
        occurred_at: datetime | None,
    ) -> bool:
        row = await self._run(
            "SELECT lms.record_email_delivery_event(%(p)s, %(e)s, %(m)s, %(k)s, %(o)s) AS fresh",
            {
                "p": provider,
                "e": provider_event_id,
                "m": provider_message_id,
                "k": kind,
                "o": occurred_at,
            },
            fetch="one",
        )
        return bool(row["fresh"])

    # ── inbox ──
    async def inbox(self, scope: PortalScope, limit: int, before: datetime | None) -> Inbox:
        row = await self._run(
            "SELECT lms.my_notifications(%(l)s, %(b)s) AS doc",
            {"l": limit, "b": before},
            scope=scope,
            fetch="one",
        )
        doc = row["doc"]
        return Inbox(
            unread=int(doc["unread"]),
            items=[
                InboxItem(
                    id=uuid.UUID(str(i["id"])),
                    event_type=i["event_type"],
                    category=i["category"],
                    params=dict(i["params"] or {}),
                    created_at=datetime.fromisoformat(i["created_at"]),
                    read_at=datetime.fromisoformat(i["read_at"]) if i["read_at"] else None,
                )
                for i in doc["items"]
            ],
        )

    async def mark_read(self, scope: PortalScope, ids: list[uuid.UUID] | None) -> int:
        row = await self._run(
            "SELECT lms.mark_my_notifications_read(%(ids)s::uuid[]) AS n",
            {"ids": ids},
            scope=scope,
            fetch="one",
        )
        return int(row["n"])

    async def preferences(self, scope: PortalScope) -> list[Preference]:
        rows = await self._run(
            "SELECT * FROM lms.my_notification_preferences()", {}, scope=scope, fetch="all"
        )
        return [Preference(category=r["category"], email_enabled=r["email_enabled"]) for r in rows]

    async def set_preference(self, scope: PortalScope, category: str, enabled: bool) -> None:
        await self._run(
            "SELECT lms.set_my_notification_preference(%(c)s, %(e)s)",
            {"c": category, "e": enabled},
            scope=scope,
        )

    # ── administrator ──
    async def deliveries(
        self, scope: PortalScope, status: str | None, limit: int
    ) -> list[DeliveryRow]:
        rows = await self._run(
            "SELECT * FROM lms.admin_email_deliveries(%(s)s, %(l)s)",
            {"s": status, "l": limit},
            scope=scope,
            fetch="all",
        )
        return [DeliveryRow(**r) for r in rows]

    async def retry(self, scope: PortalScope, notification_id: uuid.UUID) -> None:
        await self._run("SELECT lms.admin_retry_email(%(i)s)", {"i": notification_id}, scope=scope)
