"""PostgreSQL adapter for classes and enrolments, running as ``lms_portal``.

Reads rely on RLS (verified global administrators only). Writes call the SECURITY DEFINER
functions from 20261215000001_classes_and_enrolments.sql, which re-check the administrator, lock
the rows involved and write audit events in the same transaction.
"""

from __future__ import annotations

import uuid
from collections.abc import Generator
from contextlib import contextmanager
from typing import Any

import psycopg
from psycopg.rows import dict_row

from app.infrastructure.database.connection import AsyncConnectionFactory
from app.infrastructure.database.portal_scope import apply_portal_tx_scope
from app.modules.people.application.ports import PortalTxScope
from app.modules.programs.application.enrolment_ports import (
    ClassEnrolmentRepositoryPort,
    CreateClassInput,
    EnrolApplicationInput,
    UpdateClassInput,
)
from app.modules.programs.application.errors import (
    CapacityReachedError,
    ClassEnrolmentConflictError,
    ClassEnrolmentNotFoundError,
    ClassEnrolmentValidationError,
    ForbiddenClassEnrolmentError,
    ProgramError,
    ProgramServiceUnavailableError,
)
from app.modules.programs.domain.enrolment import (
    ClassStatus,
    Enrolment,
    EnrolmentStatus,
    ProgramClass,
    ProgramClassDetail,
    ProgramClassListing,
    TeacherOption,
)

_CONNECTIVITY_ERRORS = (
    psycopg.OperationalError,
    psycopg.errors.ConnectionException,
    psycopg.errors.QueryCanceled,
    psycopg.errors.AdminShutdown,
    OSError,
)

_CLASS_COLUMNS = (
    "pc.id, pc.program_id, pc.name, pc.schedule_notes, pc.starts_on, pc.ends_on, pc.capacity, "
    "pc.lead_teacher_account_id, pc.status::text AS status, pc.created_at, pc.updated_at, "
    "acc.email AS lead_teacher_email, "
    "(SELECT count(*) FROM lms.enrolments e "
    " WHERE e.class_id = pc.id AND e.status = 'active') AS active_enrolment_count"
)

_ENROLMENT_COLUMNS = (
    "e.id, e.learner_profile_id, e.program_id, e.class_id, e.application_id, "
    "e.status::text AS status, e.notes, e.capacity_override_reason, e.enrolled_at, "
    "e.enrolled_by_account_id, e.withdrawn_at, e.withdrawal_reason, "
    "btrim(lp.first_name || ' ' || lp.last_name) AS learner_name, pc.name AS class_name"
)


def _message(err: Exception) -> str:
    diag = getattr(err, "diag", None)
    if diag is not None and getattr(diag, "message_primary", None):
        return str(diag.message_primary)
    return str(err).splitlines()[0].strip()


def _translate(err: psycopg.Error) -> ProgramError:
    """Map database refusals onto business errors without leaking driver details."""
    msg = _message(err)
    lower = msg.lower()
    if isinstance(err, psycopg.errors.InsufficientPrivilege):
        return ForbiddenClassEnrolmentError()
    if isinstance(err, psycopg.errors.NoDataFound):
        return ClassEnrolmentNotFoundError(msg)
    if lower.startswith("capacity reached"):
        return CapacityReachedError(msg)
    if isinstance(err, psycopg.errors.UniqueViolation) or "conflict" in lower:
        return ClassEnrolmentConflictError(msg)
    if isinstance(
        err,
        (
            psycopg.errors.CheckViolation,
            psycopg.errors.RaiseException,
            psycopg.errors.ForeignKeyViolation,
            psycopg.errors.NotNullViolation,
            psycopg.errors.InvalidTextRepresentation,
        ),
    ):
        return ClassEnrolmentValidationError(msg)
    # Anything else is a programming error: let the exception middleware return a sanitized 500.
    raise err


@contextmanager
def _database_errors() -> Generator[None]:
    try:
        yield
    except _CONNECTIVITY_ERRORS as err:
        raise ProgramServiceUnavailableError() from err
    except psycopg.Error as err:
        raise _translate(err) from err


def _map_class(row: dict[str, Any]) -> ProgramClass:
    return ProgramClass(
        id=row["id"],
        program_id=row["program_id"],
        name=row["name"],
        schedule_notes=row["schedule_notes"],
        starts_on=row["starts_on"],
        ends_on=row["ends_on"],
        capacity=row["capacity"],
        lead_teacher_account_id=row["lead_teacher_account_id"],
        status=ClassStatus(row["status"]),
        created_at=row["created_at"],
        updated_at=row["updated_at"],
        lead_teacher_email=row.get("lead_teacher_email"),
        active_enrolment_count=int(row.get("active_enrolment_count") or 0),
    )


