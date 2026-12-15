"""Activity library endpoints (/api/v1/teacher/activities).

Teachers build activities from the reserved block families, autosave a private draft, preview it,
and publish immutable versions. Published activities and templates are shared with every teacher
and can be duplicated into a new draft. Drafts are only visible to their owner.
"""

from __future__ import annotations

import uuid
from collections.abc import Generator
from contextlib import contextmanager
from datetime import datetime
from typing import Annotated, Any, Literal

from fastapi import APIRouter, Depends, Request, Response, status
from pydantic import BaseModel, Field

from app.api.dependencies import get_activity_repository, get_settings
from app.api.problem_details import ApiProblem
from app.config import Settings
from app.modules.activities.application.ports import (
    ActivityConflictError,
    ActivityForbiddenError,
    ActivityNotFoundError,
    ActivityRepositoryPort,
    ActivityUnavailableError,
    ActivityValidationError,
)
from app.modules.activities.application.use_cases import (
    ArchiveActivityUseCase,
    CreateActivityUseCase,
    DuplicateActivityUseCase,
    GetActivityUseCase,
    LibraryUseCase,
    PublishActivityUseCase,
    SaveDraftUseCase,
)
from app.modules.activities.domain.blocks import CODE_LANGUAGES, CONTRACT_VERSION, BlockType
from app.modules.activities.domain.entities import ActivityContent, ActivityDetail
from app.modules.identity.api.router import _resolve_authenticated_session
from app.modules.identity.application.commands import AuthenticatedSessionResult
from app.modules.people.api.router import _authorize_portal_scope
from app.modules.people.application.ports import PortalTxScope

activities_router = APIRouter(prefix="/teacher/activities", tags=["teacher-activities"])

TEACHER_READ = "teacher:portal:access"
TEACHER_ACTIVITIES_WRITE = "teacher:activities:write"

Repository = Annotated[ActivityRepositoryPort, Depends(get_activity_repository)]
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
BlockTypeValue = Literal[
    "instruction", "resource", "question", "video", "decision", "code", "project", "reflection"
]


class BlockModel(BaseModel):
    id: str = Field(max_length=32)
    type: BlockTypeValue
    data: dict[str, Any] = Field(description="Shape depends on type; see the block contract")


class ActivityContentModel(BaseModel):
    title: str
    summary: str | None = None
    category: CategoryValue
    blocks: list[BlockModel]

    @classmethod
    def from_domain(cls, c: ActivityContent) -> ActivityContentModel:
        return cls(
            title=c.title,
            summary=c.summary,
            category=c.category.value,
            blocks=[BlockModel(id=b.id, type=b.type.value, data=b.data) for b in c.blocks],
        )


class ActivityDraftResponse(ActivityContentModel):
    updated_at: datetime


class ActivityVersionResponse(ActivityContentModel):
    id: uuid.UUID
    version: int
    published_at: datetime


class ActivityResponse(BaseModel):
    id: uuid.UUID
    is_template: bool
    can_edit: bool
    based_on_version_id: uuid.UUID | None = None
    draft: ActivityDraftResponse | None = Field(default=None, description="Only for the owner")
    versions: list[ActivityVersionResponse] = Field(description="Published versions, newest first")
    has_unpublished_changes: bool

    @classmethod
    def from_domain(cls, d: ActivityDetail) -> ActivityResponse:
        latest = d.versions[0] if d.versions else None
        changed = d.draft is not None and (
            latest is None
            or ActivityContentModel.from_domain(d.draft.content)
            != ActivityContentModel.from_domain(latest.content)
        )
        return cls(
            id=d.id,
            is_template=d.is_template,
            can_edit=d.can_edit,
            based_on_version_id=d.based_on_version_id,
            draft=(
                ActivityDraftResponse(
                    **ActivityContentModel.from_domain(d.draft.content).model_dump(),
                    updated_at=d.draft.updated_at,
                )
                if d.draft
                else None
            ),
            versions=[
                ActivityVersionResponse(
                    **ActivityContentModel.from_domain(v.content).model_dump(),
                    id=v.id,
                    version=v.version,
                    published_at=v.published_at,
                )
                for v in d.versions
            ],
            has_unpublished_changes=changed,
        )


class LibraryItemResponse(BaseModel):
    activity_id: uuid.UUID
    title: str
    summary: str | None = None
    category: CategoryValue
    is_template: bool
    is_mine: bool
    owner_name: str
    latest_version_id: uuid.UUID | None = None
    latest_version: int | None = None
    published_at: datetime | None = None
    has_unpublished_changes: bool
    block_count: int


class BlockContractResponse(BaseModel):
    contract_version: int
    block_types: list[BlockTypeValue]
    code_languages: list[str]


class LibraryResponse(BaseModel):
    contract: BlockContractResponse
    items: list[LibraryItemResponse]


class CreateActivityRequest(BaseModel):
    title: str = Field(max_length=120)
    summary: str | None = Field(default=None, max_length=500)
    category: CategoryValue
    blocks: list[dict[str, Any]] = Field(default_factory=list, max_length=60)


class SaveDraftRequest(CreateActivityRequest):
    expected_updated_at: datetime


class SaveDraftResponse(BaseModel):
    updated_at: datetime


class PublishRequest(BaseModel):
    expected_updated_at: datetime


