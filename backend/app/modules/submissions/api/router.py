"""Assignment and submission endpoints (/api/v1/teacher).

A teacher assigns a published activity version to a class they lead, records learners' work
(until learners can submit themselves), reviews each attempt with specific feedback and a next
step, or requests a revision. Earlier attempts are kept. Anything outside the teacher's classes is
reported as not found.
"""

from __future__ import annotations

import uuid
from collections.abc import Generator
from contextlib import contextmanager
from datetime import date, datetime
from typing import Annotated, Any, Literal

from fastapi import APIRouter, Depends, Request, Response, status
from pydantic import BaseModel, Field

from app.api.dependencies import get_settings, get_submission_repository
from app.api.problem_details import ApiProblem
from app.config import Settings
from app.modules.identity.api.router import _resolve_authenticated_session
from app.modules.identity.application.commands import AuthenticatedSessionResult
from app.modules.people.api.router import _authorize_portal_scope
from app.modules.people.application.ports import PortalTxScope
from app.modules.submissions.application.ports import (
    SubmissionConflictError,
    SubmissionForbiddenError,
    SubmissionNotFoundError,
    SubmissionRepositoryPort,
    SubmissionUnavailableError,
    SubmissionValidationError,
)
from app.modules.submissions.application.use_cases import (
    ClassAssignmentsUseCase,
    CloseAssignmentUseCase,
    CreateAssignmentUseCase,
    RecordSubmissionUseCase,
    ReviewBoardUseCase,
    ReviewSubmissionUseCase,
)
from app.modules.submissions.domain.entities import (
    AssignmentDraft,
    ReviewBoard,
    ReviewDecision,
    SubmissionDraft,
    SubmissionStatus,
)

assignments_router = APIRouter(prefix="/teacher", tags=["teacher-assignments"])

TEACHER_READ = "teacher:portal:access"
TEACHER_ASSIGNMENTS_WRITE = "teacher:assignments:write"

Repository = Annotated[SubmissionRepositoryPort, Depends(get_submission_repository)]
Session = Annotated[AuthenticatedSessionResult, Depends(_resolve_authenticated_session)]
AppSettings = Annotated[Settings, Depends(get_settings)]
CategoryValue = Literal[
    "lesson",
    "worksheet",
    "quiz",
    "interactive_video",
    "branching",
    "coding",
    "project",
    "reflection",
]


class AssignmentSummaryResponse(BaseModel):
    id: uuid.UUID
    title: str
    instructions: str | None = None
    due_on: date | None = None
    status: Literal["open", "closed"]
    created_at: datetime
    activity_id: uuid.UUID
    activity_version_id: uuid.UUID
    activity_version: int
    category: CategoryValue
    active_learners: int
    not_started: int
    submitted: int
    reviewed: int
    revision_requested: int


class AssignmentListResponse(BaseModel):
    items: list[AssignmentSummaryResponse]


class AnswerCheckResponse(BaseModel):
    given: Any
    correct: bool | None = Field(description="null when the question has no fixed answer")


class AttemptResponse(BaseModel):
    id: uuid.UUID
    attempt: int
    status: Literal["submitted", "reviewed", "revision_requested"]
    evidence_note: str | None = None
    evidence_url: str | None = None
    answers: dict[str, Any]
    answer_checks: dict[str, AnswerCheckResponse] = Field(
        description="Objective checks for feedback only — never stored as a score"
    )
    submitted_at: datetime
    feedback: str | None = None
    next_step: str | None = None
    reviewed_at: datetime | None = None
    reviewed_by: str | None = None


class LearnerAttemptsResponse(BaseModel):
    enrolment_id: uuid.UUID
    learner_name: str
    progress: Literal["not_started", "submitted", "reviewed", "revision_requested"]
    attempts: list[AttemptResponse]


class BoardBlockResponse(BaseModel):
    id: str
    type: str
    data: dict[str, Any]


