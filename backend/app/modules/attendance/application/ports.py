"""Repository contract and errors for sessions and attendance (runs as ``lms_portal``)."""

from __future__ import annotations

import uuid
from datetime import date, time
from typing import Protocol

from app.modules.attendance.domain.entities import (
    AttendanceEntry,
    ClassSession,
    SessionListing,
    SessionRegister,
    TeacherClassSummary,
)
from app.modules.people.application.ports import PortalTxScope


class AttendanceError(Exception):
    def __init__(self, message: str) -> None:
        super().__init__(message)
        self.message = message


class AttendanceNotFoundError(AttendanceError):
    """The class or session does not exist for this caller."""


class AttendanceValidationError(AttendanceError):
    """The request breaks a scheduling or attendance rule (422)."""


class AttendanceConflictError(AttendanceError):
    """The request conflicts with current state (409)."""


class AttendanceForbiddenError(AttendanceError):
    """The database refused the caller (403)."""

    def __init__(
        self, message: str = "Administrator or lead-teacher authority is required."
    ) -> None:
        super().__init__(message)


class AttendanceUnavailableError(AttendanceError):
    def __init__(self) -> None:
        super().__init__("Attendance data is temporarily unavailable. Please try again shortly.")


class AttendanceRepositoryPort(Protocol):
    async def list_class_sessions(
        self, scope: PortalTxScope, class_id: uuid.UUID
    ) -> SessionListing | None: ...

    async def schedule_sessions(
        self,
        scope: PortalTxScope,
        class_id: uuid.UUID,
        dates: list[date],
        starts_at: time | None,
        ends_at: time | None,
        topic: str | None,
    ) -> list[ClassSession]: ...

    async def cancel_session(
        self, scope: PortalTxScope, session_id: uuid.UUID, reason: str
    ) -> ClassSession: ...

    async def get_register(
        self, scope: PortalTxScope, session_id: uuid.UUID
    ) -> SessionRegister | None: ...

    async def record_attendance(
        self, scope: PortalTxScope, session_id: uuid.UUID, entries: list[AttendanceEntry]
    ) -> int: ...

    # Teacher portal: scoped to classes the caller leads. A class or session that is not theirs
    # raises AttendanceForbiddenError, which the teacher API reports as "not found".

    async def list_teacher_classes(self, scope: PortalTxScope) -> list[TeacherClassSummary]: ...

    async def list_teacher_class_sessions(
        self, scope: PortalTxScope, class_id: uuid.UUID
    ) -> SessionListing: ...

    async def get_teacher_register(
        self, scope: PortalTxScope, session_id: uuid.UUID
    ) -> SessionRegister: ...
