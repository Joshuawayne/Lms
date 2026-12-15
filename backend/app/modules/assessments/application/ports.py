"""Repository contract and errors for observations and the teacher growth view (``lms_portal``)."""

from __future__ import annotations

import uuid
from dataclasses import dataclass
from datetime import date
from typing import Protocol

from app.modules.assessments.domain.observations import (
    LearnerGrowth,
    NextStepStatus,
    ObservationDraft,
)
from app.modules.assessments.domain.projects import (
    AssessmentDraft,
    AssessmentSummary,
    ProjectAssessment,
    Rubric,
    RubricDraft,
)
from app.modules.guidance.domain.rules import LearnerEvidence, NextStepSource
from app.modules.people.application.ports import PortalTxScope


class ObservationError(Exception):
    def __init__(self, message: str) -> None:
        super().__init__(message)
        self.message = message


class ObservationNotFoundError(ObservationError):
    """The class, learner or observation is not visible to this caller."""


class ObservationValidationError(ObservationError):
    """The request breaks an observation rule (422)."""


class ObservationConflictError(ObservationError):
    """The request conflicts with current state (409)."""


class ObservationForbiddenError(ObservationError):
    """The database refused the caller; teacher routes report this as not found."""

    def __init__(
        self, message: str = "Administrator or lead-teacher authority is required."
    ) -> None:
        super().__init__(message)


class ObservationUnavailableError(ObservationError):
    def __init__(self) -> None:
        super().__init__("Learner records are temporarily unavailable. Please try again shortly.")


@dataclass(frozen=True, slots=True)
class ClassGrowthSnapshot:
    class_id: uuid.UUID
    class_name: str
    program_title: str
    learners: tuple[LearnerEvidence, ...]


@dataclass(frozen=True, slots=True)
class TeacherNextStep:
    item_id: uuid.UUID
    source: NextStepSource
    enrolment_id: uuid.UUID
    learner_name: str
    class_id: uuid.UUID
    class_name: str
    next_step: str
    agreed_on: date


class ObservationRepositoryPort(Protocol):
    async def record_observation(self, scope: PortalTxScope, draft: ObservationDraft) -> uuid.UUID:
        """Record a validated observation; returns its id."""

    async def close_next_step(
        self,
        scope: PortalTxScope,
        observation_id: uuid.UUID,
        status: NextStepStatus,
        note: str | None,
    ) -> uuid.UUID:
        """Close an open next step as done or dropped; returns the observation's enrolment id."""

    async def class_growth(self, scope: PortalTxScope, class_id: uuid.UUID) -> ClassGrowthSnapshot:
        """Evidence for every active learner in a class the caller leads."""

    async def learner_growth(self, scope: PortalTxScope, enrolment_id: uuid.UUID) -> LearnerGrowth:
        """Everything recorded for one enrolment in a class the caller leads."""

    async def open_next_steps(self, scope: PortalTxScope) -> list[TeacherNextStep]:
        """Open next steps (observations and assessments) across the caller's classes."""

    # ─── rubrics and project assessment ─────────────────────────────────────

    async def list_rubrics(self, scope: PortalTxScope, include_history: bool) -> list[Rubric]:
        """Rubrics the caller may use: latest version of each family, or every version."""

    async def get_rubric(self, scope: PortalTxScope, rubric_id: uuid.UUID) -> Rubric:
        """One rubric version with its criteria."""

    async def publish_rubric(self, scope: PortalTxScope, draft: RubricDraft) -> uuid.UUID:
        """Publish a new rubric, or the next version of an existing family."""

    async def record_assessment(self, scope: PortalTxScope, draft: AssessmentDraft) -> uuid.UUID:
        """Record a validated project assessment; returns its id."""

    async def get_assessment(
        self, scope: PortalTxScope, assessment_id: uuid.UUID
    ) -> ProjectAssessment:
        """One assessment in a class the caller leads."""

    async def close_assessment_next_step(
        self,
        scope: PortalTxScope,
        assessment_id: uuid.UUID,
        status: NextStepStatus,
        note: str | None,
    ) -> uuid.UUID:
        """Close an assessment's open next step; returns its enrolment id."""

    async def recent_assessments(self, scope: PortalTxScope) -> list[AssessmentSummary]:
        """Recent assessments across the caller's classes, newest first."""
