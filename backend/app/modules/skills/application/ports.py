"""Repository contract and errors for program skill frameworks (``lms_portal``)."""

from __future__ import annotations

import uuid
from datetime import date
from typing import Any, Literal, Protocol

from app.modules.people.application.ports import PortalTxScope
from app.modules.skills.domain.framework import ChangeKind


class SkillError(Exception):
    def __init__(self, message: str) -> None:
        super().__init__(message)
        self.message = message


class SkillNotFoundError(SkillError):
    """Program, skill, change or activity not found, or not visible to the caller (404)."""


class SkillForbiddenError(SkillError):
    """The caller lacks the authority for this step (403)."""


class SkillValidationError(SkillError):
    """A rule was broken (422)."""


class SkillConflictError(SkillError):
    """The framework changed in the meantime (409)."""


class SkillUnavailableError(SkillError):
    def __init__(self) -> None:
        super().__init__("Skills are temporarily unavailable. Please try again shortly.")


class SkillRepositoryPort(Protocol):
    async def my_programs(self, scope: PortalTxScope) -> list[dict[str, Any]]: ...

    async def framework(self, scope: PortalTxScope, program_id: uuid.UUID) -> dict[str, Any]: ...

    async def propose(
        self,
        scope: PortalTxScope,
        program_id: uuid.UUID,
        kind: ChangeKind,
        skill_id: uuid.UUID | None,
        payload: dict[str, Any],
        reason: str | None,
    ) -> dict[str, Any]: ...

    async def decide(
        self,
        scope: PortalTxScope,
        change_id: uuid.UUID,
        decision: Literal["approve", "reject"],
        note: str | None,
    ) -> dict[str, Any]: ...

    async def withdraw(self, scope: PortalTxScope, change_id: uuid.UUID) -> None: ...

    async def activity_tags(
        self, scope: PortalTxScope, activity_id: uuid.UUID
    ) -> dict[str, Any]: ...

    async def set_activity_tags(
        self,
        scope: PortalTxScope,
        activity_id: uuid.UUID,
        block_id: str,
        program_id: uuid.UUID,
        skill_ids: list[uuid.UUID],
    ) -> None: ...

    async def meeting_view(self, scope: PortalTxScope, program_id: uuid.UUID) -> dict[str, Any]: ...

    async def record_meeting(
        self, scope: PortalTxScope, program_id: uuid.UUID, held_on: date, notes: str | None
    ) -> uuid.UUID: ...
