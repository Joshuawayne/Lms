"""PostgreSQL adapter for learner reports, running as ``lms_portal``."""

from __future__ import annotations

import uuid
from collections.abc import Generator
from contextlib import contextmanager
from datetime import date, datetime
from typing import Any, Literal

import psycopg
from psycopg.rows import dict_row
from psycopg.types.json import Jsonb

from app.infrastructure.database.connection import AsyncConnectionFactory
from app.infrastructure.database.portal_scope import apply_portal_tx_scope
from app.modules.people.application.ports import PortalTxScope
from app.modules.reports.application.ports import (
    ReportConflictError,
    ReportError,
    ReportForbiddenError,
    ReportNotFoundError,
    ReportRepositoryPort,
    ReportUnavailableError,
    ReportValidationError,
)
from app.modules.reports.domain.assembly import (
    SECTION_TITLES,
    ReportAudience,
    ReportSection,
    SectionKey,
)
from app.modules.reports.domain.entities import (
    ClassReportRow,
    LearnerReport,
    ReportRef,
    ReportStatus,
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


def _translate(err: psycopg.Error) -> ReportError:
    msg = _message(err)
    if isinstance(err, psycopg.errors.InsufficientPrivilege):
        return ReportForbiddenError()
    if isinstance(err, psycopg.errors.NoDataFound):
        return ReportNotFoundError(msg)
    if isinstance(err, psycopg.errors.UniqueViolation) or "conflict" in msg.lower():
        return ReportConflictError(msg)
    if isinstance(
        err,
        (
            psycopg.errors.CheckViolation,
            psycopg.errors.RaiseException,
            psycopg.errors.ForeignKeyViolation,
            psycopg.errors.NotNullViolation,
        ),
    ):
        return ReportValidationError(msg)
    raise err


@contextmanager
def _database_errors() -> Generator[None]:
    try:
        yield
    except _CONNECTIVITY_ERRORS as err:
        raise ReportUnavailableError() from err
    except psycopg.Error as err:
        raise _translate(err) from err


def _day(value: Any) -> date:
    return value if isinstance(value, date) else date.fromisoformat(str(value))


def _moment(value: Any) -> datetime | None:
    if value is None or isinstance(value, datetime):
        return value
    return datetime.fromisoformat(str(value))


def _uuid(value: Any) -> uuid.UUID:
    return value if isinstance(value, uuid.UUID) else uuid.UUID(str(value))


def _sections(raw: list[dict[str, Any]] | None) -> tuple[ReportSection, ...]:
    out = []
    for s in raw or []:
        key = SectionKey(s["key"])
        out.append(ReportSection(key, s.get("title") or SECTION_TITLES[key], s.get("body") or ""))
    return tuple(out)


def map_report(doc: dict[str, Any]) -> LearnerReport:
    created_at = _moment(doc["created_at"])
    updated_at = _moment(doc["updated_at"])
    assert created_at is not None and updated_at is not None
    return LearnerReport(
        id=_uuid(doc["id"]),
        enrolment_id=_uuid(doc["enrolment_id"]),
        audience=ReportAudience(doc["audience"]),
        period_start=_day(doc["period_start"]),
        period_end=_day(doc["period_end"]),
        version=int(doc["version"]),
        previous_report_id=_uuid(doc["previous_report_id"])
        if doc.get("previous_report_id")
        else None,
        status=ReportStatus(doc["status"]),
        sections=_sections(doc.get("sections")),
        sources=doc.get("sources") or {},
        review_note=doc.get("review_note"),
        created_at=created_at,
        updated_at=updated_at,
        submitted_at=_moment(doc.get("submitted_at")),
        reviewed_at=_moment(doc.get("reviewed_at")),
        released_at=_moment(doc.get("released_at")),
        learner_name=doc["learner_name"],
        class_id=_uuid(doc["class_id"]),
        class_name=doc["class_name"],
        program_title=doc["program_title"],
        created_by=doc.get("created_by"),
        submitted_by=doc.get("submitted_by"),
    )


def _ref(report_id: Any, status: Any, version: Any) -> ReportRef | None:
    if report_id is None:
        return None
    return ReportRef(id=report_id, status=ReportStatus(status), version=int(version))


class PostgresReportRepository(ReportRepositoryPort):
    def __init__(self, portal_connection_factory: AsyncConnectionFactory) -> None:
        self._connect = portal_connection_factory

    async def _scope(self, cur: psycopg.AsyncCursor[dict[str, Any]], scope: PortalTxScope) -> None:
        await apply_portal_tx_scope(
            cur,
            session_token_hash=scope.session_token_hash,
            account_id=scope.account_id,
            supabase_user_id=scope.supabase_user_id,
        )

    async def create(
        self,
        scope: PortalTxScope,
        enrolment_id: uuid.UUID,
        audience: ReportAudience,
        period_start: date,
        period_end: date,
        sections: tuple[ReportSection, ...],
        sources: dict[str, Any],
    ) -> uuid.UUID:
        with _database_errors():
            async with (
                self._connect() as conn,
                conn.transaction(),
                conn.cursor(row_factory=dict_row) as cur,
            ):
                await self._scope(cur, scope)
                await cur.execute(
                    "SELECT lms.create_learner_report(%(enrolment)s, "
                    "%(audience)s::lms.report_audience, %(start)s, %(end)s, %(sections)s, "
                    "%(sources)s) AS id",
                    {
                        "enrolment": enrolment_id,
                        "audience": audience.value,
                        "start": period_start,
                        "end": period_end,
                        "sections": Jsonb([s.as_json() for s in sections]),
                        "sources": Jsonb(sources),
                    },
                )
                row = await cur.fetchone()
                assert row is not None
                return _uuid(row["id"])

    async def update(
        self,
        scope: PortalTxScope,
        report_id: uuid.UUID,
        expected_updated_at: datetime,
        sections: tuple[ReportSection, ...],
        sources: dict[str, Any] | None,
        period_start: date | None,
        period_end: date | None,
    ) -> None:
        with _database_errors():
            async with (
                self._connect() as conn,
                conn.transaction(),
                conn.cursor(row_factory=dict_row) as cur,
            ):
                await self._scope(cur, scope)
                await cur.execute(
                    "SELECT lms.update_learner_report(%(id)s, %(expected)s, %(sections)s, "
                    "%(sources)s, %(start)s, %(end)s)",
                    {
                        "id": report_id,
                        "expected": expected_updated_at,
                        "sections": Jsonb([s.as_json() for s in sections]),
                        "sources": Jsonb(sources) if sources is not None else None,
                        "start": period_start,
                        "end": period_end,
                    },
                )

    async def submit(
        self, scope: PortalTxScope, report_id: uuid.UUID, expected_updated_at: datetime
    ) -> None:
        with _database_errors():
            async with (
                self._connect() as conn,
                conn.transaction(),
                conn.cursor(row_factory=dict_row) as cur,
            ):
                await self._scope(cur, scope)
                await cur.execute(
                    "SELECT lms.submit_learner_report(%(id)s, %(expected)s)",
                    {"id": report_id, "expected": expected_updated_at},
                )

    async def review(
        self,
        scope: PortalTxScope,
        report_id: uuid.UUID,
        decision: Literal["release", "return"],
        note: str | None,
    ) -> None:
        with _database_errors():
            async with (
                self._connect() as conn,
                conn.transaction(),
                conn.cursor(row_factory=dict_row) as cur,
            ):
                await self._scope(cur, scope)
                await cur.execute(
                    "SELECT lms.review_learner_report(%(id)s, %(decision)s, %(note)s)",
                    {"id": report_id, "decision": decision, "note": note},
                )

    async def get(self, scope: PortalTxScope, report_id: uuid.UUID) -> LearnerReport:
        with _database_errors():
            async with (
                self._connect() as conn,
                conn.transaction(),
                conn.cursor(row_factory=dict_row) as cur,
            ):
                await self._scope(cur, scope)
                await cur.execute("SELECT lms.get_learner_report(%(id)s) AS doc", {"id": report_id})
                row = await cur.fetchone()
                if row is None or row["doc"] is None:
                    raise ReportNotFoundError(f"Report '{report_id}' was not found.")
                return map_report(row["doc"])

    async def class_overview(
        self, scope: PortalTxScope, class_id: uuid.UUID
    ) -> list[ClassReportRow]:
        with _database_errors():
            async with (
                self._connect() as conn,
                conn.transaction(),
                conn.cursor(row_factory=dict_row) as cur,
            ):
                await self._scope(cur, scope)
                await cur.execute(
                    "SELECT * FROM lms.class_report_overview(%(id)s)", {"id": class_id}
                )
                return [
                    ClassReportRow(
                        enrolment_id=r["enrolment_id"],
                        learner_name=r["learner_name"],
                        enrolled_on=r["enrolled_on"],
                        teacher_report=_ref(
                            r["teacher_report_id"], r["teacher_status"], r["teacher_version"]
                        ),
                        parent_report=_ref(
                            r["parent_report_id"], r["parent_status"], r["parent_version"]
                        ),
                    )
                    for r in await cur.fetchall()
                ]

    async def for_review(self, scope: PortalTxScope, status: ReportStatus) -> list[LearnerReport]:
        with _database_errors():
            async with (
                self._connect() as conn,
                conn.transaction(),
                conn.cursor(row_factory=dict_row) as cur,
            ):
                await self._scope(cur, scope)
                await cur.execute(
                    "SELECT doc FROM lms.admin_reports_for_review("
                    "%(status)s::lms.report_status) AS doc",
                    {"status": status.value},
                )
                return [map_report(r["doc"]) for r in await cur.fetchall()]