class ReviewBoardResponse(BaseModel):
    id: uuid.UUID
    class_id: uuid.UUID
    class_name: str
    title: str
    instructions: str | None = None
    due_on: date | None = None
    status: Literal["open", "closed"]
    created_at: datetime
    activity_id: uuid.UUID
    activity_version_id: uuid.UUID
    activity_version: int
    activity_title: str
    category: CategoryValue
    blocks: list[BoardBlockResponse]
    learners: list[LearnerAttemptsResponse]

    @classmethod
    def from_domain(cls, b: ReviewBoard) -> ReviewBoardResponse:
        return cls(
            id=b.id,
            class_id=b.class_id,
            class_name=b.class_name,
            title=b.title,
            instructions=b.instructions,
            due_on=b.due_on,
            status=b.status.value,
            created_at=b.created_at,
            activity_id=b.activity_id,
            activity_version_id=b.activity_version_id,
            activity_version=b.activity_version,
            activity_title=b.activity_title,
            category=b.category.value,
            blocks=[BoardBlockResponse(id=x.id, type=x.type.value, data=x.data) for x in b.blocks],
            learners=[
                LearnerAttemptsResponse(
                    enrolment_id=la.enrolment_id,
                    learner_name=la.learner_name,
                    progress=la.progress.value,
                    attempts=[
                        AttemptResponse(
                            id=a.id,
                            attempt=a.attempt,
                            status=a.status.value,
                            evidence_note=a.evidence_note,
                            evidence_url=a.evidence_url,
                            answers=a.answers,
                            answer_checks={
                                k: AnswerCheckResponse(**v) for k, v in b.answer_checks(a).items()
                            },
                            submitted_at=a.submitted_at,
                            feedback=a.feedback,
                            next_step=a.next_step,
                            reviewed_at=a.reviewed_at,
                            reviewed_by=a.reviewed_by,
                        )
                        for a in la.attempts
                    ],
                )
                for la in b.learners
            ],
        )


class CreateAssignmentRequest(BaseModel):
    activity_version_id: uuid.UUID
    title: str = Field(max_length=120)
    instructions: str | None = Field(default=None, max_length=2000)
    due_on: date | None = None


class RecordSubmissionRequest(BaseModel):
    evidence_note: str | None = Field(default=None, max_length=2000)
    evidence_url: str | None = Field(default=None, max_length=500)
    answers: dict[str, Any] = Field(default_factory=dict)


class ReviewSubmissionRequest(BaseModel):
    decision: Literal["reviewed", "revision_requested"]
    feedback: str = Field(max_length=2000)
    next_step: str | None = Field(default=None, max_length=300)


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
    except (SubmissionNotFoundError, SubmissionForbiddenError) as err:
        raise ApiProblem(
            status=status.HTTP_404_NOT_FOUND, title="Resource Not Found", detail=not_found
        ) from err
    except SubmissionConflictError as err:
        raise ApiProblem(
            status=status.HTTP_409_CONFLICT, title="Conflict", detail=err.message
        ) from err
    except SubmissionValidationError as err:
        raise ApiProblem(
            status=status.HTTP_422_UNPROCESSABLE_CONTENT,
            title="Validation Failed",
            detail=err.message,
        ) from err
    except SubmissionUnavailableError as err:
        raise ApiProblem(
            status=status.HTTP_503_SERVICE_UNAVAILABLE,
            title="Service Unavailable",
            detail=err.message,
            headers={"Retry-After": "5", "Cache-Control": "no-store, private"},
        ) from err


@assignments_router.get(
    "/classes/{class_id}/assignments",
    operation_id="listClassAssignments",
    summary="Assignments of one of my classes with progress counts",
)
async def list_class_assignments(
    class_id: uuid.UUID,
    request: Request,
    response: Response,
    settings: AppSettings,
    current: Session,
    repository: Repository,
) -> AssignmentListResponse:
    scope = _scope(request, response, settings, current, TEACHER_READ, write=False)
    with _errors_as_problem("This class is not one of your classes."):
        items = await ClassAssignmentsUseCase(repository).execute(scope, class_id)
    return AssignmentListResponse(
        items=[
            AssignmentSummaryResponse(
                id=a.id,
                title=a.title,
                instructions=a.instructions,
                due_on=a.due_on,
                status=a.status.value,
                created_at=a.created_at,
                activity_id=a.activity_id,
                activity_version_id=a.activity_version_id,
                activity_version=a.activity_version,
                category=a.category.value,
                active_learners=a.active_learners,
                not_started=a.not_started,
                submitted=a.submitted,
                reviewed=a.reviewed,
                revision_requested=a.revision_requested,
            )
            for a in items
        ]
    )


