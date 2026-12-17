"""PostgreSQL adapter for program skill frameworks, running as ``lms_portal``."""

from __future__ import annotations

import uuid
from collections.abc import Generator
from contextlib import contextmanager
from datetime import date
from typing import Any, Literal

import psycopg
from psycopg.rows import dict_row
from psycopg.types.json import Jsonb

from app.infrastructure.database.connection import AsyncConnectionFactory
from app.infrastructure.database.portal_scope import apply_portal_tx_scope
from app.modules.people.application.ports import PortalTxScope
from app.modules.skills.application.ports import (
    SkillConflictError,
    SkillError,
    SkillForbiddenError,
    SkillNotFoundError,
    SkillUnavailableError,
    SkillValidationError,
)
from app.modules.skills.domain.framework import ChangeKind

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


def _translate(err: psycopg.Error) -> SkillError:
    msg = _message(err)
    if isinstance(err, psycopg.errors.InsufficientPrivilege):
        return SkillForbiddenError(msg.removeprefix("Unauthorized: ").capitalize())
    if isinstance(err, psycopg.errors.NoDataFound):
        return SkillNotFoundError(msg)
    if "conflict" in msg.lower():
        return SkillConflictError(msg.replace("Skill change conflict: ", "").capitalize())
    if isinstance(
        err,
        (
            psycopg.errors.CheckViolation,
            psycopg.errors.RaiseException,
            psycopg.errors.ForeignKeyViolation,
            psycopg.errors.NotNullViolation,
            psycopg.errors.UniqueViolation,
            psycopg.errors.InvalidTextRepresentation,
        ),
    ):
        return SkillValidationError(msg)
    raise err


@contextmanager
def _database_errors() -> Generator[None]:
    try:
        yield
    except _CONNECTIVITY_ERRORS as err:
        raise SkillUnavailableError() from err
    except psycopg.Error as err:
        raise _translate(err) from err


class PostgresSkillRepository:
    def __init__(self, portal_factory: AsyncConnectionFactory) -> None:
        self._connect = portal_factory

    async def _call(self, scope: PortalTxScope, sql: str, params: tuple[Any, ...]) -> Any:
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
                row = await cur.fetchone()
                return None if row is None else row["result"]

    async def my_programs(self, scope: PortalTxScope) -> list[dict[str, Any]]:
        result: list[dict[str, Any]] = await self._call(
            scope, "SELECT lms.my_skill_programs() AS result", ()
        )
        return result

    async def framework(self, scope: PortalTxScope, program_id: uuid.UUID) -> dict[str, Any]:
        result: dict[str, Any] = await self._call(
            scope, "SELECT lms.program_skill_framework(%s) AS result", (program_id,)
        )
        return result

    async def propose(
        self,
        scope: PortalTxScope,
        program_id: uuid.UUID,
        kind: ChangeKind,
        skill_id: uuid.UUID | None,
        payload: dict[str, Any],
        reason: str | None,
    ) -> dict[str, Any]:
        result: dict[str, Any] = await self._call(
            scope,
            "SELECT lms.propose_skill_change(%s, %s, %s, %s, %s) AS result",
            (program_id, kind.value, skill_id, Jsonb(payload), reason),
        )
        return result

    async def decide(
        self,
        scope: PortalTxScope,
        change_id: uuid.UUID,
        decision: Literal["approve", "reject"],
        note: str | None,
    ) -> dict[str, Any]:
        result: dict[str, Any] = await self._call(
            scope,
            "SELECT lms.decide_skill_change(%s, %s, %s) AS result",
            (change_id, decision, note),
        )
        return result

    async def withdraw(self, scope: PortalTxScope, change_id: uuid.UUID) -> None:
        await self._call(
            scope, "SELECT lms.withdraw_skill_change(%s)::text AS result", (change_id,)
        )

    async def activity_tags(self, scope: PortalTxScope, activity_id: uuid.UUID) -> dict[str, Any]:
        result: dict[str, Any] = await self._call(
            scope, "SELECT lms.activity_skill_tags_view(%s) AS result", (activity_id,)
        )
        return result

    async def set_activity_tags(
        self,
        scope: PortalTxScope,
        activity_id: uuid.UUID,
        block_id: str,
        program_id: uuid.UUID,
        skill_ids: list[uuid.UUID],
    ) -> None:
        await self._call(
            scope,
            "SELECT lms.set_activity_skill_tags(%s, %s, %s, %s::uuid[])::text AS result",
            (activity_id, block_id, program_id, skill_ids),
        )

    async def meeting_view(self, scope: PortalTxScope, program_id: uuid.UUID) -> dict[str, Any]:
        result: dict[str, Any] = await self._call(
            scope, "SELECT lms.admin_skill_meeting_view(%s) AS result", (program_id,)
        )
        return result

    async def record_meeting(
        self, scope: PortalTxScope, program_id: uuid.UUID, held_on: date, notes: str | None
    ) -> uuid.UUID:
        result = await self._call(
            scope,
            "SELECT lms.record_skill_meeting(%s, %s, %s) AS result",
            (program_id, held_on, notes),
        )
        return uuid.UUID(str(result))
