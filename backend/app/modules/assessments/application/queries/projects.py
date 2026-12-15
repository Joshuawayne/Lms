"""Teacher queries for rubrics and project assessments."""

from __future__ import annotations

import uuid

from app.modules.assessments.application.ports import ObservationRepositoryPort
from app.modules.assessments.domain.projects import AssessmentSummary, ProjectAssessment, Rubric
from app.modules.people.application.ports import PortalTxScope


class ListRubricsUseCase:
    def __init__(self, repository: ObservationRepositoryPort) -> None:
        self._repository = repository

    async def execute(self, scope: PortalTxScope, include_history: bool = False) -> list[Rubric]:
        return await self._repository.list_rubrics(scope, include_history)


class GetRubricUseCase:
    def __init__(self, repository: ObservationRepositoryPort) -> None:
        self._repository = repository

    async def execute(self, scope: PortalTxScope, rubric_id: uuid.UUID) -> Rubric:
        return await self._repository.get_rubric(scope, rubric_id)


class GetAssessmentUseCase:
    def __init__(self, repository: ObservationRepositoryPort) -> None:
        self._repository = repository

    async def execute(self, scope: PortalTxScope, assessment_id: uuid.UUID) -> ProjectAssessment:
        return await self._repository.get_assessment(scope, assessment_id)


class ListRecentAssessmentsUseCase:
    def __init__(self, repository: ObservationRepositoryPort) -> None:
        self._repository = repository

    async def execute(self, scope: PortalTxScope) -> list[AssessmentSummary]:
        return await self._repository.recent_assessments(scope)
