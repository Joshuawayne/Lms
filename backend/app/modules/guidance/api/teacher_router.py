"""Private teacher reflection endpoints (/api/v1/teacher/reflections).

Only the author can see or change a reflection: other teachers and administrators get "not found",
and reflections never appear in reports. Links to a class, session or learner are allowed only for
classes the teacher leads when writing.
"""

from __future__ import annotations

import uuid
from collections.abc import Generator
from contextlib import contextmanager
from datetime import date, datetime
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, Request, Response, status
from pydantic import BaseModel, Field

from app.api.dependencies import get_reflection_repository, get_settings
from app.api.problem_details import ApiProblem
from app.config import Settings
from app.modules.guidance.application.ports import (
    ReflectionConflictError,
    ReflectionForbiddenError,
    ReflectionNotFoundError,
    ReflectionRepositoryPort,
    ReflectionUnavailableError,
    ReflectionValidationError,
)
from app.modules.guidance.application.use_cases import (
    ArchiveReflectionUseCase,
    ListMyReflectionsUseCase,
    SaveReflectionUseCase,
)
from app.modules.guidance.domain.reflections import (
    PROMPTS,
    Reflection,
    ReflectionDraft,
    ReflectionKind,
)
from app.modules.identity.api.router import _resolve_authenticated_session
from app.modules.identity.application.commands import AuthenticatedSessionResult
from app.modules.people.api.router import _authorize_portal_scope
from app.modules.people.application.ports import PortalTxScope

teacher_reflections_router = APIRouter(prefix="/teacher/reflections", tags=["teacher-portal"])

TEACHER_READ = "teacher:portal:access"
TEACHER_REFLECTIONS_WRITE = "teacher:reflections:write"

Repository = Annotated[ReflectionRepositoryPort, Depends(get_reflection_repository)]
Session = Annotated[AuthenticatedSessionResult, Depends(_resolve_authenticated_session)]
AppSettings = Annotated[Settings, Depends(get_settings)]
KindValue = Literal["session", "learner_support", "general"]


class ReflectionPromptsResponse(BaseModel):
    kind: KindValue
    label: str
    what_worked: str
    what_to_change: str
    notes: str


class ReflectionResponse(BaseModel):
    id: uuid.UUID
    kind: KindValue
    class_id: uuid.UUID | None = None
    class_name: str | None = None
    session_id: uuid.UUID | None = None
    session_on: date | None = None
    session_topic: str | None = None
    enrolment_id: uuid.UUID | None = None
    learner_name: str | None = None
    reflected_on: date
    what_worked: str | None = None
    what_to_change: str | None = None
    notes: str | None = None
    archived: bool
    created_at: datetime
    updated_at: datetime

    @classmethod
    def from_domain(cls, r: Reflection) -> ReflectionResponse:
        return cls(
            id=r.id,
            kind=r.kind.value,
            class_id=r.class_id,
            class_name=r.class_name,
            session_id=r.session_id,
            session_on=r.session_on,
            session_topic=r.session_topic,
            enrolment_id=r.enrolment_id,
            learner_name=r.learner_name,
            reflected_on=r.reflected_on,
            what_worked=r.what_worked,
            what_to_change=r.what_to_change,
            notes=r.notes,
            archived=r.archived_at is not None,
            created_at=r.created_at,
            updated_at=r.updated_at,
        )


class SessionToReflectResponse(BaseModel):
    session_id: uuid.UUID
    class_id: uuid.UUID
    class_name: str
    scheduled_on: date
    topic: str | None = None


class ReflectionListResponse(BaseModel):
    prompts: list[ReflectionPromptsResponse]
    sessions_to_reflect: list[SessionToReflectResponse] = Field(
        description="Recent held sessions you have not reflected on — prompts, never required"
    )
    items: list[ReflectionResponse]


class CreateReflectionRequest(BaseModel):
    kind: KindValue
    class_id: uuid.UUID | None = None
    session_id: uuid.UUID | None = None
    enrolment_id: uuid.UUID | None = None
    what_worked: str | None = Field(default=None, max_length=2000)
    what_to_change: str | None = Field(default=None, max_length=2000)
    notes: str | None = Field(default=None, max_length=4000)


