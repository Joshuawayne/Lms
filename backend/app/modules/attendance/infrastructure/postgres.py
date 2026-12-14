"""PostgreSQL adapter for sessions and attendance, running as ``lms_portal``.

Writes call the SECURITY DEFINER functions from 20261216000001_class_sessions_and_attendance.sql,
which check the administrator or lead teacher, lock rows and write audit events.
"""

from __future__ import annotations

import uuid
from collections.abc import Generator
from contextlib import contextmanager
from datetime import date, time
from typing import Any

import psycopg
from psycopg.rows import dict_row
from psycopg.types.json import Jsonb

from app.infrastructure.database.connection import AsyncConnectionFactory
from app.infrastructure.database.portal_scope import apply_portal_tx_scope
from app.modules.attendance.application.ports import (
    AttendanceConflictError,
    AttendanceError,
    AttendanceForbiddenError,
    AttendanceNotFoundError,
    AttendanceRepositoryPort,
    AttendanceUnavailableError,
    AttendanceValidationError,
)
from app.modules.attendance.domain.entities import (
    AttendanceCounts,
    AttendanceEntry,
    AttendanceStatus,
    ClassSession,
    RegisterEntry,
    SessionListing,
    SessionRegister,
    SessionStatus,
    TeacherClassSummary,
)
from app.modules.people.application.ports import PortalTxScope

_CONNECTIVITY_ERRORS = (
    psycopg.OperationalError,
    psycopg.errors.ConnectionException,
    psycopg.errors.QueryCanceled,
    psycopg.errors.AdminShutdown,
    OSError,
)

_SESSION_COLUMNS = (
    "cs.id, cs.class_id, cs.scheduled_on, cs.starts_at, cs.ends_at, cs.topic, "
    "cs.status::text AS status, cs.cancellation_reason, cs.created_at, cs.updated_at, "
    "count(ar.id) FILTER (WHERE ar.status = 'present') AS present_count, "
    "count(ar.id) FILTER (WHERE ar.status = 'late') AS late_count, "
    "count(ar.id) FILTER (WHERE ar.status = 'absent') AS absent_count, "
    "count(ar.id) FILTER (WHERE ar.status = 'excused') AS excused_count, "
    "(SELECT count(*) FROM lms.enrolments e "
    " WHERE e.class_id = cs.class_id AND e.status = 'active') AS active_roster"
)


def _message(err: Exception) -> str:
    diag = getattr(err, "diag", None)
    if diag is not None and getattr(diag, "message_primary", None):
        return str(diag.message_primary)
    return str(err).splitlines()[0].strip()


def _translate(err: psycopg.Error) -> AttendanceError:
    msg = _message(err)
    if isinstance(err, psycopg.errors.InsufficientPrivilege):
        return AttendanceForbiddenError()
    if isinstance(err, psycopg.errors.NoDataFound):
        return AttendanceNotFoundError(msg)
    if isinstance(err, psycopg.errors.UniqueViolation) or "conflict" in msg.lower():
        return AttendanceConflictError(msg)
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
        return AttendanceValidationError(msg)
    raise err


@contextmanager
def _database_errors() -> Generator[None]:
    try:
        yield
    except _CONNECTIVITY_ERRORS as err:
        raise AttendanceUnavailableError() from err
    except psycopg.Error as err:
        raise _translate(err) from err


def _map_session(row: dict[str, Any]) -> ClassSession:
    return ClassSession(
        id=row["id"],
        class_id=row["class_id"],
        scheduled_on=row["scheduled_on"],
        starts_at=row["starts_at"],
        ends_at=row["ends_at"],
        topic=row["topic"],
        status=SessionStatus(row["status"]),
        cancellation_reason=row["cancellation_reason"],
        created_at=row["created_at"],
        updated_at=row["updated_at"],
        counts=AttendanceCounts(
            present=int(row.get("present_count") or 0),
            late=int(row.get("late_count") or 0),
            absent=int(row.get("absent_count") or 0),
            excused=int(row.get("excused_count") or 0),
            active_roster=int(row.get("active_roster") or 0),
        ),
    )


def _status(value: str | None) -> AttendanceStatus | None:
    return AttendanceStatus(value) if value else None