class DuplicateRequest(BaseModel):
    version_id: uuid.UUID | None = Field(default=None, description="Defaults to the latest version")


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
    except (ActivityNotFoundError, ActivityForbiddenError) as err:
        raise ApiProblem(
            status=status.HTTP_404_NOT_FOUND,
            title="Resource Not Found",
            detail="This activity was not found, or it is someone else's draft.",
        ) from err
    except ActivityConflictError as err:
        raise ApiProblem(
            status=status.HTTP_409_CONFLICT, title="Conflict", detail=err.message
        ) from err
    except ActivityValidationError as err:
        raise ApiProblem(
            status=status.HTTP_422_UNPROCESSABLE_CONTENT,
            title="Validation Failed",
            detail=err.message,
        ) from err
    except ActivityUnavailableError as err:
        raise ApiProblem(
            status=status.HTTP_503_SERVICE_UNAVAILABLE,
            title="Service Unavailable",
            detail=err.message,
            headers={"Retry-After": "5", "Cache-Control": "no-store, private"},
        ) from err


@activities_router.get(
    "", operation_id="getActivityLibrary", summary="Templates, shared activities and my drafts"
)
async def get_activity_library(
    request: Request,
    response: Response,
    settings: AppSettings,
    current: Session,
    repository: Repository,
) -> LibraryResponse:
    scope = _scope(request, response, settings, current, TEACHER_READ, write=False)
    with _errors_as_problem():
        items = await LibraryUseCase(repository).execute(scope)
    return LibraryResponse(
        contract=BlockContractResponse(
            contract_version=CONTRACT_VERSION,
            block_types=[t.value for t in BlockType],
            code_languages=list(CODE_LANGUAGES),
        ),
        items=[
            LibraryItemResponse(
                activity_id=i.activity_id,
                title=i.title,
                summary=i.summary,
                category=i.category.value,
                is_template=i.is_template,
                is_mine=i.is_mine,
                owner_name=i.owner_name,
                latest_version_id=i.latest_version_id,
                latest_version=i.latest_version,
                published_at=i.published_at,
                has_unpublished_changes=i.has_unpublished_changes,
                block_count=i.block_count,
            )
            for i in items
        ],
    )


@activities_router.post(
    "",
    operation_id="createActivity",
    summary="Start a new activity draft",
    status_code=status.HTTP_201_CREATED,
)
async def create_activity(
    payload: CreateActivityRequest,
    request: Request,
    response: Response,
    settings: AppSettings,
    current: Session,
    repository: Repository,
) -> ActivityResponse:
    scope = _scope(request, response, settings, current, TEACHER_ACTIVITIES_WRITE, write=True)
    with _errors_as_problem():
        detail = await CreateActivityUseCase(repository).execute(
            scope, payload.title, payload.summary, payload.category, payload.blocks
        )
    return ActivityResponse.from_domain(detail)


@activities_router.get(
    "/{activity_id}", operation_id="getActivity", summary="One activity with its versions"
)
async def get_activity(
    activity_id: uuid.UUID,
    request: Request,
    response: Response,
    settings: AppSettings,
    current: Session,
    repository: Repository,
) -> ActivityResponse:
    scope = _scope(request, response, settings, current, TEACHER_READ, write=False)
    with _errors_as_problem():
        detail = await GetActivityUseCase(repository).execute(scope, activity_id)
    return ActivityResponse.from_domain(detail)


@activities_router.put(
    "/{activity_id}/draft", operation_id="saveActivityDraft", summary="Autosave my draft"
)
async def save_activity_draft(
    activity_id: uuid.UUID,
    payload: SaveDraftRequest,
    request: Request,
    response: Response,
    settings: AppSettings,
    current: Session,
    repository: Repository,
) -> SaveDraftResponse:
    scope = _scope(request, response, settings, current, TEACHER_ACTIVITIES_WRITE, write=True)
    with _errors_as_problem():
        saved = await SaveDraftUseCase(repository).execute(
            scope,
            activity_id,
            payload.expected_updated_at,
            payload.title,
            payload.summary,
            payload.category,
            payload.blocks,
        )
    return SaveDraftResponse(updated_at=saved)


@activities_router.post(
    "/{activity_id}/publish",
    operation_id="publishActivity",
    summary="Publish my draft as the next immutable version",
)
async def publish_activity(
    activity_id: uuid.UUID,
    payload: PublishRequest,
    request: Request,
    response: Response,
    settings: AppSettings,
    current: Session,
    repository: Repository,
) -> ActivityResponse:
    scope = _scope(request, response, settings, current, TEACHER_ACTIVITIES_WRITE, write=True)
    with _errors_as_problem():
        detail = await PublishActivityUseCase(repository).execute(
            scope, activity_id, payload.expected_updated_at
        )
    return ActivityResponse.from_domain(detail)


@activities_router.post(
    "/{activity_id}/duplicate",
    operation_id="duplicateActivity",
    summary="Copy a published version into a new draft of my own",
    status_code=status.HTTP_201_CREATED,
)
async def duplicate_activity(
    activity_id: uuid.UUID,
    payload: DuplicateRequest,
    request: Request,
    response: Response,
    settings: AppSettings,
    current: Session,
    repository: Repository,
) -> ActivityResponse:
    scope = _scope(request, response, settings, current, TEACHER_ACTIVITIES_WRITE, write=True)
    with _errors_as_problem():
        detail = await DuplicateActivityUseCase(repository).execute(
            scope, activity_id, payload.version_id
        )
    return ActivityResponse.from_domain(detail)


@activities_router.post(
    "/{activity_id}/archive",
    operation_id="archiveActivity",
    summary="Remove my activity from the library (assignments keep their version)",
    status_code=status.HTTP_204_NO_CONTENT,
)
async def archive_activity(
    activity_id: uuid.UUID,
    request: Request,
    response: Response,
    settings: AppSettings,
    current: Session,
    repository: Repository,
) -> Response:
    scope = _scope(request, response, settings, current, TEACHER_ACTIVITIES_WRITE, write=True)
    with _errors_as_problem():
        await ArchiveActivityUseCase(repository).execute(scope, activity_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
