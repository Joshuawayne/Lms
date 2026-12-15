"""Teacher growth endpoints (/api/v1/teacher): observations, follow-ups and explainable guidance.

Same rules as the register: active teacher role; writes also need Origin + CSRF; the database
limits everything to classes the caller leads and returns names only. A class, learner or
observation that is not the caller's is reported as "not found".

Every suggestion carries the evidence it rests on (``reason``). Suggestions never change records:
the teacher decides, and closing a next step records their note.
"""

from __future__ import annotations

import uuid
from collections.abc import Generator
from contextlib import contextmanager
from datetime import date, datetime
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, Request, Response, status
from pydantic import BaseModel, Field

from app.api.dependencies import get_observation_repository, get_settings
from app.api.problem_details import ApiProblem
from app.config import Settings
from app.modules.assessments.api.assessment_schemas import ProjectAssessmentResponse
from app.modules.assessments.application.commands.observations import (
    CloseNextStepUseCase,
    RecordObservationUseCase,
)
from app.modules.assessments.application.ports import (
    ObservationConflictError,
    ObservationForbiddenError,
    ObservationNotFoundError,
    ObservationRepositoryPort,
    ObservationUnavailableError,
    ObservationValidationError,
)
from app.modules.assessments.application.queries.growth import (
    ClassGuidanceView,
    GetClassGuidanceUseCase,
    GetLearnerGrowthUseCase,
    LearnerGrowthView,
    ListOpenNextStepsUseCase,
)
from app.modules.assessments.domain.framework import (
    COMPETENCIES,
    PROCESS_GENERAL,
    VALUES,
    FocusArea,
    ObservationDomain,
)
from app.modules.assessments.domain.observations import (
    NextStepStatus,
    Observation,
    ObservationDraft,
)
from app.modules.guidance.domain.rules import LearnerEvidence, Suggestion
from app.modules.identity.api.router import _resolve_authenticated_session
from app.modules.identity.application.commands import AuthenticatedSessionResult
from app.modules.people.api.router import _authorize_portal_scope
from app.modules.people.application.ports import PortalTxScope

teacher_growth_router = APIRouter(prefix="/teacher", tags=["teacher-portal"])

TEACHER_READ = "teacher:portal:access"
TEACHER_OBSERVATIONS_WRITE = "teacher:observations:write"

Repository = Annotated[ObservationRepositoryPort, Depends(get_observation_repository)]
Session = Annotated[AuthenticatedSessionResult, Depends(_resolve_authenticated_session)]
AppSettings = Annotated[Settings, Depends(get_settings)]

DomainValue = Literal["competency", "value", "process"]
AttendanceValue = Literal["present", "late", "absent", "excused"]
SourceValue = Literal["observation", "assessment"]


# ─── schemas ────────────────────────────────────────────────────────────────


class FocusAreaResponse(BaseModel):
    domain: DomainValue
    code: str
    label: str
    look_for: str = Field(
        description="Jjenga Code example of observable behaviour, not a KICD descriptor"
    )

    @classmethod
    def from_domain(cls, area: FocusArea) -> FocusAreaResponse:
        return cls(
            domain=area.domain.value, code=area.code, label=area.label, look_for=area.look_for
        )


class ObservationFrameworkResponse(BaseModel):
    competencies: list[FocusAreaResponse]
    values: list[FocusAreaResponse]
    process: FocusAreaResponse


class SuggestionResponse(BaseModel):
    kind: Literal[
        "follow_up_next_step",
        "recap_after_absence",
        "check_in_attendance",
        "first_observation",
        "observe_again",
    ]
    title: str
    reason: str = Field(description="The recorded evidence behind the suggestion")
    action: str = Field(description="An optional action; the teacher decides")
    item_id: uuid.UUID | None = Field(
        default=None, description="Follow-ups: the observation or assessment holding the step"
    )
    source: SourceValue | None = None

    @classmethod
    def from_domain(cls, s: Suggestion) -> SuggestionResponse:
        return cls(
            kind=s.kind.value,
            title=s.title,
            reason=s.reason,
            action=s.action,
            item_id=s.item_id,
            source=s.source.value if s.source else None,
        )


class AttendanceContextResponse(BaseModel):
    """Attendance as context. not_recorded is uncertainty, never counted as absent."""

    held_sessions: int
    present: int
    late: int
    absent: int
    excused: int
    not_recorded: int

    @classmethod
    def from_domain(cls, e: LearnerEvidence) -> AttendanceContextResponse:
        return cls(
            held_sessions=e.held_sessions,
            present=e.present,
            late=e.late,
            absent=e.absent,
            excused=e.excused,
            not_recorded=e.not_recorded,
        )


