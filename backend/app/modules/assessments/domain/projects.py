"""Versioned rubrics and practical project assessment.

Each criterion is judged on its own, on the example scale Beginning / Developing / Achieving /
Exceeding (plan.md; final descriptors still need agreement and are not KICD descriptors). A
criterion without a rating was not assessed. Nothing here adds levels up: there is no total,
average or overall grade, and project performance stays separate from competencies and values.
"""

from __future__ import annotations

import uuid
from dataclasses import dataclass
from datetime import date, datetime
from enum import StrEnum

from app.modules.assessments.domain.observations import NextStepStatus, ObservationInputError

MAX_CRITERIA = 12
TITLE_MIN, TITLE_MAX = 3, 120
CRITERION_LABEL_MIN, CRITERION_LABEL_MAX = 2, 80
LOOK_FOR_MIN, LOOK_FOR_MAX = 3, 300
COMMENT_MAX = 300
FEEDBACK_MAX = 1000
NOTE_MAX = 500
CONTRIBUTION_MIN = 5
NEXT_STEP_MIN, NEXT_STEP_MAX = 3, 300


class RubricLevel(StrEnum):
    BEGINNING = "beginning"
    DEVELOPING = "developing"
    ACHIEVING = "achieving"
    EXCEEDING = "exceeding"


LEVEL_LABELS: dict[RubricLevel, str] = {
    RubricLevel.BEGINNING: "Beginning",
    RubricLevel.DEVELOPING: "Developing",
    RubricLevel.ACHIEVING: "Achieving",
    RubricLevel.EXCEEDING: "Exceeding",
}


def _clean(value: str | None) -> str | None:
    if value is None:
        return None
    stripped = value.strip()
    return stripped or None


def _check_length(label: str, value: str | None, low: int, high: int) -> None:
    if value is None or not low <= len(value) <= high:
        raise ObservationInputError(f"{label} must be {low}–{high} characters.")


@dataclass(frozen=True, slots=True)
class RubricCriterion:
    id: uuid.UUID
    position: int
    label: str
    look_for: str


@dataclass(frozen=True, slots=True)
class Rubric:
    id: uuid.UUID
    family_id: uuid.UUID
    version: int
    title: str
    description: str | None
    created_at: datetime
    created_by: str | None
    criteria: tuple[RubricCriterion, ...]
    is_latest: bool = True


@dataclass(frozen=True, slots=True)
class CriterionDraft:
    label: str
    look_for: str


@dataclass(frozen=True, slots=True)
class RubricDraft:
    title: str
    description: str | None
    criteria: tuple[CriterionDraft, ...]
    based_on: uuid.UUID | None = None  # publish as the next version of this rubric's family

    def validated(self) -> RubricDraft:
        title = (self.title or "").strip()
        _check_length("The rubric title", title, TITLE_MIN, TITLE_MAX)
        description = _clean(self.description)
        if description is not None and len(description) > NOTE_MAX:
            raise ObservationInputError(f"The description must be at most {NOTE_MAX} characters.")
        if not 1 <= len(self.criteria) <= MAX_CRITERIA:
            raise ObservationInputError(f"A rubric needs 1–{MAX_CRITERIA} criteria.")
        criteria: list[CriterionDraft] = []
        seen: set[str] = set()
        for item in self.criteria:
            label = (item.label or "").strip()
            look_for = (item.look_for or "").strip()
            _check_length("A criterion name", label, CRITERION_LABEL_MIN, CRITERION_LABEL_MAX)
            _check_length("“What to look for”", look_for, LOOK_FOR_MIN, LOOK_FOR_MAX)
            if label.casefold() in seen:
                raise ObservationInputError(f"The criterion '{label}' appears twice.")
            seen.add(label.casefold())
            criteria.append(CriterionDraft(label, look_for))
        return RubricDraft(title, description, tuple(criteria), self.based_on)


@dataclass(frozen=True, slots=True)
class RatingDraft:
    criterion_id: uuid.UUID
    level: RubricLevel
    comment: str | None = None