class UpdateReflectionRequest(BaseModel):
    expected_updated_at: datetime
    what_worked: str | None = Field(default=None, max_length=2000)
    what_to_change: str | None = Field(default=None, max_length=2000)
    notes: str | None = Field(default=None, max_length=4000)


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
    except (ReflectionNotFoundError, ReflectionForbiddenError) as err:
        raise ApiProblem(
            status=status.HTTP_404_NOT_FOUND,
            title="Resource Not Found",
            detail="This reflection, class, session or learner is not one of yours.",
        ) from err
    except ReflectionConflictError as err:
        raise ApiProblem(
            status=status.HTTP_409_CONFLICT, title="Conflict", detail=err.message
        ) from err
    except ReflectionValidationError as err:
        raise ApiProblem(
            status=status.HTTP_422_UNPROCESSABLE_CONTENT,
            title="Validation Failed",
            detail=err.message,
        ) from err
    except ReflectionUnavailableError as err:
        raise ApiProblem(
            status=status.HTTP_503_SERVICE_UNAVAILABLE,
            title="Service Unavailable",
            detail=err.message,
            headers={"Retry-After": "5", "Cache-Control": "no-store, private"},
        ) from err


@teacher_reflections_router.get(
    "",
    operation_id="listMyReflections",
    summary="My private reflections, prompts, and recent sessions not yet reflected on",
)
async def list_my_reflections(
    request: Request,
    response: Response,
    settings: AppSettings,
    current: Session,
    repository: Repository,
    class_id: uuid.UUID | None = None,
    enrolment_id: uuid.UUID | None = None,
    include_archived: bool = False,
) -> ReflectionListResponse:
    scope = _scope(request, response, settings, current, TEACHER_READ, write=False)
    response.headers["Cache-Control"] = "no-store, private"
    with _errors_as_problem():
        items, to_reflect = await ListMyReflectionsUseCase(repository).execute(
            scope, class_id, enrolment_id, include_archived
        )
    return ReflectionListResponse(
        prompts=[
            ReflectionPromptsResponse(
                kind=p.kind.value,
                label=p.label,
                what_worked=p.what_worked,
                what_to_change=p.what_to_change,
                notes=p.notes,
            )
            for p in PROMPTS.values()
        ],
        sessions_to_reflect=[
            SessionToReflectResponse(
                session_id=s.session_id,
                class_id=s.class_id,
                class_name=s.class_name,
                scheduled_on=s.scheduled_on,
                topic=s.topic,
            )
            for s in to_reflect
        ],
        items=[ReflectionResponse.from_domain(r) for r in items],
    )


@teacher_reflections_router.post(
    "",
    operation_id="createReflection",
    summary="Write a private reflection",
    status_code=status.HTTP_201_CREATED,
)
async def create_reflection(
    payload: CreateReflectionRequest,
    request: Request,
    response: Response,
    settings: AppSettings,
    current: Session,
    repository: Repository,
) -> ReflectionResponse:
    scope = _scope(request, response, settings, current, TEACHER_REFLECTIONS_WRITE, write=True)
    draft = ReflectionDraft(
        kind=ReflectionKind(payload.kind),
        what_worked=payload.what_worked,
        what_to_change=payload.what_to_change,
        notes=payload.notes,
        class_id=payload.class_id,
        session_id=payload.session_id,
        enrolment_id=payload.enrolment_id,
    )
    with _errors_as_problem():
        saved = await SaveReflectionUseCase(repository).execute(scope, draft)
    return ReflectionResponse.from_domain(saved)


@teacher_reflections_router.put(
    "/{reflection_id}",
    operation_id="updateReflection",
    summary="Edit the text of one of my reflections",
)
async def update_reflection(
    reflection_id: uuid.UUID,
    payload: UpdateReflectionRequest,
    request: Request,
    response: Response,
    settings: AppSettings,
    current: Session,
    repository: Repository,
) -> ReflectionResponse:
    scope = _scope(request, response, settings, current, TEACHER_REFLECTIONS_WRITE, write=True)
    # Links are fixed at creation; the kind here only drives text validation.
    draft = ReflectionDraft(
        kind=ReflectionKind.GENERAL,
        what_worked=payload.what_worked,
        what_to_change=payload.what_to_change,
        notes=payload.notes,
    )
    with _errors_as_problem():
        saved = await SaveReflectionUseCase(repository).execute(
            scope, draft, reflection_id, payload.expected_updated_at
        )
    return ReflectionResponse.from_domain(saved)


@teacher_reflections_router.post(
    "/{reflection_id}/archive",
    operation_id="archiveReflection",
    summary="Archive one of my reflections (kept, hidden from the default list)",
    status_code=status.HTTP_204_NO_CONTENT,
)
async def archive_reflection(
    reflection_id: uuid.UUID,
    request: Request,
    response: Response,
    settings: AppSettings,
    current: Session,
    repository: Repository,
) -> Response:
    scope = _scope(request, response, settings, current, TEACHER_REFLECTIONS_WRITE, write=True)
    with _errors_as_problem():
        await ArchiveReflectionUseCase(repository).execute(scope, reflection_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
