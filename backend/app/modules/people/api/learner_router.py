"""Learner portal endpoints (the signed-in child)."""

from __future__ import annotations

from datetime import date, datetime, time
from typing import Annotated, cast

from fastapi import APIRouter, Depends, Request, Response
from pydantic import BaseModel

from app.api.dependencies import get_parent_portal_repository, get_settings
from app.config import Settings
from app.modules.identity.api.router import _resolve_authenticated_session
from app.modules.identity.application.commands import AuthenticatedSessionResult
from app.modules.people.api.parent_router import _errors_as_problem
from app.modules.people.api.router import _authorize_portal_scope
from app.modules.people.application.learner_logins import LearnerLoginRepositoryPort
from app.modules.people.application.parent_portal import ParentPortalRepositoryPort

learner_router = APIRouter(prefix="/learner", tags=["learner-portal"])

LEARNER = "learner:portal:access"


class LearnerClassResponse(BaseModel):
    class_id: str
    class_name: str
    program_title: str
    teacher_name: str | None = None


class LearnerSessionResponse(BaseModel):
    session_id: str
    class_name: str
    on: date
    starts_at: time | None = None
    ends_at: time | None = None
    topic: str | None = None
    live_url: str | None = None
    live_status: str | None = None


class LearnerFeedbackResponse(BaseModel):
    submission_id: str
    assignment_title: str
    status: str
    feedback: str | None = None
    next_step: str | None = None
    reviewed_at: datetime | None = None


class LearnerHomeResponse(BaseModel):
    learner_id: str
    first_name: str
    age_years: int | None = None
    greeting: str
    classes: list[LearnerClassResponse]
    upcoming_sessions: list[LearnerSessionResponse]
    recent_feedback: list[LearnerFeedbackResponse]


@learner_router.get("/home", operation_id="getLearnerHome", summary="The learner's home page")
async def get_learner_home(
    request: Request,
    response: Response,
    settings: Annotated[Settings, Depends(get_settings)],
    current: Annotated[AuthenticatedSessionResult, Depends(_resolve_authenticated_session)],
    repository: Annotated[ParentPortalRepositoryPort, Depends(get_parent_portal_repository)],
) -> LearnerHomeResponse:
    scope = _authorize_portal_scope(
        request, response, settings, current, required_capabilities=(LEARNER,)
    )
    repo = cast(LearnerLoginRepositoryPort, repository)
    with _errors_as_problem("Not found."):
        home = await repo.learner_home(scope)
    return LearnerHomeResponse(
        learner_id=home.learner_id,
        first_name=home.first_name,
        age_years=home.age_years,
        greeting=home.greeting,
        classes=[
            LearnerClassResponse(
                class_id=c.class_id,
                class_name=c.class_name,
                program_title=c.program_title,
                teacher_name=c.teacher_name,
            )
            for c in home.classes
        ],
        upcoming_sessions=[
            LearnerSessionResponse(
                session_id=s.session_id,
                class_name=s.class_name,
                on=s.on,
                starts_at=s.starts_at,
                ends_at=s.ends_at,
                topic=s.topic,
                live_url=s.live_url,
                live_status=s.live_status,
            )
            for s in home.upcoming_sessions
        ],
        recent_feedback=[
            LearnerFeedbackResponse(
                submission_id=f.submission_id,
                assignment_title=f.assignment_title,
                status=f.status,
                feedback=f.feedback,
                next_step=f.next_step,
                reviewed_at=f.reviewed_at,
            )
            for f in home.recent_feedback
        ],
    )
