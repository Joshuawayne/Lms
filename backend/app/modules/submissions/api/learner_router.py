"""Learner portal: the child's own assignments, work, feedback, goals and portfolio.

Every route needs an active learner session (``learner:portal:access``); the database scopes
everything to the learner's own active enrolments.
"""

from __future__ import annotations

import uuid
from collections.abc import Generator
from contextlib import contextmanager
from datetime import date, datetime
from typing import Annotated, Any, Literal, cast

from fastapi import APIRouter, Depends, Request, Response, status
from pydantic import BaseModel, Field

from app.api.dependencies import get_settings, get_submission_repository
from app.api.problem_details import ApiProblem
from app.config import Settings
from app.modules.identity.api.cookies import is_shared_device
from app.modules.identity.api.router import _resolve_authenticated_session
from app.modules.identity.application.commands import AuthenticatedSessionResult
from app.modules.people.api.router import _authorize_portal_scope
from app.modules.people.application.ports import PortalTxScope
from app.modules.submissions.application.learner import (
    CheckAnswersUseCase,
    LearnerAssignmentUseCase,
    LearnerWorkRepositoryPort,
    LogEventsUseCase,
    SaveDraftUseCase,
    SubmitWorkUseCase,
)
from app.modules.submissions.application.ports import (
    SubmissionConflictError,
    SubmissionForbiddenError,
    SubmissionNotFoundError,
    SubmissionRepositoryPort,
    SubmissionUnavailableError,
    SubmissionValidationError,
)

learner_work_router = APIRouter(prefix="/learner", tags=["learner-portal"])

LEARNER = "learner:portal:access"
AppSettings = Annotated[Settings, Depends(get_settings)]
Session = Annotated[AuthenticatedSessionResult, Depends(_resolve_authenticated_session)]
Repository = Annotated[SubmissionRepositoryPort, Depends(get_submission_repository)]


def _repo(repository: SubmissionRepositoryPort) -> LearnerWorkRepositoryPort:
    return cast(LearnerWorkRepositoryPort, repository)


def _scope(
    request: Request,
    response: Response,
    settings: Settings,
    current: AuthenticatedSessionResult,
    *,
    write: bool = False,
) -> PortalTxScope:
    return _authorize_portal_scope(
        request, response, settings, current, required_capabilities=(LEARNER,), require_csrf=write
    )


@contextmanager
def _errors(not_found: str = "Not found.") -> Generator[None]:
    try:
        yield
    except (SubmissionNotFoundError, SubmissionForbiddenError) as err:
        raise ApiProblem(status=404, title="Resource Not Found", detail=not_found) from err
    except SubmissionConflictError as err:
        raise ApiProblem(
            status=409, title="Conflict", detail=err.message.replace("Submission conflict: ", "")
        ) from err
    except SubmissionValidationError as err:
        raise ApiProblem(status=422, title="Validation Failed", detail=err.message) from err
    except SubmissionUnavailableError as err:
        raise ApiProblem(
            status=503,
            title="Service Unavailable",
            detail=err.message,
            headers={"Retry-After": "5", "Cache-Control": "no-store, private"},
        ) from err


# ─── assignments ────────────────────────────────────────────────────────────

AssignmentState = Literal["to_do", "in_progress", "waiting", "improve", "done", "closed"]


class LearnerAssignmentSummaryResponse(BaseModel):
    assignment_id: str
    title: str
    class_name: str
    category: str
    is_lesson: bool
    due_on: date | None = None
    state: AssignmentState
    latest_attempt: int | None = None


class LearnerAssignmentListResponse(BaseModel):
    items: list[LearnerAssignmentSummaryResponse]


class LearnerAttemptResponse(BaseModel):
    submission_id: str
    attempt: int
    status: Literal["submitted", "reviewed", "revision_requested"]
    answers: dict[str, Any] = {}
    evidence_note: str | None = None
    evidence_url: str | None = None
    submitted_at: datetime | None = None
    feedback: str | None = None
    next_step: str | None = None
    reviewed_at: datetime | None = None


