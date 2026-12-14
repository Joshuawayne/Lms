"""Administrator endpoints for classes and enrolments (/api/v1/admin).

Every route requires an active global administrator with AAL2 MFA; state-changing routes also
require Origin + CSRF. Responses are private (no-store). The database re-checks the administrator
inside every write, so a bypass of these checks still cannot change data.
"""

from __future__ import annotations

import uuid
from collections.abc import Generator
from contextlib import contextmanager
from typing import Annotated

from fastapi import APIRouter, Depends, Query, Request, Response, status

from app.api.dependencies import get_class_enrolment_repository, get_settings
from app.api.problem_details import ApiProblem
from app.config import Settings
from app.modules.identity.api.router import _resolve_authenticated_session
from app.modules.identity.application.commands import AuthenticatedSessionResult
from app.modules.people.api.router import _authorize_portal_scope
from app.modules.people.application.ports import PortalTxScope
from app.modules.programs.api.admin_enrolment_schemas import (
    CreateProgramClassRequest,
    EnrolApplicationRequest,
    EnrolmentListResponse,
    EnrolmentResponse,
    ProgramClassDetailResponse,
    ProgramClassListResponse,
    ProgramClassResponse,
    TeacherOptionListResponse,
    TeacherOptionResponse,
    UpdateProgramClassRequest,
    WithdrawEnrolmentRequest,
)
from app.modules.programs.application.enrolment_ports import (
    ClassEnrolmentRepositoryPort,
    CreateClassInput,
    EnrolApplicationInput,
    UpdateClassInput,
)
from app.modules.programs.application.enrolment_use_cases import (
    CreateClassUseCase,
    EnrolApplicationUseCase,
    GetClassDetailUseCase,
    ListEligibleTeachersUseCase,
    ListEnrolmentsUseCase,
    ListProgramClassesUseCase,
    UpdateClassUseCase,
    WithdrawEnrolmentUseCase,
)
from app.modules.programs.application.errors import (
    CapacityReachedError,
    ClassEnrolmentConflictError,
    ClassEnrolmentNotFoundError,
    ClassEnrolmentValidationError,
    ForbiddenClassEnrolmentError,
    ProgramServiceUnavailableError,
)
from app.modules.programs.domain.enrolment import ClassStatus

admin_classes_router = APIRouter(prefix="/admin", tags=["admin-classes-enrolments"])

CLASSES_READ = "admin:classes:read"
CLASSES_WRITE = "admin:classes:write"
ENROLMENTS_WRITE = "admin:enrolments:write"

# Title the admin screen looks for to ask for an override reason and retry.
CAPACITY_REACHED_TITLE = "Capacity Reached"

Repository = Annotated[ClassEnrolmentRepositoryPort, Depends(get_class_enrolment_repository)]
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
    except ClassEnrolmentNotFoundError as err:
        raise ApiProblem(
            status=status.HTTP_404_NOT_FOUND, title="Resource Not Found", detail=err.message
        ) from err
    except CapacityReachedError as err:
        raise ApiProblem(
            status=status.HTTP_409_CONFLICT, title=CAPACITY_REACHED_TITLE, detail=err.message
        ) from err
    except ClassEnrolmentConflictError as err:
        raise ApiProblem(
            status=status.HTTP_409_CONFLICT, title="Conflict", detail=err.message
        ) from err
    except ClassEnrolmentValidationError as err:
        raise ApiProblem(
            status=status.HTTP_422_UNPROCESSABLE_CONTENT,
            title="Validation Failed",
            detail=err.message,
        ) from err
    except ForbiddenClassEnrolmentError as err:
        raise ApiProblem(
            status=status.HTTP_403_FORBIDDEN, title="Insufficient Permissions", detail=err.message
        ) from err
    except ProgramServiceUnavailableError as err:
        raise ApiProblem(
            status=status.HTTP_503_SERVICE_UNAVAILABLE,
            title="Service Unavailable",
            detail=err.message,
            headers={"Retry-After": "5", "Cache-Control": "no-store, private"},
        ) from err


@admin_classes_router.get(
    "/programs/{program_id}/classes",
    operation_id="listAdminProgramClasses",
    summary="List a program's classes with class and program capacity",
)
async def list_program_classes(
    program_id: uuid.UUID,
    request: Request,
    response: Response,
    settings: AppSettings,
    current: Session,
    repository: Repository,
) -> ProgramClassListResponse:
    scope = _scope(request, response, settings, current, CLASSES_READ, write=False)
    with _errors_as_problem():
        listing = await ListProgramClassesUseCase(repository).execute(scope, program_id)
    return ProgramClassListResponse.from_domain(listing)


@admin_classes_router.post(
    "/programs/{program_id}/classes",
    operation_id="createAdminProgramClass",
    summary="Create a class under a program",
    status_code=status.HTTP_201_CREATED,
)
async def create_program_class(
    program_id: uuid.UUID,
    payload: CreateProgramClassRequest,
    request: Request,
    response: Response,
    settings: AppSettings,
    current: Session,
    repository: Repository,
) -> ProgramClassResponse:
    scope = _scope(request, response, settings, current, CLASSES_WRITE, write=True)
    with _errors_as_problem():
        created = await CreateClassUseCase(repository).execute(
            scope,
            CreateClassInput(
                program_id=program_id,
                name=payload.name,
                schedule_notes=payload.schedule_notes,
                starts_on=payload.starts_on,
                ends_on=payload.ends_on,
                capacity=payload.capacity,
                lead_teacher_account_id=payload.lead_teacher_account_id,
            ),
        )
    return ProgramClassResponse.from_domain(created)


