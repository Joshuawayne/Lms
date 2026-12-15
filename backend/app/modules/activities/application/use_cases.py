"""Use cases for the activity library: create, duplicate, autosave, publish, archive."""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import Any

from app.modules.activities.application.ports import (
    ActivityNotFoundError,
    ActivityRepositoryPort,
    ActivityValidationError,
)
from app.modules.activities.domain.blocks import BlockValidationError
from app.modules.activities.domain.entities import ActivityContent, ActivityDetail, LibraryItem
from app.modules.people.application.ports import PortalTxScope


def _parse(
    title: str, summary: str | None, category: str, blocks: Any, *, publishing: bool = False
) -> ActivityContent:
    try:
        return ActivityContent.parse(title, summary, category, blocks, publishing=publishing)
    except BlockValidationError as err:
        raise ActivityValidationError(str(err)) from err


class LibraryUseCase:
    def __init__(self, repo: ActivityRepositoryPort) -> None:
        self._repo = repo

    async def execute(self, scope: PortalTxScope) -> list[LibraryItem]:
        return await self._repo.library(scope)


class GetActivityUseCase:
    def __init__(self, repo: ActivityRepositoryPort) -> None:
        self._repo = repo

    async def execute(self, scope: PortalTxScope, activity_id: uuid.UUID) -> ActivityDetail:
        return await self._repo.get(scope, activity_id)


class CreateActivityUseCase:
    def __init__(self, repo: ActivityRepositoryPort) -> None:
        self._repo = repo

    async def execute(
        self, scope: PortalTxScope, title: str, summary: str | None, category: str, blocks: Any
    ) -> ActivityDetail:
        content = _parse(title, summary, category, blocks)
        activity_id = await self._repo.create(scope, content, None)
        return await self._repo.get(scope, activity_id)


class DuplicateActivityUseCase:
    """Copy a published version (yours, a colleague's or a template) into a new private draft."""

    def __init__(self, repo: ActivityRepositoryPort) -> None:
        self._repo = repo

    async def execute(
        self, scope: PortalTxScope, activity_id: uuid.UUID, version_id: uuid.UUID | None
    ) -> ActivityDetail:
        source = await self._repo.get(scope, activity_id)
        version = next(
            (v for v in source.versions if version_id is None or v.id == version_id), None
        )
        if version is None:
            raise ActivityNotFoundError("That version was not found.")
        c = version.content
        title = c.title if c.title.lower().startswith("copy of") else f"Copy of {c.title}"
        content = ActivityContent(title[:120], c.summary, c.category, c.blocks)
        new_id = await self._repo.create(scope, content, version.id)
        return await self._repo.get(scope, new_id)


class SaveDraftUseCase:
    def __init__(self, repo: ActivityRepositoryPort) -> None:
        self._repo = repo

    async def execute(
        self,
        scope: PortalTxScope,
        activity_id: uuid.UUID,
        expected_updated_at: datetime,
        title: str,
        summary: str | None,
        category: str,
        blocks: Any,
    ) -> datetime:
        content = _parse(title, summary, category, blocks)
        return await self._repo.save_draft(scope, activity_id, expected_updated_at, content)


class PublishActivityUseCase:
    def __init__(self, repo: ActivityRepositoryPort) -> None:
        self._repo = repo

    async def execute(
        self, scope: PortalTxScope, activity_id: uuid.UUID, expected_updated_at: datetime
    ) -> ActivityDetail:
        detail = await self._repo.get(scope, activity_id)
        if detail.draft is None:
            raise ActivityNotFoundError("Only the owner can publish this activity.")
        c = detail.draft.content
        # Re-validate the stored draft as a publishable activity (at least one block).
        _parse(
            c.title, c.summary, c.category.value, [b.as_json() for b in c.blocks], publishing=True
        )
        await self._repo.publish(scope, activity_id, expected_updated_at)
        return await self._repo.get(scope, activity_id)


class ArchiveActivityUseCase:
    def __init__(self, repo: ActivityRepositoryPort) -> None:
        self._repo = repo

    async def execute(self, scope: PortalTxScope, activity_id: uuid.UUID) -> None:
        await self._repo.archive(scope, activity_id)