@assignments_router.post(
    "/classes/{class_id}/assignments",
    operation_id="createAssignment",
    summary="Assign a published activity version to one of my classes",
    status_code=status.HTTP_201_CREATED,
)
async def create_assignment(
    class_id: uuid.UUID,
    payload: CreateAssignmentRequest,
    request: Request,
    response: Response,
    settings: AppSettings,
    current: Session,
    repository: Repository,
) -> ReviewBoardResponse:
    scope = _scope(request, response, settings, current, TEACHER_ASSIGNMENTS_WRITE, write=True)
    draft = AssignmentDraft(
        class_id, payload.activity_version_id, payload.title, payload.instructions, payload.due_on
    )
    with _errors_as_problem("This class is not one of your classes."):
        board = await CreateAssignmentUseCase(repository).execute(scope, draft, date.today())
    return ReviewBoardResponse.from_domain(board)


@assignments_router.get(
    "/assignments/{assignment_id}",
    operation_id="getAssignmentBoard",
    summary="An assignment, its activity version and every learner's attempts",
)
async def get_assignment_board(
    assignment_id: uuid.UUID,
    request: Request,
    response: Response,
    settings: AppSettings,
    current: Session,
    repository: Repository,
) -> ReviewBoardResponse:
    scope = _scope(request, response, settings, current, TEACHER_READ, write=False)
    with _errors_as_problem("This assignment is not in one of your classes."):
        board = await ReviewBoardUseCase(repository).execute(scope, assignment_id)
    return ReviewBoardResponse.from_domain(board)


@assignments_router.post(
    "/assignments/{assignment_id}/close",
    operation_id="closeAssignment",
    summary="Close an assignment to new submissions",
)
async def close_assignment(
    assignment_id: uuid.UUID,
    request: Request,
    response: Response,
    settings: AppSettings,
    current: Session,
    repository: Repository,
) -> ReviewBoardResponse:
    scope = _scope(request, response, settings, current, TEACHER_ASSIGNMENTS_WRITE, write=True)
    with _errors_as_problem("This assignment is not in one of your classes."):
        board = await CloseAssignmentUseCase(repository).execute(scope, assignment_id)
    return ReviewBoardResponse.from_domain(board)


@assignments_router.post(
    "/assignments/{assignment_id}/learners/{enrolment_id}/submissions",
    operation_id="recordSubmission",
    summary="Record a learner's work for an assignment (teacher on the learner's behalf)",
    status_code=status.HTTP_201_CREATED,
)
async def record_submission(
    assignment_id: uuid.UUID,
    enrolment_id: uuid.UUID,
    payload: RecordSubmissionRequest,
    request: Request,
    response: Response,
    settings: AppSettings,
    current: Session,
    repository: Repository,
) -> ReviewBoardResponse:
    scope = _scope(request, response, settings, current, TEACHER_ASSIGNMENTS_WRITE, write=True)
    draft = SubmissionDraft(payload.evidence_note, payload.evidence_url, payload.answers)
    with _errors_as_problem("This assignment is not in one of your classes."):
        board = await RecordSubmissionUseCase(repository).execute(
            scope, assignment_id, enrolment_id, draft
        )
    return ReviewBoardResponse.from_domain(board)


@assignments_router.post(
    "/submissions/{submission_id}/review",
    operation_id="reviewSubmission",
    summary="Give feedback and a next step, or request a revision",
)
async def review_submission(
    submission_id: uuid.UUID,
    payload: ReviewSubmissionRequest,
    request: Request,
    response: Response,
    settings: AppSettings,
    current: Session,
    repository: Repository,
) -> ReviewBoardResponse:
    scope = _scope(request, response, settings, current, TEACHER_ASSIGNMENTS_WRITE, write=True)
    decision = ReviewDecision(
        SubmissionStatus(payload.decision), payload.feedback, payload.next_step
    )
    with _errors_as_problem("This submission is not in one of your classes."):
        board = await ReviewSubmissionUseCase(repository).execute(scope, submission_id, decision)
    return ReviewBoardResponse.from_domain(board)
