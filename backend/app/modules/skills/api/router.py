"""Program skill framework endpoints.

``/skills/...`` serves teachers and administrators alike: any teacher of a program reads its
framework and proposes changes; the program's lead teacher or an administrator approves them,
and their own changes apply at once. Tagging links activities, or single questions in them, to
the skills they build. ``/admin/programs/{id}/skill-meeting`` is the administrator's meeting view.
The database decides who may do what; these routes check the portal and CSRF.
"""

from __future__ import annotations

import uuid
from collections.abc import Generator
from contextlib import contextmanager
from datetime import date, datetime
from typing import Annotated, Any, Literal

from fastapi import APIRouter, Depends, Request, Response, status
from pydantic import BaseModel, Field

from app.api.dependencies import get_settings, get_skill_repository
from app.api.problem_details import ApiProblem
from app.config import Settings
from app.modules.identity.api.router import _resolve_authenticated_session
from app.modules.identity.application.commands import AuthenticatedSessionResult
from app.modules.people.api.router import _authorize_portal_scope
from app.modules.people.application.ports import PortalTxScope
from app.modules.skills.application.ports import (
    SkillConflictError,
    SkillForbiddenError,
    SkillNotFoundError,
    SkillRepositoryPort,
    SkillUnavailableError,
    SkillValidationError,
)
from app.modules.skills.application.use_cases import (
    MeetingViewUseCase,
    ProposeChangeUseCase,
    SetActivityTagsUseCase,
)
from app.modules.skills.domain.framework import ChangeKind, ChangeRequest, SkillArea

skills_router = APIRouter(prefix="/skills", tags=["skills"])
admin_skills_router = APIRouter(prefix="/admin/programs", tags=["admin-portal"])

READ = ("teacher:portal:access", "admin:programs:read")
WRITE = ("teacher:activities:write", "admin:classes:write")

Repository = Annotated[SkillRepositoryPort, Depends(get_skill_repository)]
Session = Annotated[AuthenticatedSessionResult, Depends(_resolve_authenticated_session)]
AppSettings = Annotated[Settings, Depends(get_settings)]
AreaValue = Literal["technical", "creative", "communication", "business", "teamwork"]
KindValue = Literal["add", "edit", "merge", "retire"]
StatusValue = Literal["pending", "applied", "rejected", "withdrawn"]


def _scope(
    request: Request,
    response: Response,
    settings: Settings,
    current: AuthenticatedSessionResult,
    capabilities: tuple[str, ...],
    *,
    write: bool,
) -> PortalTxScope:
    return _authorize_portal_scope(
        request,
        response,
        settings,
        current,
        required_capabilities=capabilities,
        require_csrf=write,
    )


@contextmanager
def _errors() -> Generator[None]:
    try:
        yield
    except SkillNotFoundError as err:
        raise ApiProblem(status=404, title="Resource Not Found", detail=err.message) from err
    except SkillForbiddenError as err:
        raise ApiProblem(status=403, title="Forbidden", detail=err.message) from err
    except SkillConflictError as err:
        raise ApiProblem(status=409, title="Conflict", detail=err.message) from err
    except SkillValidationError as err:
        raise ApiProblem(status=422, title="Validation Failed", detail=err.message) from err
    except SkillUnavailableError as err:
        raise ApiProblem(
            status=503,
            title="Service Unavailable",
            detail=err.message,
            headers={"Retry-After": "5", "Cache-Control": "no-store, private"},
        ) from err


# ─── framework ──────────────────────────────────────────────────────────────


class SkillProgramSummary(BaseModel):
    program_id: str
    title: str
    can_approve: bool
    skill_count: int
    pending_count: int


class SkillProgramsResponse(BaseModel):
    items: list[SkillProgramSummary]


class SkillResponse(BaseModel):
    skill_id: str
    area: AreaValue
    name: str
    description: str | None = None
    builds_on_skill_id: str | None = None
    builds_on_name: str | None = None
    activity_count: int
    updated_at: datetime


class SkillChangeResponse(BaseModel):
    change_id: str
    kind: KindValue
    skill_id: str | None = None
    skill_name: str | None = None
    payload: dict[str, Any]
    into_skill_name: str | None = None
    reason: str | None = None
    status: StatusValue
    proposed_by: str | None = None
    is_mine: bool
    proposed_at: datetime
    decided_by: str | None = None
    decided_at: datetime | None = None
    decision_note: str | None = None


class SkillFrameworkResponse(BaseModel):
    program_id: str
    title: str
    can_approve: bool
    can_propose: bool
    skills: list[SkillResponse]
    changes: list[SkillChangeResponse]


