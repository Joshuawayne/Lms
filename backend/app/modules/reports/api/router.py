"""Learner report endpoints.

Teachers (/api/v1/teacher): assemble a draft from records, edit, refresh, submit — only for classes
they lead (others are "not found"). Administrators (/api/v1/admin/reports): review submitted reports
and release or return them. Nothing is released automatically, and released reports never change.
"""

from __future__ import annotations

import uuid
from collections.abc import Generator
from contextlib import contextmanager
from datetime import date
from typing import Annotated

from fastapi import APIRouter, Depends, Request, Response, status

from app.api.dependencies import get_observation_repository, get_report_repository, get_settings
from app.api.problem_details import ApiProblem
from app.config import Settings
from app.modules.assessments.application.ports import (
    ObservationError,
    ObservationForbiddenError,
    ObservationNotFoundError,
    ObservationRepositoryPort,
    ObservationUnavailableError,
)
from app.modules.identity.api.router import _resolve_authenticated_session
from app.modules.identity.application.commands import AuthenticatedSessionResult
from app.modules.people.api.router import _authorize_portal_scope
from app.modules.people.application.ports import PortalTxScope
from app.modules.reports.api.schemas import (
    ClassReportOverviewResponse,
    ClassReportRowResponse,
    CreateReportRequest,
    LearnerReportResponse,
    RefreshReportRequest,
    ReportSummaryListResponse,
    ReportSummaryResponse,
    ReviewReportRequest,
    SaveSectionsRequest,
    StatusValue,
    SubmitReportRequest,
)
from app.modules.reports.application.ports import (
    ReportConflictError,
    ReportForbiddenError,
    ReportNotFoundError,
    ReportRepositoryPort,
    ReportUnavailableError,
    ReportValidationError,
)
from app.modules.reports.application.use_cases import (
    ClassReportOverviewUseCase,
    CreateReportDraftUseCase,
    GetReportUseCase,
    ListReportsForReviewUseCase,
    RefreshReportDraftUseCase,
    ReviewReportUseCase,
    SaveReportSectionsUseCase,
    SubmitReportUseCase,
)
from app.modules.reports.domain.assembly import ReportAudience
from app.modules.reports.domain.entities import ReportStatus

teacher_reports_router = APIRouter(prefix="/teacher", tags=["teacher-portal"])
admin_reports_router = APIRouter(prefix="/admin/reports", tags=["admin-reports"])

TEACHER_READ = "teacher:portal:access"
TEACHER_REPORTS_WRITE = "teacher:reports:write"
ADMIN_REPORTS = "admin:reports:review"

Reports = Annotated[ReportRepositoryPort, Depends(get_report_repository)]
Evidence = Annotated[ObservationRepositoryPort, Depends(get_observation_repository)]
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
    scope = _authorize_portal_scope(
        request,
        response,
        settings,
        current,
        required_capabilities=(capability,),
        require_csrf=write,
    )
    response.headers["Cache-Control"] = "no-store, private"
    return scope


@contextmanager
def _errors_as_problem(not_found: str) -> Generator[None]:
    try:
        yield
    except (
        ReportNotFoundError,
        ReportForbiddenError,
        ObservationNotFoundError,
        ObservationForbiddenError,
    ) as err:
        raise ApiProblem(
            status=status.HTTP_404_NOT_FOUND, title="Resource Not Found", detail=not_found
        ) from err
    except ReportConflictError as err:
        raise ApiProblem(
            status=status.HTTP_409_CONFLICT, title="Conflict", detail=err.message
        ) from err
    except ReportValidationError as err:
        raise ApiProblem(
            status=status.HTTP_422_UNPROCESSABLE_CONTENT,
            title="Validation Failed",
            detail=err.message,
        ) from err
    except (ReportUnavailableError, ObservationUnavailableError, ObservationError) as err:
        raise ApiProblem(
            status=status.HTTP_503_SERVICE_UNAVAILABLE,
            title="Service Unavailable",
            detail="Reports are temporarily unavailable. Please try again shortly.",
            headers={"Retry-After": "5", "Cache-Control": "no-store, private"},
        ) from err


# ─── teacher ────────────────────────────────────────────────────────────────


@teacher_reports_router.get(
    "/classes/{class_id}/reports",
    operation_id="getTeacherClassReports",
    summary="Report status for each learner in one of my classes",
)
async def get_teacher_class_reports(
    class_id: uuid.UUID,
    request: Request,
    response: Response,
    settings: AppSettings,
    current: Session,
    reports: Reports,
) -> ClassReportOverviewResponse:
    scope = _scope(request, response, settings, current, TEACHER_READ, write=False)
    with _errors_as_problem("This class is not one of your classes."):
        rows = await ClassReportOverviewUseCase(reports).execute(scope, class_id)
    return ClassReportOverviewResponse(items=[ClassReportRowResponse.from_domain(r) for r in rows])


@teacher_reports_router.post(
    "/learners/{enrolment_id}/reports",
    operation_id="createTeacherReportDraft",
    summary="Assemble a report draft from the learner's records",
    status_code=status.HTTP_201_CREATED,
)
async def create_teacher_report_draft(
    enrolment_id: uuid.UUID,
    payload: CreateReportRequest,
    request: Request,
    response: Response,
    settings: AppSettings,
    current: Session,
    reports: Reports,
    evidence: Evidence,
) -> LearnerReportResponse:
    scope = _scope(request, response, settings, current, TEACHER_REPORTS_WRITE, write=True)
    with _errors_as_problem("This learner is not in one of your classes."):
        report = await CreateReportDraftUseCase(reports, evidence).execute(
            scope,
            enrolment_id,
            ReportAudience(payload.audience),
            payload.period_start,
            payload.period_end,
            date.today(),
        )
    return LearnerReportResponse.from_domain(report)


