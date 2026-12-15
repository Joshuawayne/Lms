"""Teacher rubric and project assessment endpoints (/api/v1/teacher).

Rubrics are shared across teachers and versioned: publishing "based on" a rubric creates its next
version and never changes the old one. Assessments are limited to classes the caller leads (others
are reported as not found) and judge each criterion on its own — there is no total or grade.
"""

from __future__ import annotations

import uuid
from typing import Literal

from fastapi import APIRouter, Request, Response, status
from pydantic import BaseModel, Field

from app.modules.assessments.api.assessment_schemas import (
    RUBRIC_LEVELS,
    AssessmentSummaryListResponse,
    AssessmentSummaryResponse,
    ProjectAssessmentResponse,
    PublishRubricRequest,
    RecordAssessmentRequest,
    RubricListResponse,
    RubricResponse,
)
from app.modules.assessments.api.teacher_router import (
    TEACHER_READ,
    AppSettings,
    LearnerGrowthResponse,
    Repository,
    Session,
    _errors_as_problem,
    _scope,
)
from app.modules.assessments.application.commands.projects import (
    CloseAssessmentNextStepUseCase,
    PublishRubricUseCase,
    RecordAssessmentUseCase,
)
from app.modules.assessments.application.queries.projects import (
    GetAssessmentUseCase,
    GetRubricUseCase,
    ListRecentAssessmentsUseCase,
    ListRubricsUseCase,
)
from app.modules.assessments.domain.observations import NextStepStatus
from app.modules.assessments.domain.projects import (
    AssessmentDraft,
    CriterionDraft,
    RatingDraft,
    RubricDraft,
    RubricLevel,
)

teacher_assessments_router = APIRouter(prefix="/teacher", tags=["teacher-portal"])

TEACHER_ASSESSMENTS_WRITE = "teacher:assessments:write"


class RecordedAssessmentResponse(BaseModel):
    assessment_id: uuid.UUID
    growth: LearnerGrowthResponse


class CloseAssessmentStepRequest(BaseModel):
    status: Literal["done", "dropped"]
    note: str | None = Field(default=None, max_length=300)


@teacher_assessments_router.get(
    "/rubrics",
    operation_id="listTeacherRubrics",
    summary="Rubrics to assess with: the latest version of each, or every version",
)
async def list_teacher_rubrics(
    request: Request,
    response: Response,
    settings: AppSettings,
    current: Session,
    repository: Repository,
    include_history: bool = False,
) -> RubricListResponse:
    scope = _scope(request, response, settings, current, TEACHER_READ, write=False)
    with _errors_as_problem("Rubrics could not be found."):
        rubrics = await ListRubricsUseCase(repository).execute(scope, include_history)
    return RubricListResponse(
        levels=RUBRIC_LEVELS, items=[RubricResponse.from_domain(r) for r in rubrics]
    )


@teacher_assessments_router.get(
    "/rubrics/{rubric_id}",
    operation_id="getTeacherRubric",
    summary="One rubric version with its criteria",
)
async def get_teacher_rubric(
    rubric_id: uuid.UUID,
    request: Request,
    response: Response,
    settings: AppSettings,
    current: Session,
    repository: Repository,
) -> RubricResponse:
    scope = _scope(request, response, settings, current, TEACHER_READ, write=False)
    with _errors_as_problem("This rubric was not found."):
        rubric = await GetRubricUseCase(repository).execute(scope, rubric_id)
    return RubricResponse.from_domain(rubric)


@teacher_assessments_router.post(
    "/rubrics",
    operation_id="publishTeacherRubric",
    summary="Publish a rubric, or the next version of an existing one",
    status_code=status.HTTP_201_CREATED,
)
async def publish_teacher_rubric(
    payload: PublishRubricRequest,
    request: Request,
    response: Response,
    settings: AppSettings,
    current: Session,
    repository: Repository,
) -> RubricResponse:
    scope = _scope(request, response, settings, current, TEACHER_ASSESSMENTS_WRITE, write=True)
    draft = RubricDraft(
        title=payload.title,
        description=payload.description,
        criteria=tuple(CriterionDraft(c.label, c.look_for) for c in payload.criteria),
        based_on=payload.based_on_rubric_id,
    )
    with _errors_as_problem("The rubric to base this version on was not found."):
        rubric = await PublishRubricUseCase(repository).execute(scope, draft)
    return RubricResponse.from_domain(rubric)


