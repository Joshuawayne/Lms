"""Administrator endpoints for class sessions and attendance (/api/v1/admin).

Global administrator with AAL2 MFA; writes also require Origin + CSRF. The database functions
re-check authority, and also accept the class's lead teacher so the teacher portal can reuse them.
"""

from __future__ import annotations

import uuid
from collections.abc import Generator
from contextlib import contextmanager
from typing import Annotated

from fastapi import APIRouter, Depends, Request, Response, status

from app.api.dependencies import get_attendance_repository, get_settings
from app.api.problem_details import ApiProblem
from app.config import Settings
from app.modules.attendance.api.schemas import (
    CancelSessionRequest,
    ClassSessionResponse,
    RecordAttendanceRequest,
    ScheduleSessionsRequest,
    ScheduleSessionsResponse,
    SessionListResponse,
    SessionRegisterResponse,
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
    CancelSessionUseCase,
    GetSessionRegisterUseCase,
    ListClassSessionsUseCase,
    RecordAttendanceUseCase,
    ScheduleSessionsInput,
    ScheduleSessionsUseCase,
)
from app.modules.attendance.domain.entities import AttendanceEntry, AttendanceStatus
from app.modules.identity.api.router import _resolve_authenticated_session
from app.modules.identity.application.commands import AuthenticatedSessionResult
from app.modules.people.api.router import _authorize_portal_scope
from app.modules.people.application.ports import PortalTxScope

admin_attendance_router = APIRouter(prefix="/admin", tags=["admin-attendance"])

CLASSES_READ = "admin:classes:read"
ATTENDANCE_WRITE = "admin:attendance:write"
CLASSES_WRITE = "admin:classes:write"

Repository = Annotated[AttendanceRepositoryPort, Depends(get_attendance_repository)]
Session = Annotated[AuthenticatedSessionResult, Depends(_resolve_authenticated_session)]
AppSettings = Annotated[Settings, Depends(get_settings)]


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
def _errors_as_problem() -> Generator[None]:
    try:
        yield
    except AttendanceNotFoundError as err:
        raise ApiProblem(
            status=status.HTTP_404_NOT_FOUND, title="Resource Not Found", detail=err.message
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
    except AttendanceForbiddenError as err:
        raise ApiProblem(
            status=status.HTTP_403_FORBIDDEN, title="Insufficient Permissions", detail=err.message
        ) from err
    except AttendanceUnavailableError as err:
        raise ApiProblem(
            status=status.HTTP_503_SERVICE_UNAVAILABLE,
            title="Service Unavailable",
            detail=err.message,
            headers={"Retry-After": "5", "Cache-Control": "no-store, private"},
        ) from err


@admin_attendance_router.get(
    "/classes/{class_id}/sessions",
    operation_id="listAdminClassSessions",
    summary="List a class's sessions with attendance counts",
)
async def list_class_sessions(
    class_id: uuid.UUID,
    request: Request,
    response: Response,
    settings: AppSettings,
    current: Session,
    repository: Repository,
) -> SessionListResponse:
    scope = _scope(request, response, settings, current, CLASSES_READ, write=False)
    with _errors_as_problem():
        listing = await ListClassSessionsUseCase(repository).execute(scope, class_id)
    return SessionListResponse.from_domain(listing)


@admin_attendance_router.post(
    "/classes/{class_id}/sessions",
    operation_id="scheduleAdminClassSessions",
    summary="Schedule one session or a weekly series (existing slots are skipped)",
    status_code=status.HTTP_201_CREATED,
)
async def schedule_class_sessions(
    class_id: uuid.UUID,
    payload: ScheduleSessionsRequest,
    request: Request,
    response: Response,
    settings: AppSettings,
    current: Session,
    repository: Repository,
) -> ScheduleSessionsResponse:
    scope = _scope(request, response, settings, current, CLASSES_WRITE, write=True)
    with _errors_as_problem():
        result = await ScheduleSessionsUseCase(repository).execute(
            scope,
            ScheduleSessionsInput(
                class_id=class_id,
                first_date=payload.first_date,
                repeat_weekly_until=payload.repeat_weekly_until,
                starts_at=payload.starts_at,
                ends_at=payload.ends_at,
                topic=payload.topic,
            ),
        )
    return ScheduleSessionsResponse(
        requested=result.requested,
        created=len(result.created),
        skipped=result.skipped,
        items=[ClassSessionResponse.from_domain(s) for s in result.created],
    )


@admin_attendance_router.post(
    "/sessions/{session_id}/cancel",
    operation_id="cancelAdminClassSession",
    summary="Cancel a session that has no attendance recorded",
)
async def cancel_class_session(
    session_id: uuid.UUID,
    payload: CancelSessionRequest,
    request: Request,
    response: Response,
    settings: AppSettings,
    current: Session,
    repository: Repository,
) -> ClassSessionResponse:
    scope = _scope(request, response, settings, current, CLASSES_WRITE, write=True)
    with _errors_as_problem():
        session = await CancelSessionUseCase(repository).execute(
            scope, session_id, payload.reason
        )
    return ClassSessionResponse.from_domain(session)


@admin_attendance_router.get(
    "/sessions/{session_id}/attendance",
    operation_id="getAdminSessionRegister",
    summary="Get a session's attendance register",
)
async def get_session_register(
    session_id: uuid.UUID,
    request: Request,
    response: Response,
    settings: AppSettings,
    current: Session,
    repository: Repository,
) -> SessionRegisterResponse:
    scope = _scope(request, response, settings, current, CLASSES_READ, write=False)
    with _errors_as_problem():
        register = await GetSessionRegisterUseCase(repository).execute(scope, session_id)
    return SessionRegisterResponse.from_domain(register)


@admin_attendance_router.put(
    "/sessions/{session_id}/attendance",
    operation_id="recordAdminSessionAttendance",
    summary="Save a session register in one transaction",
)
async def record_session_attendance(
    session_id: uuid.UUID,
    payload: RecordAttendanceRequest,
    request: Request,
    response: Response,
    settings: AppSettings,
    current: Session,
    repository: Repository,
) -> SessionRegisterResponse:
    scope = _scope(request, response, settings, current, ATTENDANCE_WRITE, write=True)
    with _errors_as_problem():
        changed, register = await RecordAttendanceUseCase(repository).execute(
            scope,
            session_id,
            [
                AttendanceEntry(e.enrolment_id, AttendanceStatus(e.status), e.note)
                for e in payload.entries
            ],
        )
    return SessionRegisterResponse.from_domain(register, changed=changed)