class ProposeSkillChangeRequest(BaseModel):
    kind: KindValue
    skill_id: uuid.UUID | None = None
    name: str | None = Field(default=None, max_length=120)
    area: AreaValue | None = None
    description: str | None = Field(default=None, max_length=600)
    builds_on_skill_id: uuid.UUID | None = None
    clear_builds_on: bool = False
    into_skill_id: uuid.UUID | None = None
    reason: str | None = Field(default=None, max_length=600)


class SkillChangeOutcome(BaseModel):
    change_id: str
    applied: bool
    skill_id: str | None = None
    framework: SkillFrameworkResponse


class DecideSkillChangeRequest(BaseModel):
    decision: Literal["approve", "reject"]
    note: str | None = Field(default=None, max_length=600)


@skills_router.get("/programs", operation_id="listSkillPrograms", summary="Frameworks I can see")
async def list_skill_programs(
    request: Request,
    response: Response,
    settings: AppSettings,
    current: Session,
    repository: Repository,
) -> SkillProgramsResponse:
    scope = _scope(request, response, settings, current, READ, write=False)
    with _errors():
        items = await repository.my_programs(scope)
    return SkillProgramsResponse.model_validate({"items": items})


@skills_router.get(
    "/programs/{program_id}",
    operation_id="getSkillFramework",
    summary="A program's skill framework",
)
async def get_skill_framework(
    program_id: uuid.UUID,
    request: Request,
    response: Response,
    settings: AppSettings,
    current: Session,
    repository: Repository,
) -> SkillFrameworkResponse:
    scope = _scope(request, response, settings, current, READ, write=False)
    with _errors():
        doc = await repository.framework(scope, program_id)
    return SkillFrameworkResponse.model_validate(doc)


@skills_router.post(
    "/programs/{program_id}/changes",
    operation_id="proposeSkillChange",
    summary="Propose (or, as lead or admin, make) a change",
    status_code=status.HTTP_201_CREATED,
)
async def propose_skill_change(
    program_id: uuid.UUID,
    payload: ProposeSkillChangeRequest,
    request: Request,
    response: Response,
    settings: AppSettings,
    current: Session,
    repository: Repository,
) -> SkillChangeOutcome:
    scope = _scope(request, response, settings, current, WRITE, write=True)
    change = ChangeRequest(
        kind=ChangeKind(payload.kind),
        skill_id=payload.skill_id,
        name=payload.name,
        area=SkillArea(payload.area) if payload.area else None,
        description=payload.description,
        builds_on_skill_id=payload.builds_on_skill_id,
        clear_builds_on=payload.clear_builds_on,
        into_skill_id=payload.into_skill_id,
        reason=payload.reason,
    )
    with _errors():
        result = await ProposeChangeUseCase(repository).execute(scope, program_id, change)
        doc = await repository.framework(scope, program_id)
    return SkillChangeOutcome.model_validate({**result, "framework": doc})


@skills_router.post(
    "/changes/{change_id}/decision",
    operation_id="decideSkillChange",
    summary="Approve or reject a proposed change",
)
async def decide_skill_change(
    change_id: uuid.UUID,
    payload: DecideSkillChangeRequest,
    request: Request,
    response: Response,
    settings: AppSettings,
    current: Session,
    repository: Repository,
) -> SkillChangeOutcome:
    scope = _scope(request, response, settings, current, WRITE, write=True)
    with _errors():
        result = await repository.decide(scope, change_id, payload.decision, payload.note)
        doc = await repository.framework(scope, uuid.UUID(str(result["program_id"])))
    return SkillChangeOutcome.model_validate(
        {
            "change_id": str(change_id),
            "applied": result["status"] == "applied",
            "skill_id": result.get("skill_id"),
            "framework": doc,
        }
    )


@skills_router.post(
    "/changes/{change_id}/withdraw",
    operation_id="withdrawSkillChange",
    summary="Withdraw my pending proposal",
    status_code=status.HTTP_204_NO_CONTENT,
)
async def withdraw_skill_change(
    change_id: uuid.UUID,
    request: Request,
    response: Response,
    settings: AppSettings,
    current: Session,
    repository: Repository,
) -> Response:
    scope = _scope(request, response, settings, current, WRITE, write=True)
    with _errors():
        await repository.withdraw(scope, change_id)
    response.status_code = status.HTTP_204_NO_CONTENT
    return response


# ─── tagging ────────────────────────────────────────────────────────────────


class SkillTagResponse(BaseModel):
    block_id: str
    skill_id: str
    skill_name: str
    area: AreaValue
    program_id: str


class TaggableSkill(BaseModel):
    skill_id: str
    name: str
    area: AreaValue


class TaggableFramework(BaseModel):
    program_id: str
    title: str
    skills: list[TaggableSkill]


class ActivitySkillTagsResponse(BaseModel):
    activity_id: str
    tags: list[SkillTagResponse]
    frameworks: list[TaggableFramework]


