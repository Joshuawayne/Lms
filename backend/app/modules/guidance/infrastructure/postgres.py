"""PostgreSQL adapter for private teacher reflections, running as ``lms_portal``."""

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
from app.modules.guidance.application.ports import (
    ReflectionConflictError,
    ReflectionError,
    ReflectionForbiddenError,
    ReflectionNotFoundError,
    ReflectionRepositoryPort,
    ReflectionUnavailableError,
    ReflectionValidationError,
)
from app.modules.guidance.domain.reflections import (
    Reflection,
    ReflectionDraft,
    ReflectionKind,
    SessionToReflect,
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


def _translate(err: psycopg.Error) -> ReflectionError:
    msg = _message(err)
    if isinstance(err, psycopg.errors.InsufficientPrivilege):
        return ReflectionForbiddenError()
    if isinstance(err, psycopg.errors.NoDataFound):
        return ReflectionNotFoundError(msg)
    if "conflict" in msg.lower():
        return ReflectionConflictError(msg)
    if isinstance(
        err,
        (
            psycopg.errors.CheckViolation,
            psycopg.errors.RaiseException,
            psycopg.errors.ForeignKeyViolation,
            psycopg.errors.NotNullViolation,
        ),
    ):
        return ReflectionValidationError(msg)
    raise err


@contextmanager
def _database_errors() -> Generator[None]:
    try:
        yield
    except _CONNECTIVITY_ERRORS as err:
        raise ReflectionUnavailableError() from err
    except psycopg.Error as err:
        raise _translate(err) from err


def _map(row: dict[str, Any]) -> Reflection:
    return Reflection(
        id=row["id"],
        kind=ReflectionKind(row["kind"]),
        class_id=row["class_id"],
        class_name=row["class_name"],
        session_id=row["session_id"],
        session_on=row["session_on"],
        session_topic=row["session_topic"],
        enrolment_id=row["enrolment_id"],
        learner_name=row["learner_name"],
        reflected_on=row["reflected_on"],
        what_worked=row["what_worked"],
        what_to_change=row["what_to_change"],
        notes=row["notes"],
        archived_at=row["archived_at"],
        created_at=row["created_at"],
        updated_at=row["updated_at"],
    )


class PostgresReflectionRepository(ReflectionRepositoryPort):
    def __init__(self, portal_connection_factory: AsyncConnectionFactory) -> None:
        self._connect = portal_connection_factory

    async def _scope(self, cur: psycopg.AsyncCursor[dict[str, Any]], scope: PortalTxScope) -> None:
        await apply_portal_tx_scope(
            cur,
            session_token_hash=scope.session_token_hash,
            account_id=scope.account_id,
            supabase_user_id=scope.supabase_user_id,
        )

    async def save(
        self,
        scope: PortalTxScope,
        draft: ReflectionDraft,
        reflection_id: uuid.UUID | None,
        expected_updated_at: datetime | None,
    ) -> uuid.UUID:
        with _database_errors():
            async with (
                self._connect() as conn,
                conn.transaction(),
                conn.cursor(row_factory=dict_row) as cur,
            ):
                await self._scope(cur, scope)
                await cur.execute(
                    "SELECT lms.save_teacher_reflection(%(id)s, %(expected)s, "
                    "%(kind)s::lms.reflection_kind, %(class)s, %(session)s, %(enrolment)s, "
                    "%(worked)s, %(change)s, %(notes)s) AS id",
                    {
                        "id": reflection_id,
                        "expected": expected_updated_at,
                        "kind": draft.kind.value,
                        "class": draft.class_id,
                        "session": draft.session_id,
                        "enrolment": draft.enrolment_id,
                        "worked": draft.what_worked,
                        "change": draft.what_to_change,
                        "notes": draft.notes,
                    },
                )
                row = await cur.fetchone()
                assert row is not None
                saved: uuid.UUID = row["id"]
                return saved

    async def archive(self, scope: PortalTxScope, reflection_id: uuid.UUID) -> None:
        with _database_errors():
            async with (
                self._connect() as conn,
                conn.transaction(),
                conn.cursor(row_factory=dict_row) as cur,
            ):
                await self._scope(cur, scope)
                await cur.execute(
                    "SELECT lms.archive_teacher_reflection(%(id)s)", {"id": reflection_id}
                )

    async def list_mine(
        self,
        scope: PortalTxScope,
        class_id: uuid.UUID | None,
        enrolment_id: uuid.UUID | None,
        include_archived: bool,
    ) -> list[Reflection]:
        with _database_errors():
            async with (
                self._connect() as conn,
                conn.transaction(),
                conn.cursor(row_factory=dict_row) as cur,
            ):
                await self._scope(cur, scope)
                await cur.execute(
                    "SELECT * FROM lms.my_teacher_reflections(%(class)s, %(enrolment)s, "
                    "%(archived)s)",
                    {"class": class_id, "enrolment": enrolment_id, "archived": include_archived},
                )
                return [_map(r) for r in await cur.fetchall()]

    async def sessions_to_reflect(self, scope: PortalTxScope, days: int) -> list[SessionToReflect]:
        with _database_errors():
            async with (
                self._connect() as conn,
                conn.transaction(),
                conn.cursor(row_factory=dict_row) as cur,
            ):
                await self._scope(cur, scope)
                await cur.execute(
                    "SELECT * FROM lms.teacher_sessions_to_reflect(%(days)s)", {"days": days}
                )
                return [
                    SessionToReflect(
                        session_id=r["session_id"],
                        class_id=r["class_id"],
                        class_name=r["class_name"],
                        scheduled_on=r["scheduled_on"],
                        topic=r["topic"],
                    )
                    for r in await cur.fetchall()
                ]
