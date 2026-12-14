"""Teacher portal endpoints (/api/v1/teacher): my classes, their sessions and the register.

Requires an active account with an active teacher role; writes also require Origin + CSRF. The
database limits everything to classes the caller leads and returns names only (no contact details,
dates of birth, guardians or support notes). A class or session that is not the caller's is
reported as "not found", so teachers cannot probe which other classes exist.
"""

from __future__ import annotations

import uuid
from collections.abc import Generator
from contextlib import contextmanager
from datetime import date, datetime, time
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, Request, Response, status
from pydantic import BaseModel, Field

from app.api.dependencies import get_attendance_repository, get_settings
from app.api.problem_details import ApiProblem
from app.config import Settings
from app.modules.attendance.api.schemas import (
    ClassSessionResponse,
    RecordAttendanceRequest,
    SessionListResponse,
)
from app.modules.attendance.application.ports import (
    AttendanceConflictError,
    AttendanceForbiddenError,
    AttendanceNotFoundError,
    AttendanceRepositoryPort,
    AttendanceUnavailableError,
    AttendanceValidationError,
)
from app.modules.attendance.application.use_cases import (
    GetTeacherRegisterUseCase,
    ListTeacherClassesUseCase,
    ListTeacherClassSessionsUseCase,
    RecordTeacherAttendanceUseCase,
)
from app.modules.attendance.domain.entities import (
    AttendanceEntry,
    AttendanceStatus,
    RegisterEntry,
    SessionRegister,
    TeacherClassSummary,
)
from app.modules.identity.api.router import _resolve_authenticated_session
from app.modules.identity.application.commands import AuthenticatedSessionResult
from app.modules.people.api.router import _authorize_portal_scope
from app.modules.people.application.ports import PortalTxScope

teacher_router = APIRouter(prefix="/teacher", tags=["teacher-portal"])

TEACHER_READ = "teacher:portal:access"
TEACHER_ATTENDANCE_WRITE = "teacher:attendance:write"

Repository = Annotated[AttendanceRepositoryPort, Depends(get_attendance_repository)]
Session = Annotated[AuthenticatedSessionResult, Depends(_resolve_authenticated_session)]
AppSettings = Annotated[Settings, Depends(get_settings)]

AttendanceStatusValue = Literal["present", "late", "absent", "excused"]


class TeacherClassResponse(BaseModel):
    class_id: uuid.UUID
    class_name: str
    program_title: str
    class_status: str
    schedule_notes: str | None = None
    starts_on: date | None = None
    ends_on: date | None = None
    active_learners: int
    next_session_id: uuid.UUID | None = None
    next_session_on: date | None = None
    next_session_starts_at: time | None = None
    registers_to_take: int = Field(
        description="Past or today's sessions that are still scheduled (no register taken)"
    )

    @classmethod
    def from_domain(cls, entity: TeacherClassSummary) -> TeacherClassResponse:
        return cls(
            class_id=entity.class_id,
            class_name=entity.class_name,
            program_title=entity.program_title,
            class_status=entity.class_status,
            schedule_notes=entity.schedule_notes,
            starts_on=entity.starts_on,
            ends_on=entity.ends_on,
            active_learners=entity.active_learners,
            next_session_id=entity.next_session_id,
            next_session_on=entity.next_session_on,
            next_session_starts_at=entity.next_session_starts_at,
            registers_to_take=entity.registers_to_take,
        )


class TeacherClassListResponse(BaseModel):
    items: list[TeacherClassResponse]


class TeacherRegisterEntryResponse(BaseModel):
    """A register line for teachers: the learner's display name and attendance only."""

    enrolment_id: uuid.UUID
    learner_name: str
    enrolment_status: str
    status: AttendanceStatusValue | None = Field(
        default=None, description="null means not recorded (never treated as absent)"
    )
    note: str | None = None
    recorded_at: datetime | None = None
    recap_suggested: bool

    @classmethod
    def from_domain(cls, entity: RegisterEntry) -> TeacherRegisterEntryResponse:
        return cls(
            enrolment_id=entity.enrolment_id,
            learner_name=entity.learner_name,
            enrolment_status=entity.enrolment_status,
            status=entity.status.value if entity.status else None,
            note=entity.note,
            recorded_at=entity.recorded_at,
            recap_suggested=entity.recap_suggested,
        )