class SetSkillTagsRequest(BaseModel):
    program_id: uuid.UUID
    block_id: str = Field(default="", max_length=40, description="Empty for the whole activity.")
    skill_ids: list[uuid.UUID] = Field(default_factory=list, max_length=20)


@skills_router.get(
    "/activities/{activity_id}/tags",
    operation_id="getActivitySkillTags",
    summary="Skills an activity and its parts build",
)
async def get_activity_skill_tags(
    activity_id: uuid.UUID,
    request: Request,
    response: Response,
    settings: AppSettings,
    current: Session,
    repository: Repository,
) -> ActivitySkillTagsResponse:
    scope = _scope(request, response, settings, current, READ, write=False)
    with _errors():
        doc = await repository.activity_tags(scope, activity_id)
    return ActivitySkillTagsResponse.model_validate(doc)


@skills_router.put(
    "/activities/{activity_id}/tags",
    operation_id="setActivitySkillTags",
    summary="Replace one part's tags within one program's framework",
)
async def set_activity_skill_tags(
    activity_id: uuid.UUID,
    payload: SetSkillTagsRequest,
    request: Request,
    response: Response,
    settings: AppSettings,
    current: Session,
    repository: Repository,
) -> ActivitySkillTagsResponse:
    scope = _scope(request, response, settings, current, WRITE, write=True)
    with _errors():
        doc = await SetActivityTagsUseCase(repository).execute(
            scope, activity_id, payload.block_id, payload.program_id, payload.skill_ids
        )
    return ActivitySkillTagsResponse.model_validate(doc)


# ─── admin meeting view ─────────────────────────────────────────────────────


class MeetingSkill(BaseModel):
    skill_id: str
    area: AreaValue
    name: str
    activity_count: int


class MeetingCoverage(BaseModel):
    skill_id: str
    assignments: int


class MeetingClass(BaseModel):
    class_id: str
    name: str
    lead_teacher: str | None = None
    assignment_count: int
    covered: list[MeetingCoverage]


class MeetingClassGap(BaseModel):
    class_id: str
    name: str
    covered: int
    missing: list[str]


class MeetingPendingChange(BaseModel):
    change_id: str
    kind: KindValue
    skill_name: str | None = None
    payload: dict[str, Any]
    into_skill_name: str | None = None
    reason: str | None = None
    proposed_by: str | None = None
    proposed_at: datetime


class MeetingStuckSkill(BaseModel):
    skill_id: str
    name: str
    area: AreaValue
    learners: int


class MeetingNewActivity(BaseModel):
    activity_id: str
    title: str
    version: int
    published_at: datetime
    tagged: bool


class MeetingTeacherContent(BaseModel):
    teacher: str | None = None
    count: int
    activities: list[MeetingNewActivity]


class MeetingRecord(BaseModel):
    meeting_id: str
    held_on: date
    notes: str | None = None
    recorded_by: str | None = None


class SkillMeetingResponse(BaseModel):
    program_id: str
    title: str
    last_meeting_on: date | None = None
    since: datetime
    agenda: list[str]
    skills: list[MeetingSkill]
    skills_without_activities: list[str]
    classes: list[MeetingClass]
    class_gaps: list[MeetingClassGap]
    pending: list[MeetingPendingChange]
    stuck: list[MeetingStuckSkill]
    new_content: list[MeetingTeacherContent]
    meetings: list[MeetingRecord]


class RecordMeetingRequest(BaseModel):
    held_on: date
    notes: str | None = Field(default=None, max_length=2000)


@admin_skills_router.get(
    "/{program_id}/skill-meeting",
    operation_id="getSkillMeetingView",
    summary="Program meeting view: coverage, proposals, where learners are stuck, new content",
)
async def get_skill_meeting_view(
    program_id: uuid.UUID,
    request: Request,
    response: Response,
    settings: AppSettings,
    current: Session,
    repository: Repository,
) -> SkillMeetingResponse:
    scope = _scope(request, response, settings, current, ("admin:programs:read",), write=False)
    with _errors():
        view = await MeetingViewUseCase(repository).execute(scope, program_id)
    return SkillMeetingResponse.model_validate(view)


@admin_skills_router.post(
    "/{program_id}/skill-meetings",
    operation_id="recordSkillMeeting",
    summary="Record that a meeting was held (sets 'since last meeting')",
)
async def record_skill_meeting(
    program_id: uuid.UUID,
    payload: RecordMeetingRequest,
    request: Request,
    response: Response,
    settings: AppSettings,
    current: Session,
    repository: Repository,
) -> SkillMeetingResponse:
    scope = _scope(request, response, settings, current, ("admin:classes:write",), write=True)
    with _errors():
        await repository.record_meeting(scope, program_id, payload.held_on, payload.notes)
        view = await MeetingViewUseCase(repository).execute(scope, program_id)
    return SkillMeetingResponse.model_validate(view)