@dataclass(frozen=True, slots=True)
class AssessmentDraft:
    enrolment_id: uuid.UUID
    rubric_id: uuid.UUID
    session_id: uuid.UUID | None
    project_title: str
    ratings: tuple[RatingDraft, ...]
    group_project: bool = False
    contribution: str | None = None
    overall_feedback: str | None = None
    evidence_note: str | None = None
    next_step: str | None = None

    def validated(self) -> AssessmentDraft:
        title = (self.project_title or "").strip()
        _check_length("The project title", title, TITLE_MIN, TITLE_MAX)
        if not self.ratings:
            raise ObservationInputError("Rate at least one criterion; leave the rest not assessed.")
        ids = [r.criterion_id for r in self.ratings]
        if len(ids) != len(set(ids)):
            raise ObservationInputError("Each criterion can be rated once.")
        ratings: list[RatingDraft] = []
        for r in self.ratings:
            comment = _clean(r.comment)
            if comment is not None and len(comment) > COMMENT_MAX:
                raise ObservationInputError(
                    f"A criterion comment must be at most {COMMENT_MAX} characters."
                )
            ratings.append(RatingDraft(r.criterion_id, r.level, comment))
        contribution = _clean(self.contribution)
        if self.group_project and (contribution is None or len(contribution) < CONTRIBUTION_MIN):
            raise ObservationInputError(
                "For a group project, describe this learner's own contribution."
            )
        if contribution is not None and len(contribution) > NOTE_MAX:
            raise ObservationInputError(f"The contribution must be at most {NOTE_MAX} characters.")
        feedback = _clean(self.overall_feedback)
        if feedback is not None and len(feedback) > FEEDBACK_MAX:
            raise ObservationInputError(f"Feedback must be at most {FEEDBACK_MAX} characters.")
        evidence = _clean(self.evidence_note)
        if evidence is not None and len(evidence) > NOTE_MAX:
            raise ObservationInputError(f"Evidence must be at most {NOTE_MAX} characters.")
        next_step = _clean(self.next_step)
        if next_step is not None and not NEXT_STEP_MIN <= len(next_step) <= NEXT_STEP_MAX:
            raise ObservationInputError(
                f"A next step must be {NEXT_STEP_MIN}–{NEXT_STEP_MAX} characters."
            )
        return AssessmentDraft(
            enrolment_id=self.enrolment_id,
            rubric_id=self.rubric_id,
            session_id=self.session_id,
            project_title=title,
            ratings=tuple(ratings),
            group_project=self.group_project,
            contribution=contribution if self.group_project else None,
            overall_feedback=feedback,
            evidence_note=evidence,
            next_step=next_step,
        )


@dataclass(frozen=True, slots=True)
class CriterionResult:
    criterion_id: uuid.UUID
    position: int
    label: str
    look_for: str
    level: RubricLevel | None  # None = not assessed
    comment: str | None


@dataclass(frozen=True, slots=True)
class ProjectAssessment:
    id: uuid.UUID
    enrolment_id: uuid.UUID
    learner_name: str
    class_id: uuid.UUID
    class_name: str
    session_id: uuid.UUID | None
    assessed_on: date
    project_title: str
    group_project: bool
    contribution: str | None
    overall_feedback: str | None
    evidence_note: str | None
    next_step: str | None
    next_step_status: NextStepStatus | None
    follow_up_note: str | None
    followed_up_at: datetime | None
    recorded_at: datetime
    recorded_by: str | None
    rubric_id: uuid.UUID
    rubric_family_id: uuid.UUID
    rubric_version: int
    rubric_title: str
    criteria: tuple[CriterionResult, ...]

    @property
    def rated(self) -> int:
        return sum(1 for c in self.criteria if c.level is not None)


@dataclass(frozen=True, slots=True)
class AssessmentSummary:
    id: uuid.UUID
    enrolment_id: uuid.UUID
    learner_name: str
    class_id: uuid.UUID
    class_name: str
    project_title: str
    assessed_on: date
    rubric_title: str
    rubric_version: int
    rated: int
    criteria: int
    next_step_status: NextStepStatus | None
