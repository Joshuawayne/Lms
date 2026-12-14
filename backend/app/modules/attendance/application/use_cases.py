"""Use cases for scheduling sessions and recording attendance."""

from __future__ import annotations

import uuid
from dataclasses import dataclass
from datetime import date, time

from app.modules.attendance.application.ports import (
    AttendanceNotFoundError,
    AttendanceRepositoryPort,
    AttendanceValidationError,
)
from app.modules.attendance.domain.entities import (
    MAX_SESSIONS_PER_SCHEDULE,
    AttendanceEntry,
    ClassSession,
    SessionListing,
    SessionRegister,
    TeacherClassSummary,
    weekly_dates,
)
from app.modules.people.application.ports import PortalTxScope

_TOPIC_MAX = 200
_NOTE_MAX = 300
_REASON_MIN, _REASON_MAX = 5, 500


@dataclass(frozen=True)
class ScheduleSessionsInput:
    class_id: uuid.UUID
    first_date: date
    repeat_weekly_until: date | None = None
    starts_at: time | None = None
    ends_at: time | None = None
    topic: str | None = None


@dataclass(frozen=True)
class ScheduleResult:
    requested: int
    created: list[ClassSession]

    @property
    def skipped(self) -> int:
        """Dates that already had a session in the same slot (safe retry)."""
        return self.requested - len(self.created)


class ListClassSessionsUseCase:
    def __init__(self, repository: AttendanceRepositoryPort) -> None:
        self._repository = repository

    async def execute(self, scope: PortalTxScope, class_id: uuid.UUID) -> SessionListing:
        listing = await self._repository.list_class_sessions(scope, class_id)
        if listing is None:
            raise AttendanceNotFoundError(f"Class '{class_id}' was not found.")
        return listing


class ScheduleSessionsUseCase:
    """Schedule one session, or the same weekday every week until an end date."""

    def __init__(self, repository: AttendanceRepositoryPort) -> None:
        self._repository = repository

    async def execute(self, scope: PortalTxScope, data: ScheduleSessionsInput) -> ScheduleResult:
        if data.repeat_weekly_until is not None and data.repeat_weekly_until < data.first_date:
            raise AttendanceValidationError("The repeat end date cannot be before the first date.")
        if data.starts_at and data.ends_at and data.ends_at <= data.starts_at:
            raise AttendanceValidationError("The end time must be after the start time.")
        topic = data.topic.strip() if data.topic else None
        if topic and len(topic) > _TOPIC_MAX:
            raise AttendanceValidationError(f"The topic must be at most {_TOPIC_MAX} characters.")
        dates = weekly_dates(data.first_date, data.repeat_weekly_until)
        if len(dates) > MAX_SESSIONS_PER_SCHEDULE:
            raise AttendanceValidationError(
                f"That would create {len(dates)} sessions; schedule at most "
                f"{MAX_SESSIONS_PER_SCHEDULE} at a time."
            )
        created = await self._repository.schedule_sessions(
            scope, data.class_id, dates, data.starts_at, data.ends_at, topic or None
        )
        return ScheduleResult(requested=len(dates), created=created)


class CancelSessionUseCase:
    def __init__(self, repository: AttendanceRepositoryPort) -> None:
        self._repository = repository

    async def execute(
        self, scope: PortalTxScope, session_id: uuid.UUID, reason: str
    ) -> ClassSession:
        cleaned = reason.strip()
        if not _REASON_MIN <= len(cleaned) <= _REASON_MAX:
            raise AttendanceValidationError(
                f"The cancellation reason must be {_REASON_MIN} to {_REASON_MAX} characters."
            )
        return await self._repository.cancel_session(scope, session_id, cleaned)


class GetSessionRegisterUseCase:
    def __init__(self, repository: AttendanceRepositoryPort) -> None:
        self._repository = repository

    async def execute(self, scope: PortalTxScope, session_id: uuid.UUID) -> SessionRegister:
        register = await self._repository.get_register(scope, session_id)
        if register is None:
            raise AttendanceNotFoundError(f"Session '{session_id}' was not found.")
        return register


class RecordAttendanceUseCase:
    """Save a session register in one transaction and return the refreshed register.

    Learners left out of ``entries`` stay "not recorded"; nothing is assumed for them.
    """

    def __init__(self, repository: AttendanceRepositoryPort) -> None:
        self._repository = repository

    async def execute(
        self, scope: PortalTxScope, session_id: uuid.UUID, entries: list[AttendanceEntry]
    ) -> tuple[int, SessionRegister]:
        if not entries:
            raise AttendanceValidationError("Provide at least one attendance entry.")
        seen: set[uuid.UUID] = set()
        cleaned: list[AttendanceEntry] = []
        for entry in entries:
            if entry.enrolment_id in seen:
                raise AttendanceValidationError(
                    "Each learner can appear only once in a register save."
                )
            seen.add(entry.enrolment_id)
            note = entry.note.strip() if entry.note else None
            if note and len(note) > _NOTE_MAX:
                raise AttendanceValidationError(
                    f"Attendance notes must be at most {_NOTE_MAX} characters."
                )
            cleaned.append(AttendanceEntry(entry.enrolment_id, entry.status, note or None))
        changed = await self._repository.record_attendance(scope, session_id, cleaned)
        return changed, await self._reload(scope, session_id)

    async def _reload(self, scope: PortalTxScope, session_id: uuid.UUID) -> SessionRegister:
        register = await self._repository.get_register(scope, session_id)
        if register is None:
            raise AttendanceNotFoundError(f"Session '{session_id}' was not found.")
        return register


# ─── teacher portal ─────────────────────────────────────────────────────────
# The database decides what a teacher may see (only classes they lead); these use cases add no
# extra filtering so there is one source of truth for that rule.


class ListTeacherClassesUseCase:
    def __init__(self, repository: AttendanceRepositoryPort) -> None:
        self._repository = repository

    async def execute(self, scope: PortalTxScope) -> list[TeacherClassSummary]:
        return await self._repository.list_teacher_classes(scope)


class ListTeacherClassSessionsUseCase:
    def __init__(self, repository: AttendanceRepositoryPort) -> None:
        self._repository = repository

    async def execute(self, scope: PortalTxScope, class_id: uuid.UUID) -> SessionListing:
        return await self._repository.list_teacher_class_sessions(scope, class_id)


class GetTeacherRegisterUseCase:
    def __init__(self, repository: AttendanceRepositoryPort) -> None:
        self._repository = repository

    async def execute(self, scope: PortalTxScope, session_id: uuid.UUID) -> SessionRegister:
        return await self._repository.get_teacher_register(scope, session_id)


class RecordTeacherAttendanceUseCase(RecordAttendanceUseCase):
    """Same validation and write path as administrators; reloads through the teacher read model."""

    async def _reload(self, scope: PortalTxScope, session_id: uuid.UUID) -> SessionRegister:
        return await self._repository.get_teacher_register(scope, session_id)