class LearnerDraftResponse(BaseModel):
    answers: dict[str, Any] = {}
    evidence_note: str | None = None
    evidence_url: str | None = None
    updated_at: datetime | None = None


class LearnerBlockResponse(BaseModel):
    id: str
    type: str
    data: dict[str, Any]


class LearnerAssignmentResponse(BaseModel):
    assignment_id: str
    title: str
    instructions: str | None = None
    class_name: str
    due_on: date | None = None
    status: Literal["open", "closed"]
    category: str
    activity_title: str
    blocks: list[LearnerBlockResponse]
    draft: LearnerDraftResponse | None = None
    attempts: list[LearnerAttemptResponse]
    can_submit: bool


class WorkRequest(BaseModel):
    answers: dict[str, str | None] = Field(default_factory=dict, max_length=60)
    evidence_note: str | None = Field(default=None, max_length=2000)
    evidence_url: str | None = Field(default=None, max_length=500)


class DraftSavedResponse(BaseModel):
    saved_at: datetime


class SubmittedResponse(BaseModel):
    submission_id: str


class CheckRequest(BaseModel):
    answers: dict[str, str | None] = Field(default_factory=dict, max_length=60)
    elapsed_ms: dict[str, int] | None = Field(default=None, max_length=60)


class CheckResult(BaseModel):
    correct: bool
    feedback: str | None = None


class CheckResponse(BaseModel):
    results: dict[str, CheckResult]


class EventIn(BaseModel):
    event_type: Literal["activity_opened", "answer_changed", "hint_opened", "feedback_viewed"]
    assignment_id: uuid.UUID | None = None
    block_id: str | None = Field(default=None, max_length=40)
    elapsed_ms: int | None = Field(default=None, ge=0, le=86_400_000)


class EventsRequest(BaseModel):
    events: list[EventIn] = Field(max_length=50)


class EventsResponse(BaseModel):
    recorded: int


@learner_work_router.get(
    "/assignments", operation_id="listLearnerAssignments", summary="My lessons and activities"
)
async def list_learner_assignments(
    request: Request,
    response: Response,
    settings: AppSettings,
    current: Session,
    repository: Repository,
) -> LearnerAssignmentListResponse:
    scope = _scope(request, response, settings, current)
    with _errors():
        items = await _repo(repository).learner_assignments(scope)
    return LearnerAssignmentListResponse(
        items=[
            LearnerAssignmentSummaryResponse(
                assignment_id=a.assignment_id,
                title=a.title,
                class_name=a.class_name,
                category=a.category,
                is_lesson=a.is_lesson,
                due_on=a.due_on,
                state=a.state,  # type: ignore[arg-type]
                latest_attempt=a.latest_attempt,
            )
            for a in items
        ]
    )


@learner_work_router.get(
    "/assignments/{assignment_id}",
    operation_id="getLearnerAssignment",
    summary="One assignment to work on (no answer keys)",
)
async def get_learner_assignment(
    assignment_id: uuid.UUID,
    request: Request,
    response: Response,
    settings: AppSettings,
    current: Session,
    repository: Repository,
) -> LearnerAssignmentResponse:
    scope = _scope(request, response, settings, current)
    with _errors("Assignment not found."):
        doc = await LearnerAssignmentUseCase(_repo(repository)).execute(scope, assignment_id)
    return LearnerAssignmentResponse.model_validate(
        {**doc, "assignment_id": str(doc["assignment_id"])}
    )


@learner_work_router.put(
    "/assignments/{assignment_id}/draft",
    operation_id="saveLearnerDraft",
    summary="Autosave my work in progress",
)
async def save_learner_draft(
    assignment_id: uuid.UUID,
    payload: WorkRequest,
    request: Request,
    response: Response,
    settings: AppSettings,
    current: Session,
    repository: Repository,
) -> DraftSavedResponse:
    scope = _scope(request, response, settings, current, write=True)
    with _errors("Assignment not found."):
        at = await SaveDraftUseCase(_repo(repository)).execute(
            scope, assignment_id, dict(payload.answers), payload.evidence_note, payload.evidence_url
        )
    return DraftSavedResponse(saved_at=at)