@teacher_reports_router.get(
    "/reports/{report_id}",
    operation_id="getTeacherReport",
    summary="One report, with its sections and how many records it was built from",
)
async def get_teacher_report(
    report_id: uuid.UUID,
    request: Request,
    response: Response,
    settings: AppSettings,
    current: Session,
    reports: Reports,
) -> LearnerReportResponse:
    scope = _scope(request, response, settings, current, TEACHER_READ, write=False)
    with _errors_as_problem("This report is not for one of your classes."):
        report = await GetReportUseCase(reports).execute(scope, report_id)
    return LearnerReportResponse.from_domain(report)


@teacher_reports_router.put(
    "/reports/{report_id}/sections",
    operation_id="saveTeacherReportSections",
    summary="Save edited report sections",
)
async def save_teacher_report_sections(
    report_id: uuid.UUID,
    payload: SaveSectionsRequest,
    request: Request,
    response: Response,
    settings: AppSettings,
    current: Session,
    reports: Reports,
) -> LearnerReportResponse:
    scope = _scope(request, response, settings, current, TEACHER_REPORTS_WRITE, write=True)
    with _errors_as_problem("This report is not for one of your classes."):
        report = await SaveReportSectionsUseCase(reports).execute(
            scope,
            report_id,
            payload.expected_updated_at,
            [(s.key, s.body) for s in payload.sections],
        )
    return LearnerReportResponse.from_domain(report)


@teacher_reports_router.post(
    "/reports/{report_id}/refresh",
    operation_id="refreshTeacherReport",
    summary="Re-assemble a draft from current records (keeps your comment)",
)
async def refresh_teacher_report(
    report_id: uuid.UUID,
    payload: RefreshReportRequest,
    request: Request,
    response: Response,
    settings: AppSettings,
    current: Session,
    reports: Reports,
    evidence: Evidence,
) -> LearnerReportResponse:
    scope = _scope(request, response, settings, current, TEACHER_REPORTS_WRITE, write=True)
    with _errors_as_problem("This report is not for one of your classes."):
        report = await RefreshReportDraftUseCase(reports, evidence).execute(
            scope,
            report_id,
            payload.expected_updated_at,
            payload.period_start,
            payload.period_end,
            date.today(),
        )
    return LearnerReportResponse.from_domain(report)


@teacher_reports_router.post(
    "/reports/{report_id}/submit",
    operation_id="submitTeacherReport",
    summary="Submit a report for administrator review",
)
async def submit_teacher_report(
    report_id: uuid.UUID,
    payload: SubmitReportRequest,
    request: Request,
    response: Response,
    settings: AppSettings,
    current: Session,
    reports: Reports,
) -> LearnerReportResponse:
    scope = _scope(request, response, settings, current, TEACHER_REPORTS_WRITE, write=True)
    with _errors_as_problem("This report is not for one of your classes."):
        report = await SubmitReportUseCase(reports).execute(
            scope, report_id, payload.expected_updated_at
        )
    return LearnerReportResponse.from_domain(report)


# ─── administrator ──────────────────────────────────────────────────────────


@admin_reports_router.get(
    "",
    operation_id="listAdminReports",
    summary="Reports by status (default: waiting for review)",
)
async def list_admin_reports(
    request: Request,
    response: Response,
    settings: AppSettings,
    current: Session,
    reports: Reports,
    status_filter: StatusValue = "submitted",
) -> ReportSummaryListResponse:
    scope = _scope(request, response, settings, current, ADMIN_REPORTS, write=False)
    with _errors_as_problem("Reports could not be found."):
        items = await ListReportsForReviewUseCase(reports).execute(
            scope, ReportStatus(status_filter)
        )
    return ReportSummaryListResponse(items=[ReportSummaryResponse.from_domain(r) for r in items])


@admin_reports_router.get(
    "/{report_id}",
    operation_id="getAdminReport",
    summary="One report for review",
)
async def get_admin_report(
    report_id: uuid.UUID,
    request: Request,
    response: Response,
    settings: AppSettings,
    current: Session,
    reports: Reports,
) -> LearnerReportResponse:
    scope = _scope(request, response, settings, current, ADMIN_REPORTS, write=False)
    with _errors_as_problem("This report was not found."):
        report = await GetReportUseCase(reports).execute(scope, report_id)
    return LearnerReportResponse.from_domain(report)


@admin_reports_router.post(
    "/{report_id}/review",
    operation_id="reviewAdminReport",
    summary="Release a submitted report, or return it to the teacher with a note",
)
async def review_admin_report(
    report_id: uuid.UUID,
    payload: ReviewReportRequest,
    request: Request,
    response: Response,
    settings: AppSettings,
    current: Session,
    reports: Reports,
) -> LearnerReportResponse:
    scope = _scope(request, response, settings, current, ADMIN_REPORTS, write=True)
    with _errors_as_problem("This report was not found."):
        report = await ReviewReportUseCase(reports).execute(
            scope, report_id, payload.decision, payload.note
        )
    return LearnerReportResponse.from_domain(report)