@admin_classes_router.get(
    "/classes/{class_id}",
    operation_id="getAdminProgramClass",
    summary="Get a class with its roster",
)
async def get_program_class(
    class_id: uuid.UUID,
    request: Request,
    response: Response,
    settings: AppSettings,
    current: Session,
    repository: Repository,
) -> ProgramClassDetailResponse:
    scope = _scope(request, response, settings, current, CLASSES_READ, write=False)
    with _errors_as_problem():
        detail = await GetClassDetailUseCase(repository).execute(scope, class_id)
    return ProgramClassDetailResponse.from_domain(detail)


@admin_classes_router.put(
    "/classes/{class_id}",
    operation_id="updateAdminProgramClass",
    summary="Replace a class's details and status (optimistic locking)",
)
async def update_program_class(
    class_id: uuid.UUID,
    payload: UpdateProgramClassRequest,
    request: Request,
    response: Response,
    settings: AppSettings,
    current: Session,
    repository: Repository,
) -> ProgramClassResponse:
    scope = _scope(request, response, settings, current, CLASSES_WRITE, write=True)
    with _errors_as_problem():
        updated = await UpdateClassUseCase(repository).execute(
            scope,
            UpdateClassInput(
                class_id=class_id,
                expected_updated_at=payload.expected_updated_at,
                name=payload.name,
                schedule_notes=payload.schedule_notes,
                starts_on=payload.starts_on,
                ends_on=payload.ends_on,
                capacity=payload.capacity,
                lead_teacher_account_id=payload.lead_teacher_account_id,
                status=ClassStatus(payload.status),
            ),
        )
    return ProgramClassResponse.from_domain(updated)


@admin_classes_router.get(
    "/teachers",
    operation_id="listAdminEligibleTeachers",
    summary="List active teacher accounts that can lead a class",
)
async def list_eligible_teachers(
    request: Request,
    response: Response,
    settings: AppSettings,
    current: Session,
    repository: Repository,
    program_id: Annotated[
        uuid.UUID | None,
        Query(description="Include teachers scoped to this program as well as global teachers"),
    ] = None,
) -> TeacherOptionListResponse:
    scope = _scope(request, response, settings, current, CLASSES_READ, write=False)
    with _errors_as_problem():
        teachers = await ListEligibleTeachersUseCase(repository).execute(scope, program_id)
    return TeacherOptionListResponse(items=[TeacherOptionResponse.from_domain(t) for t in teachers])


@admin_classes_router.get(
    "/enrolments",
    operation_id="listAdminEnrolments",
    summary="List enrolments for an application, learner or class",
)
async def list_enrolments(
    request: Request,
    response: Response,
    settings: AppSettings,
    current: Session,
    repository: Repository,
    application_id: uuid.UUID | None = None,
    learner_profile_id: uuid.UUID | None = None,
    class_id: uuid.UUID | None = None,
) -> EnrolmentListResponse:
    scope = _scope(request, response, settings, current, CLASSES_READ, write=False)
    with _errors_as_problem():
        items = await ListEnrolmentsUseCase(repository).execute(
            scope,
            application_id=application_id,
            learner_profile_id=learner_profile_id,
            class_id=class_id,
        )
    return EnrolmentListResponse(items=[EnrolmentResponse.from_domain(e) for e in items])


@admin_classes_router.post(
    "/applications/{application_id}/enrolment",
    operation_id="enrolAdminApplicationInClass",
    summary="Enrol the learner from an approved application into a class",
    responses={409: {"description": "Capacity reached (send a reason) or placement conflict"}},
)
async def enrol_application_in_class(
    application_id: uuid.UUID,
    payload: EnrolApplicationRequest,
    request: Request,
    response: Response,
    settings: AppSettings,
    current: Session,
    repository: Repository,
) -> EnrolmentResponse:
    scope = _scope(request, response, settings, current, ENROLMENTS_WRITE, write=True)
    with _errors_as_problem():
        enrolment = await EnrolApplicationUseCase(repository).execute(
            scope,
            EnrolApplicationInput(
                application_id=application_id,
                class_id=payload.class_id,
                notes=payload.notes,
                capacity_override_reason=payload.capacity_override_reason,
            ),
        )
    return EnrolmentResponse.from_domain(enrolment)


@admin_classes_router.post(
    "/enrolments/{enrolment_id}/withdraw",
    operation_id="withdrawAdminEnrolment",
    summary="Withdraw a learner from a class, keeping the record and its history",
)
async def withdraw_enrolment(
    enrolment_id: uuid.UUID,
    payload: WithdrawEnrolmentRequest,
    request: Request,
    response: Response,
    settings: AppSettings,
    current: Session,
    repository: Repository,
) -> EnrolmentResponse:
    scope = _scope(request, response, settings, current, ENROLMENTS_WRITE, write=True)
    with _errors_as_problem():
        enrolment = await WithdrawEnrolmentUseCase(repository).execute(
            scope, enrolment_id, payload.reason
        )
    return EnrolmentResponse.from_domain(enrolment)
