"""Teacher commands for rubrics and practical project assessment."""

from __future__ import annotations

import uuid

from app.modules.assessments.application.ports import (
    ObservationRepositoryPort,
    ObservationValidationError,
)
from app.modules.assessments.application.queries.growth import (
    GetLearnerGrowthUseCase,
    LearnerGrowthView,
)
from app.modules.assessments.domain.observations import (
    FOLLOW_UP_NOTE_MAX,
    NextStepStatus,
    ObservationInputError,
)
from app.modules.assessments.domain.projects import AssessmentDraft, Rubric, RubricDraft
from app.modules.people.application.ports import PortalTxScope


class PublishRubricUseCase:
    def __init__(self, repository: ObservationRepositoryPort) -> None:
        self._repository = repository

    async def execute(self, scope: PortalTxScope, draft: RubricDraft) -> Rubric:
        try:
            clean = draft.validated()
        except ObservationInputError as err:
            raise ObservationValidationError(str(err)) from err
        rubric_id = await self._repository.publish_rubric(scope, clean)
        return await self._repository.get_rubric(scope, rubric_id)


class RecordAssessmentUseCase:
    def __init__(self, repository: ObservationRepositoryPort) -> None:
        self._repository = repository

    async def execute(
        self, scope: PortalTxScope, draft: AssessmentDraft
    ) -> tuple[uuid.UUID, LearnerGrowthView]:
        try:
            clean = draft.validated()
        except ObservationInputError as err:
            raise ObservationValidationError(str(err)) from err
        assessment_id = await self._repository.record_assessment(scope, clean)
        view = await GetLearnerGrowthUseCase(self._repository).execute(scope, clean.enrolment_id)
        return assessment_id, view


class CloseAssessmentNextStepUseCase:
    def __init__(self, repository: ObservationRepositoryPort) -> None:
        self._repository = repository

    async def execute(
        self,
        scope: PortalTxScope,
        assessment_id: uuid.UUID,
        status: NextStepStatus,
        note: str | None,
    ) -> LearnerGrowthView:
        if status is NextStepStatus.OPEN:
            raise ObservationValidationError("A next step can only be closed as done or dropped.")
        clean_note = (note or "").strip() or None
        if clean_note is not None and len(clean_note) > FOLLOW_UP_NOTE_MAX:
            raise ObservationValidationError(
                f"The follow-up note must be at most {FOLLOW_UP_NOTE_MAX} characters."
            )
        enrolment_id = await self._repository.close_assessment_next_step(
            scope, assessment_id, status, clean_note
        )
        return await GetLearnerGrowthUseCase(self._repository).execute(scope, enrolment_id)
