"""Use cases for program skill frameworks."""

from __future__ import annotations

import uuid
from typing import Any

from app.modules.people.application.ports import PortalTxScope
from app.modules.skills.application.ports import SkillRepositoryPort, SkillValidationError
from app.modules.skills.domain.framework import ChangeRequest, SkillRuleError, check_tag_request
from app.modules.skills.domain.meeting import agenda, class_gaps, skills_without_activities


class ProposeChangeUseCase:
    """Propose a change; it applies at once when the caller may approve it."""

    def __init__(self, repository: SkillRepositoryPort) -> None:
        self._repository = repository

    async def execute(
        self, scope: PortalTxScope, program_id: uuid.UUID, request: ChangeRequest
    ) -> dict[str, Any]:
        try:
            payload = request.payload()
        except SkillRuleError as err:
            raise SkillValidationError(err.message) from err
        reason = (request.reason or "").strip() or None
        return await self._repository.propose(
            scope, program_id, request.kind, request.skill_id, payload, reason
        )


class SetActivityTagsUseCase:
    def __init__(self, repository: SkillRepositoryPort) -> None:
        self._repository = repository

    async def execute(
        self,
        scope: PortalTxScope,
        activity_id: uuid.UUID,
        block_id: str,
        program_id: uuid.UUID,
        skill_ids: list[uuid.UUID],
    ) -> dict[str, Any]:
        try:
            unique = check_tag_request(block_id, skill_ids)
        except SkillRuleError as err:
            raise SkillValidationError(err.message) from err
        await self._repository.set_activity_tags(scope, activity_id, block_id, program_id, unique)
        return await self._repository.activity_tags(scope, activity_id)


class MeetingViewUseCase:
    """The administrator's meeting view, with talking points and coverage gaps added."""

    def __init__(self, repository: SkillRepositoryPort) -> None:
        self._repository = repository

    async def execute(self, scope: PortalTxScope, program_id: uuid.UUID) -> dict[str, Any]:
        view = await self._repository.meeting_view(scope, program_id)
        skills = view.get("skills") or []
        view["agenda"] = agenda(view)
        view["skills_without_activities"] = skills_without_activities(skills)
        view["class_gaps"] = [
            {"class_id": g.class_id, "name": g.name, "covered": g.covered, "missing": g.missing}
            for g in class_gaps(skills, view.get("classes") or [])
        ]
        return view