def _map_enrolment(row: dict[str, Any]) -> Enrolment:
    return Enrolment(
        id=row["id"],
        learner_profile_id=row["learner_profile_id"],
        program_id=row["program_id"],
        class_id=row["class_id"],
        application_id=row["application_id"],
        status=EnrolmentStatus(row["status"]),
        notes=row["notes"],
        capacity_override_reason=row["capacity_override_reason"],
        enrolled_at=row["enrolled_at"],
        enrolled_by_account_id=row["enrolled_by_account_id"],
        withdrawn_at=row["withdrawn_at"],
        withdrawal_reason=row["withdrawal_reason"],
        learner_name=row.get("learner_name"),
        class_name=row.get("class_name"),
    )


class PostgresClassEnrolmentRepository(ClassEnrolmentRepositoryPort):
    def __init__(self, portal_connection_factory: AsyncConnectionFactory) -> None:
        self._connect = portal_connection_factory

    async def _scoped_cursor_rows(
        self, scope: PortalTxScope, query: str, params: dict[str, Any]
    ) -> list[dict[str, Any]]:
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
                await cur.execute(query, params)
                return await cur.fetchall()

    async def _fetch_class(
        self, cur: psycopg.AsyncCursor[dict[str, Any]], class_id: uuid.UUID
    ) -> ProgramClass | None:
        await cur.execute(
            f"SELECT {_CLASS_COLUMNS} FROM lms.program_classes pc "  # noqa: S608
            "LEFT JOIN lms.accounts acc ON acc.id = pc.lead_teacher_account_id "
            "WHERE pc.id = %(id)s",
            {"id": class_id},
        )
        row = await cur.fetchone()
        return _map_class(row) if row else None

    async def _program_capacity(
        self, cur: psycopg.AsyncCursor[dict[str, Any]], program_id: uuid.UUID
    ) -> dict[str, Any] | None:
        await cur.execute(
            "SELECT p.id, p.title, p.max_enrolments, "
            "(SELECT count(*) FROM lms.enrolments e "
            " WHERE e.program_id = p.id AND e.status = 'active') AS active_count "
            "FROM lms.programs p WHERE p.id = %(id)s",
            {"id": program_id},
        )
        return await cur.fetchone()

    async def list_program_classes(
        self, scope: PortalTxScope, program_id: uuid.UUID
    ) -> ProgramClassListing | None:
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
                program = await self._program_capacity(cur, program_id)
                if program is None:
                    return None
                await cur.execute(
                    f"SELECT {_CLASS_COLUMNS} FROM lms.program_classes pc "  # noqa: S608
                    "LEFT JOIN lms.accounts acc ON acc.id = pc.lead_teacher_account_id "
                    "WHERE pc.program_id = %(program_id)s "
                    "ORDER BY pc.starts_on NULLS LAST, lower(pc.name), pc.id",
                    {"program_id": program_id},
                )
                classes = tuple(_map_class(r) for r in await cur.fetchall())
                return ProgramClassListing(
                    program_id=program["id"],
                    program_title=program["title"],
                    program_capacity=program["max_enrolments"],
                    program_active_enrolment_count=int(program["active_count"]),
                    classes=classes,
                )

    async def get_class_detail(
        self, scope: PortalTxScope, class_id: uuid.UUID
    ) -> ProgramClassDetail | None:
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
                program_class = await self._fetch_class(cur, class_id)
                if program_class is None:
                    return None
                program = await self._program_capacity(cur, program_class.program_id)
                await cur.execute(
                    f"SELECT {_ENROLMENT_COLUMNS} FROM lms.enrolments e "  # noqa: S608
                    "JOIN lms.learner_profiles lp ON lp.id = e.learner_profile_id "
                    "JOIN lms.program_classes pc ON pc.id = e.class_id "
                    "WHERE e.class_id = %(class_id)s "
                    "ORDER BY (e.status = 'active') DESC, lp.last_name, lp.first_name, e.id",
                    {"class_id": class_id},
                )
                roster = tuple(_map_enrolment(r) for r in await cur.fetchall())
                return ProgramClassDetail(
                    program_class=program_class,
                    program_title=program["title"] if program else "",
                    program_capacity=program["max_enrolments"] if program else None,
                    program_active_enrolment_count=int(program["active_count"]) if program else 0,
                    roster=roster,
                )

    async def create_class(self, scope: PortalTxScope, data: CreateClassInput) -> ProgramClass:
        rows = await self._scoped_cursor_rows(
            scope,
            "SELECT id FROM lms.create_program_class("
            "%(program_id)s, %(name)s, %(schedule_notes)s, %(starts_on)s, %(ends_on)s, "
            "%(capacity)s::smallint, %(teacher)s)",
            {
                "program_id": data.program_id,
                "name": data.name,
                "schedule_notes": data.schedule_notes,
                "starts_on": data.starts_on,
                "ends_on": data.ends_on,
                "capacity": data.capacity,
                "teacher": data.lead_teacher_account_id,
            },
        )
        return await self._reload_class(scope, rows[0]["id"])

    async def update_class(self, scope: PortalTxScope, data: UpdateClassInput) -> ProgramClass:
        rows = await self._scoped_cursor_rows(
            scope,
            "SELECT id FROM lms.update_program_class("
            "%(class_id)s, %(expected)s, %(name)s, %(schedule_notes)s, %(starts_on)s, "
            "%(ends_on)s, %(capacity)s::smallint, %(teacher)s, %(status)s::lms.class_status)",
            {
                "class_id": data.class_id,
                "expected": data.expected_updated_at,
                "name": data.name,
                "schedule_notes": data.schedule_notes,
                "starts_on": data.starts_on,
                "ends_on": data.ends_on,
                "capacity": data.capacity,
                "teacher": data.lead_teacher_account_id,
                "status": data.status.value,
            },
        )
        return await self._reload_class(scope, rows[0]["id"])

    async def _reload_class(self, scope: PortalTxScope, class_id: uuid.UUID) -> ProgramClass:
        rows = await self._scoped_cursor_rows(
            scope,
            f"SELECT {_CLASS_COLUMNS} FROM lms.program_classes pc "  # noqa: S608
            "LEFT JOIN lms.accounts acc ON acc.id = pc.lead_teacher_account_id "
            "WHERE pc.id = %(id)s",
            {"id": class_id},
        )
        if not rows:
            raise ClassEnrolmentNotFoundError(f"Class '{class_id}' was not found.")
        return _map_class(rows[0])

    async def _reload_enrolment(self, scope: PortalTxScope, enrolment_id: uuid.UUID) -> Enrolment:
        rows = await self._scoped_cursor_rows(
            scope,
            f"SELECT {_ENROLMENT_COLUMNS} FROM lms.enrolments e "  # noqa: S608
            "JOIN lms.learner_profiles lp ON lp.id = e.learner_profile_id "
            "JOIN lms.program_classes pc ON pc.id = e.class_id "
            "WHERE e.id = %(id)s",
            {"id": enrolment_id},
        )
        if not rows:
            raise ClassEnrolmentNotFoundError(f"Enrolment '{enrolment_id}' was not found.")
        return _map_enrolment(rows[0])

    async def enrol_application(
        self, scope: PortalTxScope, data: EnrolApplicationInput
    ) -> Enrolment:
        rows = await self._scoped_cursor_rows(
            scope,
            "SELECT id FROM lms.enrol_application_in_class("
            "%(application_id)s, %(class_id)s, %(notes)s, %(reason)s)",
            {
                "application_id": data.application_id,
                "class_id": data.class_id,
                "notes": data.notes,
                "reason": data.capacity_override_reason,
            },
        )
        return await self._reload_enrolment(scope, rows[0]["id"])

    async def withdraw_enrolment(
        self, scope: PortalTxScope, enrolment_id: uuid.UUID, reason: str
    ) -> Enrolment:
        rows = await self._scoped_cursor_rows(
            scope,
            "SELECT id FROM lms.withdraw_enrolment(%(id)s, %(reason)s)",
            {"id": enrolment_id, "reason": reason},
        )
        return await self._reload_enrolment(scope, rows[0]["id"])

    async def list_enrolments(
        self,
        scope: PortalTxScope,
        *,
        application_id: uuid.UUID | None = None,
        learner_profile_id: uuid.UUID | None = None,
        class_id: uuid.UUID | None = None,
    ) -> list[Enrolment]:
        clauses: list[str] = []
        params: dict[str, Any] = {}
        if application_id is not None:
            clauses.append("e.application_id = %(application_id)s")
            params["application_id"] = application_id
        if learner_profile_id is not None:
            clauses.append("e.learner_profile_id = %(learner_profile_id)s")
            params["learner_profile_id"] = learner_profile_id
        if class_id is not None:
            clauses.append("e.class_id = %(class_id)s")
            params["class_id"] = class_id
        where_sql = " AND ".join(clauses) if clauses else "TRUE"
        rows = await self._scoped_cursor_rows(
            scope,
            f"SELECT {_ENROLMENT_COLUMNS} FROM lms.enrolments e "  # noqa: S608
            "JOIN lms.learner_profiles lp ON lp.id = e.learner_profile_id "
            "JOIN lms.program_classes pc ON pc.id = e.class_id "
            f"WHERE {where_sql} ORDER BY e.enrolled_at DESC, e.id",
            params,
        )
        return [_map_enrolment(r) for r in rows]

    async def list_eligible_teachers(
        self, scope: PortalTxScope, program_id: uuid.UUID | None = None
    ) -> list[TeacherOption]:
        rows = await self._scoped_cursor_rows(
            scope,
            "SELECT DISTINCT acc.id, acc.email, acc.display_name "
            "FROM lms.accounts acc "
            "JOIN lms.account_role_assignments ra "
            "  ON ra.account_id = acc.id AND ra.role = 'teacher' AND ra.status = 'active' "
            "WHERE acc.status = 'active' "
            "  AND (ra.program_id IS NULL OR ra.program_id = %(program_id)s) "
            "ORDER BY acc.email",
            {"program_id": program_id},
        )
        return [
            TeacherOption(account_id=r["id"], email=r["email"], display_name=r["display_name"])
            for r in rows
        ]