@learner_work_router.post(
    "/assignments/{assignment_id}/submissions",
    operation_id="submitLearnerWork",
    summary="Hand in my work",
    status_code=status.HTTP_201_CREATED,
)
async def submit_learner_work(
    assignment_id: uuid.UUID,
    payload: WorkRequest,
    request: Request,
    response: Response,
    settings: AppSettings,
    current: Session,
    repository: Repository,
) -> SubmittedResponse:
    scope = _scope(request, response, settings, current, write=True)
    with _errors("Assignment not found."):
        sid = await SubmitWorkUseCase(_repo(repository)).execute(
            scope,
            assignment_id,
            dict(payload.answers),
            payload.evidence_note,
            payload.evidence_url,
            is_shared_device(request),
        )
    return SubmittedResponse(submission_id=str(sid))


@learner_work_router.post(
    "/assignments/{assignment_id}/check",
    operation_id="checkLearnerAnswers",
    summary="Check my choice answers (for learning; never a score)",
)
async def check_learner_answers(
    assignment_id: uuid.UUID,
    payload: CheckRequest,
    request: Request,
    response: Response,
    settings: AppSettings,
    current: Session,
    repository: Repository,
) -> CheckResponse:
    scope = _scope(request, response, settings, current, write=True)
    with _errors("Assignment not found."):
        results = await CheckAnswersUseCase(_repo(repository)).execute(
            scope,
            assignment_id,
            dict(payload.answers),
            payload.elapsed_ms,
            is_shared_device(request),
        )
    return CheckResponse(results={k: CheckResult(**v) for k, v in results.items()})


@learner_work_router.post(
    "/events", operation_id="logLearnerEvents", summary="Record learning events from my session"
)
async def log_learner_events(
    payload: EventsRequest,
    request: Request,
    response: Response,
    settings: AppSettings,
    current: Session,
    repository: Repository,
) -> EventsResponse:
    scope = _scope(request, response, settings, current, write=True)
    with _errors("Assignment not found."):
        n = await LogEventsUseCase(_repo(repository)).execute(
            scope,
            [e.model_dump(mode="json") for e in payload.events],
            is_shared_device(request),
        )
    return EventsResponse(recorded=n)


# ─── feedback ───────────────────────────────────────────────────────────────


class LearnerFeedbackEntry(BaseModel):
    submission_id: str
    assignment_id: str
    assignment_title: str
    class_name: str
    attempt: int
    status: Literal["reviewed", "revision_requested"]
    feedback: str | None = None
    next_step: str | None = None
    reviewed_at: datetime | None = None


class LearnerFeedbackListResponse(BaseModel):
    items: list[LearnerFeedbackEntry]


@learner_work_router.get(
    "/feedback", operation_id="listLearnerFeedback", summary="Everything my teachers said"
)
async def list_learner_feedback(
    request: Request,
    response: Response,
    settings: AppSettings,
    current: Session,
    repository: Repository,
) -> LearnerFeedbackListResponse:
    scope = _scope(request, response, settings, current)
    with _errors():
        items = await _repo(repository).learner_feedback(scope)
    return LearnerFeedbackListResponse.model_validate({"items": items})


# ─── goals ──────────────────────────────────────────────────────────────────


class LearnerGoalItem(BaseModel):
    goal_id: str
    text: str
    status: Literal["open", "done"]
    created_at: datetime
    done_at: datetime | None = None


class TeacherNextStep(BaseModel):
    assignment_title: str
    next_step: str
    reviewed_at: datetime | None = None


class LearnerGoalsResponse(BaseModel):
    mine: list[LearnerGoalItem]
    from_teacher: list[TeacherNextStep]


class AddGoalRequest(BaseModel):
    text: str = Field(min_length=3, max_length=200)