class ObservationResponse(BaseModel):
    id: uuid.UUID
    session_id: uuid.UUID | None = None
    observed_on: date
    domain: DomainValue
    focus: str
    focus_label: str
    observation: str
    evidence_note: str | None = None
    feedback_given: str | None = None
    next_step: str | None = None
    next_step_status: Literal["open", "done", "dropped"] | None = None
    follow_up_note: str | None = None
    followed_up_at: datetime | None = None
    recorded_at: datetime
    recorded_by: str | None = None

    @classmethod
    def from_domain(cls, o: Observation) -> ObservationResponse:
        area = o.focus_area
        return cls(
            id=o.id,
            session_id=o.session_id,
            observed_on=o.observed_on,
            domain=o.domain.value,
            focus=o.focus,
            focus_label=area.label if area else o.focus,
            observation=o.observation,
            evidence_note=o.evidence_note,
            feedback_given=o.feedback_given,
            next_step=o.next_step,
            next_step_status=o.next_step_status.value if o.next_step_status else None,
            follow_up_note=o.follow_up_note,
            followed_up_at=o.followed_up_at,
            recorded_at=o.recorded_at,
            recorded_by=o.recorded_by,
        )


class AttendanceMarkResponse(BaseModel):
    session_id: uuid.UUID
    on: date
    topic: str | None = None
    status: AttendanceValue | None = Field(default=None, description="null means not recorded")
    note: str | None = None


class CoverageItemResponse(BaseModel):
    domain: DomainValue
    code: str
    label: str
    observations: int = Field(description="0 means not yet observed — not a low result")
    last_observed_on: date | None = None


class LearnerGrowthResponse(BaseModel):
    enrolment_id: uuid.UUID
    enrolment_status: str
    enrolled_on: date
    learner_name: str
    class_id: uuid.UUID
    class_name: str
    program_title: str
    attendance_summary: AttendanceContextResponse
    attendance: list[AttendanceMarkResponse]
    observations: list[ObservationResponse]
    coverage: list[CoverageItemResponse]
    suggested_focus: FocusAreaResponse | None = None
    suggestions: list[SuggestionResponse]
    assessments: list[ProjectAssessmentResponse] = Field(
        description="Project assessments, newest first; kept apart from competencies and values"
    )

    @classmethod
    def from_view(cls, view: LearnerGrowthView) -> LearnerGrowthResponse:
        g = view.growth
        return cls(
            enrolment_id=g.enrolment_id,
            enrolment_status=g.enrolment_status,
            enrolled_on=g.enrolled_on,
            learner_name=g.learner_name,
            class_id=g.class_id,
            class_name=g.class_name,
            program_title=g.program_title,
            attendance_summary=AttendanceContextResponse.from_domain(view.evidence),
            attendance=[
                AttendanceMarkResponse(
                    session_id=a.session_id,
                    on=a.on,
                    topic=a.topic,
                    status=a.status,  # type: ignore[arg-type]
                    note=a.note,
                )
                for a in g.attendance
            ],
            observations=[ObservationResponse.from_domain(o) for o in g.observations],
            coverage=[
                CoverageItemResponse(
                    domain=c.area.domain.value,
                    code=c.area.code,
                    label=c.area.label,
                    observations=c.observations,
                    last_observed_on=c.last_observed_on,
                )
                for c in view.coverage
            ],
            suggested_focus=(
                FocusAreaResponse.from_domain(view.suggested_focus)
                if view.suggested_focus
                else None
            ),
            suggestions=[SuggestionResponse.from_domain(s) for s in view.suggestions],
            assessments=[ProjectAssessmentResponse.from_domain(a) for a in g.assessments],
        )


class RecordedObservationResponse(BaseModel):
    observation_id: uuid.UUID
    growth: LearnerGrowthResponse


class FocusCandidateResponse(BaseModel):
    enrolment_id: uuid.UUID
    learner_name: str
    reason: str
    suggested_area: FocusAreaResponse | None = None


class OpenNextStepResponse(BaseModel):
    item_id: uuid.UUID
    source: SourceValue
    next_step: str
    agreed_on: date


