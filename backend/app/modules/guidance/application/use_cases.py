"""Use cases for private teacher reflections."""

from __future__ import annotations

import uuid
from datetime import datetime

from app.modules.guidance.application.ports import (
    ReflectionNotFoundError,
    ReflectionRepositoryPort,
    ReflectionValidationError,
)
from app.modules.guidance.domain.reflections import (
    REFLECT_WINDOW_DAYS,
    Reflection,
    ReflectionDraft,
    ReflectionInputError,
    SessionToReflect,
)
from app.modules.people.application.ports import PortalTxScope


class SaveReflectionUseCase:
    def __init__(self, repository: ReflectionRepositoryPort) -> None:
        self._repository = repository

    async def execute(
        self,
        scope: PortalTxScope,
        draft: ReflectionDraft,
        reflection_id: uuid.UUID | None = None,
        expected_updated_at: datetime | None = None,
    ) -> Reflection:
        try:
            clean = draft.validated()
        except ReflectionInputError as err:
            raise ReflectionValidationError(str(err)) from err
        if reflection_id is not None and expected_updated_at is None:
            raise ReflectionValidationError("Send the version you opened (updated_at) to edit.")
        saved_id = await self._repository.save(scope, clean, reflection_id, expected_updated_at)
        mine = await self._repository.list_mine(scope, None, None, include_archived=True)
        for reflection in mine:
            if reflection.id == saved_id:
                return reflection
        raise ReflectionNotFoundError("The reflection was saved but could not be reloaded.")


class ArchiveReflectionUseCase:
    def __init__(self, repository: ReflectionRepositoryPort) -> None:
        self._repository = repository

    async def execute(self, scope: PortalTxScope, reflection_id: uuid.UUID) -> None:
        await self._repository.archive(scope, reflection_id)


class ListMyReflectionsUseCase:
    def __init__(self, repository: ReflectionRepositoryPort) -> None:
        self._repository = repository

    async def execute(
        self,
        scope: PortalTxScope,
        class_id: uuid.UUID | None = None,
        enrolment_id: uuid.UUID | None = None,
        include_archived: bool = False,
    ) -> tuple[list[Reflection], list[SessionToReflect]]:
        reflections = await self._repository.list_mine(
            scope, class_id, enrolment_id, include_archived
        )
        prompts = await self._repository.sessions_to_reflect(scope, REFLECT_WINDOW_DAYS)
        if class_id is not None:
            prompts = [p for p in prompts if p.class_id == class_id]
        if enrolment_id is not None:
            prompts = []
        return reflections, prompts
