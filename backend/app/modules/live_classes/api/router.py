"""Live class endpoints (/api/v1/teacher/live-classes).

The lead teacher adds a meeting link to a scheduled session, starts it on the day (which opens the
room), and ends it with an optional recording link. Attendance is still taken in the register.
BigBlueButton rooms are reserved for when a server is configured.
"""

from __future__ import annotations

import uuid
from collections.abc import Generator
from contextlib import contextmanager
from datetime import date, datetime, time
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, Request, Response, status
from pydantic import BaseModel, Field

from app.api.dependencies import get_live_class_repository, get_settings
from app.api.problem_details import ApiProblem
from app.config import Settings
from app.modules.identity.api.router import _resolve_authenticated_session
from app.modules.identity.application.commands import AuthenticatedSessionResult
from app.modules.live_classes.application.ports import (
    LiveClassConflictError,
    LiveClassForbiddenError,
    LiveClassNotFoundError,
    LiveClassRepositoryPort,
    LiveClassUnavailableError,
    LiveClassValidationError,
)
from app.modules.live_classes.application.use_cases import (
    EndRoomUseCase,
    ListLiveClassesUseCase,
    OpenRoomUseCase,
    SetRoomUseCase,
)
from app.modules.live_classes.domain.rooms import LiveClassSession, RoomDraft, RoomProvider
from app.modules.people.api.router import _authorize_portal_scope
from app.modules.people.application.ports import PortalTxScope

live_classes_router = APIRouter(prefix="/teacher/live-classes", tags=["teacher-live-classes"])

TEACHER_READ = "teacher:portal:access"
TEACHER_LIVE_WRITE = "teacher:live-classes:write"

Repository = Annotated[LiveClassRepositoryPort, Depends(get_live_class_repository)]
Session = Annotated[AuthenticatedSessionResult, Depends(_resolve_authenticated_session)]
AppSettings = Annotated[Settings, Depends(get_settings)]


class LiveRoomResponse(BaseModel):
    id: uuid.UUID
    provider: Literal["external_link", "bigbluebutton"]
    join_url: str
    notes: str | None = None
    status: Literal["ready", "open", "ended"]
    opened_at: datetime | None = None
    ended_at: datetime | None = None
    recording_url: str | None = None


class LiveClassSessionResponse(BaseModel):
    session_id: uuid.UUID
    class_id: uuid.UUID
    class_name: str
    scheduled_on: date
    starts_at: time | None = None
    ends_at: time | None = None
    topic: str | None = None
    session_status: str
    room: LiveRoomResponse | None = None

    @classmethod
    def from_domain(cls, s: LiveClassSession) -> LiveClassSessionResponse:
        r = s.room
        return cls(
            session_id=s.session_id,
            class_id=s.class_id,
            class_name=s.class_name,
            scheduled_on=s.scheduled_on,
            starts_at=s.starts_at,
            ends_at=s.ends_at,
            topic=s.topic,
            session_status=s.session_status,
            room=(
                LiveRoomResponse(
                    id=r.id,
                    provider=r.provider.value,
                    join_url=r.join_url,
                    notes=r.notes,
                    status=r.status.value,
                    opened_at=r.opened_at,
                    ended_at=r.ended_at,
                    recording_url=r.recording_url,
                )
                if r
                else None
            ),
        )


class LiveClassListResponse(BaseModel):
    bigbluebutton_configured: bool
    items: list[LiveClassSessionResponse]


class SetRoomRequest(BaseModel):
    provider: Literal["external_link", "bigbluebutton"] = "external_link"
    join_url: str = Field(max_length=500)
    notes: str | None = Field(default=None, max_length=500)


class EndRoomRequest(BaseModel):
    recording_url: str | None = Field(default=None, max_length=500)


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
    except (LiveClassNotFoundError, LiveClassForbiddenError) as err:
        raise ApiProblem(
            status=status.HTTP_404_NOT_FOUND,
            title="Resource Not Found",
            detail="This session is not in one of your classes.",
        ) from err
    except LiveClassConflictError as err:
        raise ApiProblem(
            status=status.HTTP_409_CONFLICT, title="Conflict", detail=err.message
        ) from err
    except LiveClassValidationError as err:
        raise ApiProblem(
            status=status.HTTP_422_UNPROCESSABLE_CONTENT,
            title="Validation Failed",
            detail=err.message,
        ) from err
    except LiveClassUnavailableError as err:
        raise ApiProblem(
            status=status.HTTP_503_SERVICE_UNAVAILABLE,
            title="Service Unavailable",
            detail=err.message,
            headers={"Retry-After": "5", "Cache-Control": "no-store, private"},
        ) from err


# No BigBlueButton server is configured; the adapter will flip this.
BBB_CONFIGURED = False


@live_classes_router.get(
    "",
    operation_id="listTeacherLiveClasses",
    summary="Sessions of my classes with their live rooms",
)
async def list_teacher_live_classes(
    request: Request,
    response: Response,
    settings: AppSettings,
    current: Session,
    repository: Repository,
    start: date | None = None,
    end: date | None = None,
) -> LiveClassListResponse:
    scope = _scope(request, response, settings, current, TEACHER_READ, write=False)
    with _errors_as_problem():
        items = await ListLiveClassesUseCase(repository).execute(scope, date.today(), start, end)
    return LiveClassListResponse(
        bigbluebutton_configured=BBB_CONFIGURED,
        items=[LiveClassSessionResponse.from_domain(s) for s in items],
    )


@live_classes_router.put(
    "/{session_id}/room",
    operation_id="setTeacherLiveRoom",
    summary="Add or change the meeting link for a session",
)
async def set_teacher_live_room(
    session_id: uuid.UUID,
    payload: SetRoomRequest,
    request: Request,
    response: Response,
    settings: AppSettings,
    current: Session,
    repository: Repository,
) -> LiveClassSessionResponse:
    scope = _scope(request, response, settings, current, TEACHER_LIVE_WRITE, write=True)
    draft = RoomDraft(RoomProvider(payload.provider), payload.join_url, payload.notes)
    with _errors_as_problem():
        s = await SetRoomUseCase(repository, BBB_CONFIGURED).execute(
            scope, session_id, draft, date.today()
        )
    return LiveClassSessionResponse.from_domain(s)


@live_classes_router.post(
    "/{session_id}/open", operation_id="openTeacherLiveRoom", summary="Start the live class (today)"
)
async def open_teacher_live_room(
    session_id: uuid.UUID,
    request: Request,
    response: Response,
    settings: AppSettings,
    current: Session,
    repository: Repository,
) -> LiveClassSessionResponse:
    scope = _scope(request, response, settings, current, TEACHER_LIVE_WRITE, write=True)
    with _errors_as_problem():
        s = await OpenRoomUseCase(repository).execute(scope, session_id, date.today())
    return LiveClassSessionResponse.from_domain(s)


@live_classes_router.post(
    "/{session_id}/end",
    operation_id="endTeacherLiveRoom",
    summary="End the live class, optionally with a recording link",
)
async def end_teacher_live_room(
    session_id: uuid.UUID,
    payload: EndRoomRequest,
    request: Request,
    response: Response,
    settings: AppSettings,
    current: Session,
    repository: Repository,
) -> LiveClassSessionResponse:
    scope = _scope(request, response, settings, current, TEACHER_LIVE_WRITE, write=True)
    with _errors_as_problem():
        s = await EndRoomUseCase(repository).execute(
            scope, session_id, payload.recording_url, date.today()
        )
    return LiveClassSessionResponse.from_domain(s)