@teacher_assessments_router.get(
    "/assessments",
    operation_id="listTeacherRecentAssessments",
    summary="Recent project assessments across the teacher's classes",
)
async def list_teacher_recent_assessments(
    request: Request,
    response: Response,
    settings: AppSettings,
    current: Session,
    repository: Repository,
) -> AssessmentSummaryListResponse:
    scope = _scope(request, response, settings, current, TEACHER_READ, write=False)
    with _errors_as_problem("Assessments could not be found."):
        items = await ListRecentAssessmentsUseCase(repository).execute(scope)
    return AssessmentSummaryListResponse(
        items=[AssessmentSummaryResponse.from_domain(s) for s in items]
    )


@teacher_assessments_router.get(
    "/assessments/{assessment_id}",
    operation_id="getTeacherAssessment",
    summary="One project assessment with every criterion of its rubric version",
)
async def get_teacher_assessment(
    assessment_id: uuid.UUID,
    request: Request,
    response: Response,
    settings: AppSettings,
    current: Session,
    repository: Repository,
) -> ProjectAssessmentResponse:
    scope = _scope(request, response, settings, current, TEACHER_READ, write=False)
    with _errors_as_problem("This assessment is not in one of your classes."):
        assessment = await GetAssessmentUseCase(repository).execute(scope, assessment_id)
    return ProjectAssessmentResponse.from_domain(assessment)


@teacher_assessments_router.post(
    "/learners/{enrolment_id}/assessments",
    operation_id="recordTeacherAssessment",
    summary="Assess a learner's project against a rubric version",
    status_code=status.HTTP_201_CREATED,
)
async def record_teacher_assessment(
    enrolment_id: uuid.UUID,
    payload: RecordAssessmentRequest,
    request: Request,
    response: Response,
    settings: AppSettings,
    current: Session,
    repository: Repository,
) -> RecordedAssessmentResponse:
    scope = _scope(request, response, settings, current, TEACHER_ASSESSMENTS_WRITE, write=True)
    draft = AssessmentDraft(
        enrolment_id=enrolment_id,
        rubric_id=payload.rubric_id,
        session_id=payload.session_id,
        project_title=payload.project_title,
        ratings=tuple(
            RatingDraft(r.criterion_id, RubricLevel(r.level), r.comment) for r in payload.ratings
        ),
        group_project=payload.group_project,
        contribution=payload.contribution,
        overall_feedback=payload.overall_feedback,
        evidence_note=payload.evidence_note,
        next_step=payload.next_step,
    )
    with _errors_as_problem("This learner is not in one of your classes."):
        assessment_id, view = await RecordAssessmentUseCase(repository).execute(scope, draft)
    return RecordedAssessmentResponse(
        assessment_id=assessment_id, growth=LearnerGrowthResponse.from_view(view)
    )


@teacher_assessments_router.post(
    "/assessments/{assessment_id}/next-step",
    operation_id="closeTeacherAssessmentNextStep",
    summary="Mark an assessment's next step done or dropped, with an optional note",
)
async def close_teacher_assessment_next_step(
    assessment_id: uuid.UUID,
    payload: CloseAssessmentStepRequest,
    request: Request,
    response: Response,
    settings: AppSettings,
    current: Session,
    repository: Repository,
) -> LearnerGrowthResponse:
    scope = _scope(request, response, settings, current, TEACHER_ASSESSMENTS_WRITE, write=True)
    with _errors_as_problem("This assessment is not in one of your classes."):
        view = await CloseAssessmentNextStepUseCase(repository).execute(
            scope, assessment_id, NextStepStatus(payload.status), payload.note
        )
    return LearnerGrowthResponse.from_view(view)