class GoalStatusRequest(BaseModel):
    status: Literal["open", "done", "dropped"]


@learner_work_router.get(
    "/goals", operation_id="getLearnerGoals", summary="My goals and next steps"
)
async def get_learner_goals(
    request: Request,
    response: Response,
    settings: AppSettings,
    current: Session,
    repository: Repository,
) -> LearnerGoalsResponse:
    scope = _scope(request, response, settings, current)
    with _errors():
        doc = await _repo(repository).learner_goals(scope)
    return LearnerGoalsResponse.model_validate(doc)


@learner_work_router.post(
    "/goals", operation_id="addLearnerGoal", summary="Set myself a goal", status_code=201
)
async def add_learner_goal(
    payload: AddGoalRequest,
    request: Request,
    response: Response,
    settings: AppSettings,
    current: Session,
    repository: Repository,
) -> LearnerGoalsResponse:
    scope = _scope(request, response, settings, current, write=True)
    with _errors():
        await _repo(repository).add_learner_goal(scope, payload.text.strip())
        doc = await _repo(repository).learner_goals(scope)
    return LearnerGoalsResponse.model_validate(doc)


@learner_work_router.post(
    "/goals/{goal_id}/status",
    operation_id="setLearnerGoalStatus",
    summary="Finish or remove a goal",
)
async def set_learner_goal_status(
    goal_id: uuid.UUID,
    payload: GoalStatusRequest,
    request: Request,
    response: Response,
    settings: AppSettings,
    current: Session,
    repository: Repository,
) -> LearnerGoalsResponse:
    scope = _scope(request, response, settings, current, write=True)
    with _errors("Goal not found."):
        await _repo(repository).set_learner_goal_status(scope, goal_id, payload.status)
        doc = await _repo(repository).learner_goals(scope)
    return LearnerGoalsResponse.model_validate(doc)


# ─── portfolio ──────────────────────────────────────────────────────────────


class PortfolioItem(BaseModel):
    submission_id: str
    assignment_title: str
    category: str
    class_name: str
    evidence_note: str | None = None
    evidence_url: str | None = None
    feedback: str | None = None
    reviewed_at: datetime | None = None
    problem: str | None = None
    for_whom: str | None = None
    what_i_built: str | None = None
    what_i_changed: str | None = None
    featured: bool
    story_updated_at: datetime | None = None


class PortfolioResponse(BaseModel):
    items: list[PortfolioItem]


class PortfolioStoryRequest(BaseModel):
    problem: str | None = Field(default=None, max_length=500)
    for_whom: str | None = Field(default=None, max_length=300)
    what_i_built: str | None = Field(default=None, max_length=1000)
    what_i_changed: str | None = Field(default=None, max_length=1000)
    featured: bool = True


@learner_work_router.get(
    "/portfolio", operation_id="getLearnerPortfolio", summary="My finished work and its story"
)
async def get_learner_portfolio(
    request: Request,
    response: Response,
    settings: AppSettings,
    current: Session,
    repository: Repository,
) -> PortfolioResponse:
    scope = _scope(request, response, settings, current)
    with _errors():
        items = await _repo(repository).learner_portfolio(scope)
    return PortfolioResponse.model_validate({"items": items})


@learner_work_router.put(
    "/portfolio/{submission_id}",
    operation_id="saveLearnerPortfolioStory",
    summary="Tell the story of a finished piece",
)
async def save_learner_portfolio_story(
    submission_id: uuid.UUID,
    payload: PortfolioStoryRequest,
    request: Request,
    response: Response,
    settings: AppSettings,
    current: Session,
    repository: Repository,
) -> PortfolioResponse:
    scope = _scope(request, response, settings, current, write=True)
    with _errors("That work is not in your portfolio."):
        await _repo(repository).save_portfolio_story(scope, submission_id, payload.model_dump())
        items = await _repo(repository).learner_portfolio(scope)
    return PortfolioResponse.model_validate({"items": items})
