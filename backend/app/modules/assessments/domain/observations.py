"""Observations: descriptive evidence about one learner, plus the next step agreed with them.

There is deliberately no rating field. An area with no observation is "not yet observed", which
is uncertainty, never a low judgment (docs/product/assessment-model.md).
"""

from __future__ import annotations

import uuid
from dataclasses import dataclass
from datetime import date, datetime
from enum import StrEnum
from typing import TYPE_CHECKING

from app.modules.assessments.domain.framework import FocusArea, ObservationDomain, find_focus

if TYPE_CHECKING:
    from app.modules.assessments.domain.projects import ProjectAssessment

OBSERVATION_MIN = 5
OBSERVATION_MAX = 1000
NOTE_MAX = 500
NEXT_STEP_MIN = 3
NEXT_STEP_MAX = 300
FOLLOW_UP_NOTE_MAX = 300


class NextStepStatus(StrEnum):
    OPEN = "open"
    DONE = "done"
    DROPPED = "dropped"


class ObservationInputError(ValueError):
    """A draft observation or follow-up does not meet the agreed rules."""


def _clean(value: str | None) -> str | None:
    if value is None:
        return None
    stripped = value.strip()
    return stripped or None


@dataclass(frozen=True, slots=True)
class ObservationDraft:
    """What a teacher submits. ``validated`` returns a normalised copy or raises."""

    enrolment_id: uuid.UUID
    session_id: uuid.UUID | None
    domain: ObservationDomain
    focus: str
    observation: str
    evidence_note: str | None = None
    feedback_given: str | None = None
    next_step: str | None = None

    def validated(self) -> ObservationDraft:
        if find_focus(self.domain, self.focus) is None:
            raise ObservationInputError(
                f"'{self.focus}' is not a {self.domain.value} focus in the framework."
            )
        observation = (self.observation or "").strip()
        if not OBSERVATION_MIN <= len(observation) <= OBSERVATION_MAX:
            raise ObservationInputError(
                f"Describe what you saw in {OBSERVATION_MIN}–{OBSERVATION_MAX} characters."
            )
        evidence = _clean(self.evidence_note)
        feedback = _clean(self.feedback_given)
        for label, value in (("Evidence", evidence), ("Feedback", feedback)):
            if value is not None and len(value) > NOTE_MAX:
                raise ObservationInputError(f"{label} must be at most {NOTE_MAX} characters.")
        next_step = _clean(self.next_step)
        if next_step is not None and not NEXT_STEP_MIN <= len(next_step) <= NEXT_STEP_MAX:
            raise ObservationInputError(
                f"A next step must be {NEXT_STEP_MIN}–{NEXT_STEP_MAX} characters."
            )
        return ObservationDraft(
            enrolment_id=self.enrolment_id,
            session_id=self.session_id,
            domain=self.domain,
            focus=self.focus,
            observation=observation,
            evidence_note=evidence,
            feedback_given=feedback,
            next_step=next_step,
        )


@dataclass(frozen=True, slots=True)
class Observation:
    id: uuid.UUID
    session_id: uuid.UUID | None
    observed_on: date
    domain: ObservationDomain
    focus: str
    observation: str
    evidence_note: str | None
    feedback_given: str | None
    next_step: str | None
    next_step_status: NextStepStatus | None
    follow_up_note: str | None
    followed_up_at: datetime | None
    recorded_at: datetime
    recorded_by: str | None

    @property
    def focus_area(self) -> FocusArea | None:
        return find_focus(self.domain, self.focus)


@dataclass(frozen=True, slots=True)
class AttendanceMark:
    """One held session since enrolment; ``status`` None means not recorded (not absent)."""

    session_id: uuid.UUID
    on: date
    topic: str | None
    status: str | None
    note: str | None


@dataclass(frozen=True, slots=True)
class LearnerGrowth:
    """Everything recorded for one learner in one class, in context. Names only, no contacts."""

    enrolment_id: uuid.UUID
    enrolment_status: str
    enrolled_on: date
    learner_name: str
    class_id: uuid.UUID
    class_name: str
    program_title: str
    attendance: tuple[AttendanceMark, ...]  # newest first
    observations: tuple[Observation, ...]  # newest first
    assessments: tuple[ProjectAssessment, ...] = ()  # newest first; project performance, kept apart
