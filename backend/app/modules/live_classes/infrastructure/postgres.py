"""PostgreSQL adapter for live class rooms, running as ``lms_portal``."""

from __future__ import annotations

import uuid
from collections.abc import Generator
from contextlib import contextmanager
from datetime import date
from typing import Any

import psycopg
from psycopg.rows import dict_row

from app.infrastructure.database.connection import AsyncConnectionFactory
from app.infrastructure.database.portal_scope import apply_portal_tx_scope
from app.modules.live_classes.application.ports import (
    LiveClassConflictError,
    LiveClassError,
    LiveClassForbiddenError,
    LiveClassNotFoundError,
    LiveClassRepositoryPort,
    LiveClassUnavailableError,
    LiveClassValidationError,
)
from app.modules.live_classes.domain.rooms import (
    LiveClassSession,
    LiveRoom,
    RoomDraft,
    RoomProvider,
    RoomStatus,
)
from app.modules.people.application.ports import PortalTxScope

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


def _translate(err: psycopg.Error) -> LiveClassError:
    msg = _message(err)
    if isinstance(err, psycopg.errors.InsufficientPrivilege):
        return LiveClassForbiddenError()
    if isinstance(err, psycopg.errors.NoDataFound):
        return LiveClassNotFoundError(msg)
    if "conflict" in msg.lower():
        return LiveClassConflictError(msg)
    if isinstance(
        err,
        (
            psycopg.errors.CheckViolation,
            psycopg.errors.RaiseException,
            psycopg.errors.NotNullViolation,
        ),
    ):
        return LiveClassValidationError(msg)
    raise err


@contextmanager
def _database_errors() -> Generator[None]:
    try:
        yield
    except _CONNECTIVITY_ERRORS as err:
        raise LiveClassUnavailableError() from err
    except psycopg.Error as err:
        raise _translate(err) from err


def _map(r: dict[str, Any]) -> LiveClassSession:
    room = None
    if r["room_id"] is not None:
        room = LiveRoom(
            id=r["room_id"],
            provider=RoomProvider(r["provider"]),
            join_url=r["join_url"],
            notes=r["notes"],
            status=RoomStatus(r["room_status"]),
            opened_at=r["opened_at"],
            ended_at=r["ended_at"],
            recording_url=r["recording_url"],
        )
    return LiveClassSession(
        session_id=r["session_id"],
        class_id=r["class_id"],
        class_name=r["class_name"],
        scheduled_on=r["scheduled_on"],
        starts_at=r["starts_at"],
        ends_at=r["ends_at"],
        topic=r["topic"],
        session_status=str(r["session_status"]),
        room=room,
    )


class PostgresLiveClassRepository(LiveClassRepositoryPort):
    def __init__(self, portal_connection_factory: AsyncConnectionFactory) -> None:
        self._connect = portal_connection_factory

    async def _run(
        self, scope: PortalTxScope, sql: str, params: dict[str, Any], *, many: bool = False
    ) -> Any:
        with _database_errors():
            async with (
                self._connect() as conn,
                conn.transaction(),
                conn.cursor(row_factory=dict_row) as cur,
            ):
                await apply_portal_tx_scope(
                    cur,
                    session_token_hash=scope.session_token_hash,
                    account_id=scope.account_id,
                    supabase_user_id=scope.supabase_user_id,
                )
                await cur.execute(sql, params)
                return await cur.fetchall() if many else await cur.fetchone()

    async def sessions(
        self, scope: PortalTxScope, start: date, end: date
    ) -> list[LiveClassSession]:
        rows = await self._run(
            scope,
            "SELECT * FROM lms.teacher_live_classes(%(start)s, %(end)s)",
            {"start": start, "end": end},
            many=True,
        )
        return [_map(r) for r in rows]

    async def session(self, scope: PortalTxScope, session_id: uuid.UUID) -> LiveClassSession:
        rows = await self._run(
            scope,
            "SELECT * FROM lms.teacher_live_classes(NULL, NULL, %(id)s)",
            {"id": session_id},
            many=True,
        )
        if not rows:
            raise LiveClassNotFoundError("Session not found.")
        return _map(rows[0])

    async def set_room(self, scope: PortalTxScope, session_id: uuid.UUID, draft: RoomDraft) -> None:
        await self._run(
            scope,
            "SELECT lms.set_live_room(%(id)s, %(provider)s::lms.live_room_provider, %(url)s, "
            "%(notes)s)",
            {
                "id": session_id,
                "provider": draft.provider.value,
                "url": draft.join_url,
                "notes": draft.notes,
            },
        )

    async def open_room(self, scope: PortalTxScope, session_id: uuid.UUID) -> None:
        await self._run(scope, "SELECT lms.open_live_room(%(id)s)", {"id": session_id})

    async def end_room(
        self, scope: PortalTxScope, session_id: uuid.UUID, recording_url: str | None
    ) -> None:
        await self._run(
            scope,
            "SELECT lms.end_live_room(%(id)s, %(recording)s)",
            {"id": session_id, "recording": recording_url},
        )