class TeacherRegisterResponse(BaseModel):
    session: ClassSessionResponse
    class_name: str
    entries: list[TeacherRegisterEntryResponse]
    changed: int | None = None

    @classmethod
    def from_domain(
        cls, entity: SessionRegister, changed: int | None = None
    ) -> TeacherRegisterResponse:
        return cls(
            session=ClassSessionResponse.from_domain(entity.session),
            class_name=entity.class_name,
            entries=[TeacherRegisterEntryResponse.from_domain(e) for e in entity.entries],
            changed=changed,
        )


def _scope(
    request: Request,
    response: Response,
    settings: Settings,
    current: AuthenticatedSessionResult,
    capability: str,
    *,
    write: bool,
) -> PortalTxScope:
    return _authorize_portal_scope(
        request,
        response,
        settings,
        current,
        required_capabilities=(capability,),
        require_csrf=write,
    )


@contextmanager
def _errors_as_problem(not_found: str) -> Generator[None]:
    try:
        yield
    except (AttendanceNotFoundError, AttendanceForbiddenError) as err:
        raise ApiProblem(
            status=status.HTTP_404_NOT_FOUND, title="Resource Not Found", detail=not_found
        ) from err
    except AttendanceConflictError as err:
        raise ApiProblem(
            status=status.HTTP_409_CONFLICT, title="Conflict", detail=err.message
        ) from err
    except AttendanceValidationError as err:
        raise ApiProblem(
            status=status.HTTP_422_UNPROCESSABLE_CONTENT,
            title="Validation Failed",
            detail=err.message,
        ) from err
    except AttendanceUnavailableError as err:
        raise ApiProblem(
            status=status.HTTP_503_SERVICE_UNAVAILABLE,
            title="Service Unavailable",
            detail=err.message,
            headers={"Retry-After": "5", "Cache-Control": "no-store, private"},
        ) from err


@teacher_router.get(
    "/classes",
    operation_id="listTeacherClasses",
    summary="Classes the signed-in teacher leads, with registers still to take",
)
async def list_teacher_classes(
    request: Request,
    response: Response,
    settings: AppSettings,
    current: Session,
    repository: Repository,
) -> TeacherClassListResponse:
    scope = _scope(request, response, settings, current, TEACHER_READ, write=False)
    with _errors_as_problem("Your classes could not be found."):
        classes = await ListTeacherClassesUseCase(repository).execute(scope)
    return TeacherClassListResponse(items=[TeacherClassResponse.from_domain(c) for c in classes])


@teacher_router.get(
    "/classes/{class_id}/sessions",
    operation_id="listTeacherClassSessions",
    summary="Sessions of a class the teacher leads, with attendance counts",
)
async def list_teacher_class_sessions(
    class_id: uuid.UUID,
    request: Request,
    response: Response,
    settings: AppSettings,
    current: Session,
    repository: Repository,
) -> SessionListResponse:
    scope = _scope(request, response, settings, current, TEACHER_READ, write=False)
    with _errors_as_problem("This class is not one of your classes."):
        listing = await ListTeacherClassSessionsUseCase(repository).execute(scope, class_id)
    return SessionListResponse.from_domain(listing)


@teacher_router.get(
    "/sessions/{session_id}/attendance",
    operation_id="getTeacherSessionRegister",
    summary="Register for a session of a class the teacher leads",
)
async def get_teacher_register(
    session_id: uuid.UUID,
    request: Request,
    response: Response,
    settings: AppSettings,
    current: Session,
    repository: Repository,
) -> TeacherRegisterResponse:
    scope = _scope(request, response, settings, current, TEACHER_READ, write=False)
    with _errors_as_problem("This session is not in one of your classes."):
        register = await GetTeacherRegisterUseCase(repository).execute(scope, session_id)
    return TeacherRegisterResponse.from_domain(register)


@teacher_router.put(
    "/sessions/{session_id}/attendance",
    operation_id="recordTeacherSessionAttendance",
    summary="Save the register for a session of a class the teacher leads",
)
async def record_teacher_attendance(
    session_id: uuid.UUID,
    payload: RecordAttendanceRequest,
    request: Request,
    response: Response,
    settings: AppSettings,
    current: Session,
    repository: Repository,
) -> TeacherRegisterResponse:
    scope = _scope(request, response, settings, current, TEACHER_ATTENDANCE_WRITE, write=True)
    with _errors_as_problem("This session is not in one of your classes."):
        changed, register = await RecordTeacherAttendanceUseCase(repository).execute(
            scope,
            session_id,
            [
                AttendanceEntry(e.enrolment_id, AttendanceStatus(e.status), e.note)
                for e in payload.entries
            ],
        )
    return TeacherRegisterResponse.from_domain(register, changed=changed)
