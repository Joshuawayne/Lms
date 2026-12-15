"""PostgreSQL adapter for the activity library, running as ``lms_portal``."""

from __future__ import annotations

import uuid
from collections.abc import Generator
from contextlib import contextmanager
from datetime import datetime
from typing import Any

import psycopg
from psycopg.rows import dict_row
from psycopg.types.json import Jsonb

from app.infrastructure.database.connection import AsyncConnectionFactory
from app.infrastructure.database.portal_scope import apply_portal_tx_scope
from app.modules.activities.application.ports import (
    ActivityConflictError,
    ActivityError,
    ActivityForbiddenError,
    ActivityNotFoundError,
    ActivityRepositoryPort,
    ActivityUnavailableError,
    ActivityValidationError,
)
from app.modules.activities.domain.blocks import ActivityCategory, blocks_from_stored
from app.modules.activities.domain.entities import (
    ActivityContent,
    ActivityDetail,
    ActivityDraft,
    ActivityVersion,
    LibraryItem,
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


def _translate(err: psycopg.Error) -> ActivityError:
    msg = _message(err)
    if isinstance(err, psycopg.errors.InsufficientPrivilege):
        return ActivityForbiddenError()
    if isinstance(err, psycopg.errors.NoDataFound):
        return ActivityNotFoundError(msg)
    if "conflict" in msg.lower():
        return ActivityConflictError(msg)
    if isinstance(
        err,
        (
            psycopg.errors.CheckViolation,
            psycopg.errors.RaiseException,
            psycopg.errors.ForeignKeyViolation,
            psycopg.errors.NotNullViolation,
        ),
    ):
        return ActivityValidationError(msg)
    raise err


@contextmanager
def _database_errors() -> Generator[None]:
    try:
        yield
    except _CONNECTIVITY_ERRORS as err:
        raise ActivityUnavailableError() from err
    except psycopg.Error as err:
        raise _translate(err) from err


def _moment(value: Any) -> datetime:
    return value if isinstance(value, datetime) else datetime.fromisoformat(str(value))


def _content(doc: dict[str, Any]) -> ActivityContent:
    return ActivityContent(
        title=doc["title"],
        summary=doc.get("summary"),
        category=ActivityCategory(doc["category"]),
        blocks=blocks_from_stored(doc.get("blocks")),
    )


def map_detail(doc: dict[str, Any]) -> ActivityDetail:
    draft = doc.get("draft")
    return ActivityDetail(
        id=uuid.UUID(str(doc["id"])),
        is_template=bool(doc["is_template"]),
        can_edit=bool(doc["can_edit"]),
        based_on_version_id=(
            uuid.UUID(str(doc["based_on_version_id"])) if doc.get("based_on_version_id") else None
        ),
        draft=(
            ActivityDraft(content=_content(draft), updated_at=_moment(draft["updated_at"]))
            if draft
            else None
        ),
        versions=tuple(
            ActivityVersion(
                id=uuid.UUID(str(v["id"])),
                version=int(v["version"]),
                content=_content(v),
                published_at=_moment(v["published_at"]),
            )
            for v in doc.get("versions") or []
        ),
    )


class PostgresActivityRepository(ActivityRepositoryPort):
    def __init__(self, portal_connection_factory: AsyncConnectionFactory) -> None:
        self._connect = portal_connection_factory

    async def _scope(self, cur: psycopg.AsyncCursor[dict[str, Any]], scope: PortalTxScope) -> None:
        await apply_portal_tx_scope(
            cur,
            session_token_hash=scope.session_token_hash,
            account_id=scope.account_id,
            supabase_user_id=scope.supabase_user_id,
        )

    async def _one(
        self, scope: PortalTxScope, sql: str, params: dict[str, Any]
    ) -> dict[str, Any] | None:
        with _database_errors():
            async with (
                self._connect() as conn,
                conn.transaction(),
                conn.cursor(row_factory=dict_row) as cur,
            ):
                await self._scope(cur, scope)
                await cur.execute(sql, params)
                return await cur.fetchone()

    async def library(self, scope: PortalTxScope) -> list[LibraryItem]:
        with _database_errors():
            async with (
                self._connect() as conn,
                conn.transaction(),
                conn.cursor(row_factory=dict_row) as cur,
            ):
                await self._scope(cur, scope)
                await cur.execute("SELECT * FROM lms.activity_library()")
                return [
                    LibraryItem(
                        activity_id=r["activity_id"],
                        title=r["title"],
                        summary=r["summary"],
                        category=ActivityCategory(r["category"]),
                        is_template=r["is_template"],
                        is_mine=r["is_mine"],
                        owner_name=r["owner_name"],
                        latest_version_id=r["latest_version_id"],
                        latest_version=r["latest_version"],
                        published_at=r["published_at"],
                        has_unpublished_changes=bool(r["has_unpublished_changes"]),
                        block_count=r["block_count"],
                        draft_updated_at=r["draft_updated_at"],
                    )
                    for r in await cur.fetchall()
                ]

    async def get(self, scope: PortalTxScope, activity_id: uuid.UUID) -> ActivityDetail:
        row = await self._one(scope, "SELECT lms.get_activity(%(id)s) AS doc", {"id": activity_id})
        if row is None or row["doc"] is None:
            raise ActivityNotFoundError("Activity not found.")
        return map_detail(row["doc"])

    async def create(
        self, scope: PortalTxScope, content: ActivityContent, based_on_version_id: uuid.UUID | None
    ) -> uuid.UUID:
        row = await self._one(
            scope,
            "SELECT lms.create_activity(%(title)s, %(summary)s, "
            "%(category)s::lms.activity_category, "
            "%(blocks)s, %(based_on)s) AS id",
            {
                "title": content.title,
                "summary": content.summary,
                "category": content.category.value,
                "blocks": Jsonb([b.as_json() for b in content.blocks]),
                "based_on": based_on_version_id,
            },
        )
        assert row is not None
        created: uuid.UUID = row["id"]
        return created

    async def save_draft(
        self,
        scope: PortalTxScope,
        activity_id: uuid.UUID,
        expected_updated_at: datetime,
        content: ActivityContent,
    ) -> datetime:
        row = await self._one(
            scope,
            "SELECT lms.save_activity_draft(%(id)s, %(expected)s, %(title)s, %(summary)s, "
            "%(category)s::lms.activity_category, %(blocks)s) AS saved_at",
            {
                "id": activity_id,
                "expected": expected_updated_at,
                "title": content.title,
                "summary": content.summary,
                "category": content.category.value,
                "blocks": Jsonb([b.as_json() for b in content.blocks]),
            },
        )
        assert row is not None
        saved: datetime = row["saved_at"]
        return saved

    async def publish(
        self, scope: PortalTxScope, activity_id: uuid.UUID, expected_updated_at: datetime
    ) -> uuid.UUID:
        row = await self._one(
            scope,
            "SELECT lms.publish_activity(%(id)s, %(expected)s) AS id",
            {"id": activity_id, "expected": expected_updated_at},
        )
        assert row is not None
        published: uuid.UUID = row["id"]
        return published

    async def archive(self, scope: PortalTxScope, activity_id: uuid.UUID) -> None:
        await self._one(scope, "SELECT lms.archive_activity(%(id)s)", {"id": activity_id})
