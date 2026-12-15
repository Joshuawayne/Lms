"""Teacher queries: a learner's growth view, class guidance and open next steps.

The repository returns recorded evidence only; the explainable rules in
``app.modules.guidance.domain.rules`` turn it into suggestions and the observation focus.
"""

from __future__ import annotations

import uuid
from dataclasses import dataclass

from app.modules.assessments.application.ports import (
    ClassGrowthSnapshot,
    ObservationRepositoryPort,
    TeacherNextStep,
)
from app.modules.assessments.domain.framework import FocusArea
from app.modules.assessments.domain.observations import LearnerGrowth, NextStepStatus
from app.modules.guidance.domain.rules import (
    ATTENDED,
    CHECK_IN_WINDOW,
    CoverageItem,
    FocusCandidate,
    LearnerEvidence,
    NextStepSource,
    OpenNextStep,
    RecentMark,
    Suggestion,
    coverage,
    next_focus_area,
    observation_focus,
    suggestions_for,
)
from app.modules.people.application.ports import PortalTxScope


def evidence_from_growth(growth: LearnerGrowth) -> LearnerEvidence:
    """Reduce a learner's full record to the facts the guidance rules may use."""
    marks = growth.attendance
    observations = growth.observations
    last_observed_on = max((o.observed_on for o in observations), default=None)
    attended_since = sum(
        1
        for mark in marks
        if mark.status in ATTENDED and (last_observed_on is None or mark.on > last_observed_on)
    )
    open_steps = sorted(
        [
            *(
                OpenNextStep(item_id=o.id, next_step=o.next_step, agreed_on=o.observed_on)
                for o in observations
                if o.next_step is not None and o.next_step_status is NextStepStatus.OPEN
            ),
            *(
                OpenNextStep(
                    item_id=a.id,
                    next_step=a.next_step,
                    agreed_on=a.assessed_on,
                    source=NextStepSource.ASSESSMENT,
                )
                for a in growth.assessments
                if a.next_step is not None and a.next_step_status is NextStepStatus.OPEN
            ),
        ],
        key=lambda step: step.agreed_on,
    )
    return LearnerEvidence(
        enrolment_id=growth.enrolment_id,
        learner_name=growth.learner_name,
        held_sessions=len(marks),
        present=sum(1 for m in marks if m.status == "present"),
        late=sum(1 for m in marks if m.status == "late"),
        absent=sum(1 for m in marks if m.status == "absent"),
        excused=sum(1 for m in marks if m.status == "excused"),
        recent=tuple(RecentMark(on=m.on, status=m.status) for m in marks[:CHECK_IN_WINDOW]),
        observations_total=len(observations),
        last_observed_on=last_observed_on,
        attended_since_last_observation=attended_since,
        observed_focuses=frozenset(f"{o.domain.value}:{o.focus}" for o in observations),
        open_next_steps=tuple(open_steps),
    )


@dataclass(frozen=True, slots=True)
class LearnerGrowthView:
    growth: LearnerGrowth
    evidence: LearnerEvidence
    suggestions: tuple[Suggestion, ...]
    coverage: tuple[CoverageItem, ...]
    suggested_focus: FocusArea | None


@dataclass(frozen=True, slots=True)
class LearnerGuidance:
    evidence: LearnerEvidence
    suggestions: tuple[Suggestion, ...]


@dataclass(frozen=True, slots=True)
class ClassGuidanceView:
    class_id: uuid.UUID
    class_name: str
    program_title: str
    focus: tuple[FocusCandidate, ...]
    learners: tuple[LearnerGuidance, ...]


class GetLearnerGrowthUseCase:
    def __init__(self, repository: ObservationRepositoryPort) -> None:
        self._repository = repository

    async def execute(self, scope: PortalTxScope, enrolment_id: uuid.UUID) -> LearnerGrowthView:
        growth = await self._repository.learner_growth(scope, enrolment_id)
        evidence = evidence_from_growth(growth)
        return LearnerGrowthView(
            growth=growth,
            evidence=evidence,
            suggestions=tuple(suggestions_for(evidence)),
            coverage=tuple(
                coverage(
                    [(f"{o.domain.value}:{o.focus}", o.observed_on) for o in growth.observations]
                )
            ),
            suggested_focus=next_focus_area(evidence.observed_focuses),
        )


def guidance_for_class(snapshot: ClassGrowthSnapshot, focus_size: int = 4) -> ClassGuidanceView:
    return ClassGuidanceView(
        class_id=snapshot.class_id,
        class_name=snapshot.class_name,
        program_title=snapshot.program_title,
        focus=tuple(observation_focus(snapshot.learners, focus_size)),
        learners=tuple(
            LearnerGuidance(evidence=learner, suggestions=tuple(suggestions_for(learner)))
            for learner in snapshot.learners
        ),
    )


class GetClassGuidanceUseCase:
    def __init__(self, repository: ObservationRepositoryPort) -> None:
        self._repository = repository

    async def execute(self, scope: PortalTxScope, class_id: uuid.UUID) -> ClassGuidanceView:
        return guidance_for_class(await self._repository.class_growth(scope, class_id))


class ListOpenNextStepsUseCase:
    def __init__(self, repository: ObservationRepositoryPort) -> None:
        self._repository = repository

    async def execute(self, scope: PortalTxScope) -> list[TeacherNextStep]:
        return await self._repository.open_next_steps(scope)