class PostgresAttendanceRepository(AttendanceRepositoryPort):
    def __init__(self, portal_connection_factory: AsyncConnectionFactory) -> None:
        self._connect = portal_connection_factory

    async def _scope(self, cur: psycopg.AsyncCursor[dict[str, Any]], scope: PortalTxScope) -> None:
        await apply_portal_tx_scope(
            cur,
            session_token_hash=scope.session_token_hash,
            account_id=scope.account_id,
            supabase_user_id=scope.supabase_user_id,
        )

    async def _fetch_session(
        self, cur: psycopg.AsyncCursor[dict[str, Any]], session_id: uuid.UUID
    ) -> ClassSession | None:
        await cur.execute(
            f"SELECT {_SESSION_COLUMNS} FROM lms.class_sessions cs "  # noqa: S608
            "LEFT JOIN lms.attendance_records ar ON ar.session_id = cs.id "
            "WHERE cs.id = %(id)s GROUP BY cs.id",
            {"id": session_id},
        )
        row = await cur.fetchone()
        return _map_session(row) if row else None

    async def list_class_sessions(
        self, scope: PortalTxScope, class_id: uuid.UUID
    ) -> SessionListing | None:
        with _database_errors():
            async with (
                self._connect() as conn,
                conn.transaction(),
                conn.cursor(row_factory=dict_row) as cur,
            ):
                await self._scope(cur, scope)
                await cur.execute(
                    "SELECT pc.id, pc.name, pc.status::text AS status "
                    "FROM lms.program_classes pc WHERE pc.id = %(id)s",
                    {"id": class_id},
                )
                program_class = await cur.fetchone()
                if program_class is None:
                    return None
                await cur.execute(
                    f"SELECT {_SESSION_COLUMNS} FROM lms.class_sessions cs "  # noqa: S608
                    "LEFT JOIN lms.attendance_records ar ON ar.session_id = cs.id "
                    "WHERE cs.class_id = %(id)s GROUP BY cs.id "
                    "ORDER BY cs.scheduled_on, cs.starts_at NULLS FIRST, cs.id",
                    {"id": class_id},
                )
                sessions = tuple(_map_session(r) for r in await cur.fetchall())
                return SessionListing(
                    class_id=program_class["id"],
                    class_name=program_class["name"],
                    class_status=program_class["status"],
                    sessions=sessions,
                )

    async def schedule_sessions(
        self,
        scope: PortalTxScope,
        class_id: uuid.UUID,
        dates: list[date],
        starts_at: time | None,
        ends_at: time | None,
        topic: str | None,
    ) -> list[ClassSession]:
        with _database_errors():
            async with (
                self._connect() as conn,
                conn.transaction(),
                conn.cursor(row_factory=dict_row) as cur,
            ):
                await self._scope(cur, scope)
                await cur.execute(
                    "SELECT id FROM lms.schedule_class_sessions("
                    "%(class_id)s, %(dates)s::date[], %(starts_at)s::time, %(ends_at)s::time, "
                    "%(topic)s)",
                    {
                        "class_id": class_id,
                        "dates": dates,
                        "starts_at": starts_at,
                        "ends_at": ends_at,
                        "topic": topic,
                    },
                )
                ids = [r["id"] for r in await cur.fetchall()]
                created: list[ClassSession] = []
                for session_id in ids:
                    session = await self._fetch_session(cur, session_id)
                    if session is not None:
                        created.append(session)
                return sorted(created, key=lambda s: (s.scheduled_on, s.starts_at or time.min))

    async def cancel_session(
        self, scope: PortalTxScope, session_id: uuid.UUID, reason: str
    ) -> ClassSession:
        with _database_errors():
            async with (
                self._connect() as conn,
                conn.transaction(),
                conn.cursor(row_factory=dict_row) as cur,
            ):
                await self._scope(cur, scope)
                await cur.execute(
                    "SELECT id FROM lms.cancel_class_session(%(id)s, %(reason)s)",
                    {"id": session_id, "reason": reason},
                )
                await cur.fetchall()
                session = await self._fetch_session(cur, session_id)
                if session is None:
                    raise AttendanceNotFoundError(f"Session '{session_id}' was not found.")
                return session

    async def get_register(
        self, scope: PortalTxScope, session_id: uuid.UUID
    ) -> SessionRegister | None:
        with _database_errors():
            async with (
                self._connect() as conn,
                conn.transaction(),
                conn.cursor(row_factory=dict_row) as cur,
            ):
                await self._scope(cur, scope)
                session = await self._fetch_session(cur, session_id)
                if session is None:
                    return None
                await cur.execute(
                    "SELECT pc.name, pc.program_id FROM lms.program_classes pc "
                    "WHERE pc.id = %(id)s",
                    {"id": session.class_id},
                )
                program_class = await cur.fetchone()
                await cur.execute(
                    """
                    WITH s AS (
                        SELECT cs.id, cs.class_id, cs.scheduled_on,
                               COALESCE(cs.starts_at, '00:00'::time) AS slot
                        FROM lms.class_sessions cs WHERE cs.id = %(id)s
                    ),
                    prev AS (
                        SELECT cs2.id
                        FROM lms.class_sessions cs2, s
                        WHERE cs2.class_id = s.class_id
                          AND cs2.status = 'held'
                          AND (cs2.scheduled_on, COALESCE(cs2.starts_at, '00:00'::time))
                              < (s.scheduled_on, s.slot)
                        ORDER BY cs2.scheduled_on DESC,
                                 COALESCE(cs2.starts_at, '00:00'::time) DESC
                        LIMIT 1
                    )
                    SELECT e.id AS enrolment_id, e.learner_profile_id,
                           btrim(lp.first_name || ' ' || lp.last_name) AS learner_name,
                           e.status::text AS enrolment_status,
                           ar.status::text AS status, ar.note, ar.recorded_at,
                           pr.status::text AS previous_status
                    FROM s
                    JOIN lms.enrolments e ON e.class_id = s.class_id
                    JOIN lms.learner_profiles lp ON lp.id = e.learner_profile_id
                    LEFT JOIN lms.attendance_records ar
                      ON ar.session_id = s.id AND ar.enrolment_id = e.id
                    LEFT JOIN lms.attendance_records pr
                      ON pr.session_id = (SELECT id FROM prev) AND pr.enrolment_id = e.id
                    WHERE e.status = 'active' OR ar.id IS NOT NULL
                    ORDER BY lp.last_name, lp.first_name, e.id
                    """,
                    {"id": session_id},
                )
                entries = tuple(
                    RegisterEntry(
                        enrolment_id=r["enrolment_id"],
                        learner_profile_id=r["learner_profile_id"],
                        learner_name=r["learner_name"],
                        enrolment_status=r["enrolment_status"],
                        status=_status(r["status"]),
                        note=r["note"],
                        recorded_at=r["recorded_at"],
                        previous_status=_status(r["previous_status"]),
                    )
                    for r in await cur.fetchall()
                )
                return SessionRegister(
                    session=session,
                    class_name=program_class["name"] if program_class else "",
                    program_id=program_class["program_id"] if program_class else session.class_id,
                    entries=entries,
                )

    async def record_attendance(
        self, scope: PortalTxScope, session_id: uuid.UUID, entries: list[AttendanceEntry]
    ) -> int:
        payload = [
            {"enrolment_id": str(e.enrolment_id), "status": e.status.value, "note": e.note}
            for e in entries
        ]
        with _database_errors():
            async with (
                self._connect() as conn,
                conn.transaction(),
                conn.cursor(row_factory=dict_row) as cur,
            ):
                await self._scope(cur, scope)
                await cur.execute(
                    "SELECT lms.record_session_attendance(%(id)s, %(entries)s) AS changed",
                    {"id": session_id, "entries": Jsonb(payload)},
                )
                row = await cur.fetchone()
                return int(row["changed"]) if row else 0

    # ─── teacher portal (lead teacher only, minimal columns) ───────────────

    async def list_teacher_classes(self, scope: PortalTxScope) -> list[TeacherClassSummary]:
        with _database_errors():
            async with (
                self._connect() as conn,
                conn.transaction(),
                conn.cursor(row_factory=dict_row) as cur,
            ):
                await self._scope(cur, scope)
                await cur.execute("SELECT * FROM lms.teacher_classes()")
                return [
                    TeacherClassSummary(
                        class_id=r["class_id"],
                        class_name=r["class_name"],
                        program_id=r["program_id"],
                        program_title=r["program_title"],
                        class_status=r["class_status"],
                        schedule_notes=r["schedule_notes"],
                        starts_on=r["starts_on"],
                        ends_on=r["ends_on"],
                        active_learners=r["active_learners"],
                        next_session_id=r["next_session_id"],
                        next_session_on=r["next_session_on"],
                        next_session_starts_at=r["next_session_starts_at"],
                        registers_to_take=r["registers_to_take"],
                    )
                    for r in await cur.fetchall()
                ]

    async def list_teacher_class_sessions(
        self, scope: PortalTxScope, class_id: uuid.UUID
    ) -> SessionListing:
        with _database_errors():
            async with (
                self._connect() as conn,
                conn.transaction(),
                conn.cursor(row_factory=dict_row) as cur,
            ):
                await self._scope(cur, scope)
                await cur.execute(
                    "SELECT * FROM lms.teacher_class_sessions(%(id)s)", {"id": class_id}
                )
                rows = await cur.fetchall()
                class_name, class_status = "", ""
                if rows:
                    class_name, class_status = rows[0]["class_name"], rows[0]["class_status"]
                else:
                    match = next(
                        (c for c in await self._teacher_classes(cur) if c["class_id"] == class_id),
                        None,
                    )
                    if match is not None:
                        class_name, class_status = match["class_name"], match["class_status"]
                return SessionListing(
                    class_id=class_id,
                    class_name=class_name,
                    class_status=class_status,
                    sessions=tuple(_map_session(r) for r in rows),
                )

    async def _teacher_classes(
        self, cur: psycopg.AsyncCursor[dict[str, Any]]
    ) -> list[dict[str, Any]]:
        await cur.execute(
            "SELECT class_id, class_name, class_status, program_id FROM lms.teacher_classes()"
        )
        return await cur.fetchall()

    async def get_teacher_register(
        self, scope: PortalTxScope, session_id: uuid.UUID
    ) -> SessionRegister:
        with _database_errors():
            async with (
                self._connect() as conn,
                conn.transaction(),
                conn.cursor(row_factory=dict_row) as cur,
            ):
                await self._scope(cur, scope)
                # Raises 42501 unless the caller leads this session's class.
                await cur.execute(
                    "SELECT * FROM lms.teacher_session_register(%(id)s)", {"id": session_id}
                )
                entry_rows = await cur.fetchall()
                # The class_sessions RLS policy already admits the lead teacher.
                await cur.execute(
                    "SELECT class_id FROM lms.class_sessions WHERE id = %(id)s", {"id": session_id}
                )
                found = await cur.fetchone()
                if found is None:
                    raise AttendanceNotFoundError(f"Session '{session_id}' was not found.")
                await cur.execute(
                    "SELECT * FROM lms.teacher_class_sessions(%(id)s) WHERE id = %(sid)s",
                    {"id": found["class_id"], "sid": session_id},
                )
                session_row = await cur.fetchone()
                if session_row is None:
                    raise AttendanceNotFoundError(f"Session '{session_id}' was not found.")
                led_classes = await self._teacher_classes(cur)
                led = next((c for c in led_classes if c["class_id"] == found["class_id"]), None)
                if led is None:
                    raise AttendanceNotFoundError(f"Session '{session_id}' was not found.")
                entries = tuple(
                    RegisterEntry(
                        enrolment_id=r["enrolment_id"],
                        learner_profile_id=r["learner_profile_id"],
                        learner_name=r["learner_name"],
                        enrolment_status=r["enrolment_status"],
                        status=_status(r["status"]),
                        note=r["note"],
                        recorded_at=r["recorded_at"],
                        previous_status=_status(r["previous_status"]),
                    )
                    for r in entry_rows
                )
                return SessionRegister(
                    session=_map_session(session_row),
                    class_name=session_row["class_name"],
                    program_id=led["program_id"],
                    entries=entries,
                )