class ClassLearnerGuidanceResponse(BaseModel):
    enrolment_id: uuid.UUID
    learner_name: str
    attendance: AttendanceContextResponse
    observations_total: int
    last_observed_on: date | None = None
    open_next_steps: list[OpenNextStepResponse]
    suggestions: list[SuggestionResponse]


class ClassGuidanceResponse(BaseModel):
    class_id: uuid.UUID
    class_name: str
    program_title: str
    focus: list[FocusCandidateResponse] = Field(
        description="Who to observe next (fair rotation), each with the reason"
    )
    learners: list[ClassLearnerGuidanceResponse]

    @classmethod
    def from_view(cls, view: ClassGuidanceView) -> ClassGuidanceResponse:
        return cls(
            class_id=view.class_id,
            class_name=view.class_name,
            program_title=view.program_title,
            focus=[
                FocusCandidateResponse(
                    enrolment_id=f.enrolment_id,
                    learner_name=f.learner_name,
                    reason=f.reason,
                    suggested_area=(
                        FocusAreaResponse.from_domain(f.suggested_area)
                        if f.suggested_area
                        else None
                    ),
                )
                for f in view.focus
            ],
            learners=[
                ClassLearnerGuidanceResponse(
                    enrolment_id=lg.evidence.enrolment_id,
                    learner_name=lg.evidence.learner_name,
                    attendance=AttendanceContextResponse.from_domain(lg.evidence),
                    observations_total=lg.evidence.observations_total,
                    last_observed_on=lg.evidence.last_observed_on,
                    open_next_steps=[
                        OpenNextStepResponse(
                            item_id=s.item_id,
                            source=s.source.value,
                            next_step=s.next_step,
                            agreed_on=s.agreed_on,
                        )
                        for s in lg.evidence.open_next_steps
                    ],
                    suggestions=[SuggestionResponse.from_domain(s) for s in lg.suggestions],
                )
                for lg in view.learners
            ],
        )


class TeacherNextStepResponse(BaseModel):
    item_id: uuid.UUID
    source: SourceValue
    enrolment_id: uuid.UUID
    learner_name: str
    class_id: uuid.UUID
    class_name: str
    next_step: str
    agreed_on: date


class TeacherNextStepListResponse(BaseModel):
    items: list[TeacherNextStepResponse]


class RecordObservationRequest(BaseModel):
    session_id: uuid.UUID | None = Field(
        default=None, description="The session it was seen in; the date is taken from the session"
    )
    domain: DomainValue
    focus: str = Field(min_length=1, max_length=60)
    observation: str = Field(min_length=1, max_length=1000, description="What you saw")
    evidence_note: str | None = Field(default=None, max_length=500)
    feedback_given: str | None = Field(default=None, max_length=500)
    next_step: str | None = Field(default=None, max_length=300)


class CloseNextStepRequest(BaseModel):
    status: Literal["done", "dropped"]
    note: str | None = Field(default=None, max_length=300, description="Did it help? (optional)")


# ─── helpers ────────────────────────────────────────────────────────────────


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
    except (ObservationNotFoundError, ObservationForbiddenError) as err:
        raise ApiProblem(
            status=status.HTTP_404_NOT_FOUND, title="Resource Not Found", detail=not_found
        ) from err
    except ObservationConflictError as err:
        raise ApiProblem(
            status=status.HTTP_409_CONFLICT, title="Conflict", detail=err.message
        ) from err
    except ObservationValidationError as err:
        raise ApiProblem(
            status=status.HTTP_422_UNPROCESSABLE_CONTENT,
            title="Validation Failed",
            detail=err.message,
        ) from err
    except ObservationUnavailableError as err:
        raise ApiProblem(
            status=status.HTTP_503_SERVICE_UNAVAILABLE,
            title="Service Unavailable",
            detail=err.message,
            headers={"Retry-After": "5", "Cache-Control": "no-store, private"},
        ) from err


# ─── endpoints ──────────────────────────────────────────────────────────────


@teacher_growth_router.get(
    "/observation-framework",
    operation_id="getObservationFramework",
    summary="The seven competencies, eight values and what to look for in each",
)
async def get_observation_framework(
    request: Request,
    response: Response,
    settings: AppSettings,
    current: Session,
) -> ObservationFrameworkResponse:
    _scope(request, response, settings, current, TEACHER_READ, write=False)
    return ObservationFrameworkResponse(
        competencies=[FocusAreaResponse.from_domain(a) for a in COMPETENCIES],
        values=[FocusAreaResponse.from_domain(a) for a in VALUES],
        process=FocusAreaResponse.from_domain(PROCESS_GENERAL),
    )


@teacher_growth_router.get(
    "/classes/{class_id}/guidance",
    operation_id="getTeacherClassGuidance",
    summary="Who to observe next, and explainable suggestions for each learner",
)
async def get_teacher_class_guidance(
    class_id: uuid.UUID,
    request: Request,
    response: Response,
    settings: AppSettings,
    current: Session,
    repository: Repository,
) -> ClassGuidanceResponse:
    scope = _scope(request, response, settings, current, TEACHER_READ, write=False)
    with _errors_as_problem("This class is not one of your classes."):
        view = await GetClassGuidanceUseCase(repository).execute(scope, class_id)
    return ClassGuidanceResponse.from_view(view)


@teacher_growth_router.get(
    "/next-steps",
    operation_id="listTeacherOpenNextSteps",
    summary="Open next steps across the teacher's classes, oldest first",
)
async def list_teacher_open_next_steps(
    request: Request,
    response: Response,
    settings: AppSettings,
    current: Session,
    repository: Repository,
) -> TeacherNextStepListResponse:
    scope = _scope(request, response, settings, current, TEACHER_READ, write=False)
    with _errors_as_problem("Your next steps could not be found."):
        steps = await ListOpenNextStepsUseCase(repository).execute(scope)
    return TeacherNextStepListResponse(
        items=[
            TeacherNextStepResponse(
                item_id=s.item_id,
                source=s.source.value,
                enrolment_id=s.enrolment_id,
                learner_name=s.learner_name,
                class_id=s.class_id,
                class_name=s.class_name,
                next_step=s.next_step,
                agreed_on=s.agreed_on,
            )
            for s in steps
        ]
    )


@teacher_growth_router.get(
    "/learners/{enrolment_id}/growth",
    operation_id="getTeacherLearnerGrowth",
    summary="A learner's attendance context, observations, coverage and suggestions",
)
async def get_teacher_learner_growth(
    enrolment_id: uuid.UUID,
    request: Request,
    response: Response,
    settings: AppSettings,
    current: Session,
    repository: Repository,
) -> LearnerGrowthResponse:
    scope = _scope(request, response, settings, current, TEACHER_READ, write=False)
    with _errors_as_problem("This learner is not in one of your classes."):
        view = await GetLearnerGrowthUseCase(repository).execute(scope, enrolment_id)
    return LearnerGrowthResponse.from_view(view)


@teacher_growth_router.post(
    "/learners/{enrolment_id}/observations",
    operation_id="recordTeacherObservation",
    summary="Record an observation (and optional next step) for a learner",
    status_code=status.HTTP_201_CREATED,
)
async def record_teacher_observation(
    enrolment_id: uuid.UUID,
    payload: RecordObservationRequest,
    request: Request,
    response: Response,
    settings: AppSettings,
    current: Session,
    repository: Repository,
) -> RecordedObservationResponse:
    scope = _scope(request, response, settings, current, TEACHER_OBSERVATIONS_WRITE, write=True)
    draft = ObservationDraft(
        enrolment_id=enrolment_id,
        session_id=payload.session_id,
        domain=ObservationDomain(payload.domain),
        focus=payload.focus,
        observation=payload.observation,
        evidence_note=payload.evidence_note,
        feedback_given=payload.feedback_given,
        next_step=payload.next_step,
    )
    with _errors_as_problem("This learner is not in one of your classes."):
        observation_id, view = await RecordObservationUseCase(repository).execute(scope, draft)
    return RecordedObservationResponse(
        observation_id=observation_id, growth=LearnerGrowthResponse.from_view(view)
    )


@teacher_growth_router.post(
    "/observations/{observation_id}/next-step",
    operation_id="closeTeacherNextStep",
    summary="Mark an open next step done or dropped, with an optional note",
)
async def close_teacher_next_step(
    observation_id: uuid.UUID,
    payload: CloseNextStepRequest,
    request: Request,
    response: Response,
    settings: AppSettings,
    current: Session,
    repository: Repository,
) -> LearnerGrowthResponse:
    scope = _scope(request, response, settings, current, TEACHER_OBSERVATIONS_WRITE, write=True)
    with _errors_as_problem("This observation is not in one of your classes."):
        view = await CloseNextStepUseCase(repository).execute(
            scope, observation_id, NextStepStatus(payload.status), payload.note
        )
    return LearnerGrowthResponse.from_view(view)
