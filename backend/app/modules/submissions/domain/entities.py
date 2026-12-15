"""Assignments and submissions.

An assignment points at one exact published activity version for one class. A submission is one
learner's attempt; a revision request keeps every earlier attempt. Objective quiz checks are
computed for feedback only and are never stored as a score.
"""

from __future__ import annotations

import re
import uuid
from dataclasses import dataclass, field
from datetime import date, datetime
from enum import StrEnum
from typing import Any

from app.modules.activities.domain.blocks import (
    ActivityCategory,
    Block,
    BlockValidationError,
    check_answers,
    validate_answers,
)

TITLE_MIN, TITLE_MAX = 3, 120
INSTRUCTIONS_MAX = 2000
EVIDENCE_MAX = 2000
FEEDBACK_MIN, FEEDBACK_MAX = 5, 2000
NEXT_STEP_MAX = 300
URL = re.compile(r"^https?://[^\s]{3,490}$", re.IGNORECASE)


class SubmissionInputError(ValueError):
    pass


class AssignmentStatus(StrEnum):
    OPEN = "open"
    CLOSED = "closed"


class SubmissionStatus(StrEnum):
    SUBMITTED = "submitted"
    REVIEWED = "reviewed"
    REVISION_REQUESTED = "revision_requested"


class LearnerProgress(StrEnum):
    NOT_STARTED = "not_started"
    SUBMITTED = "submitted"
    REVIEWED = "reviewed"
    REVISION_REQUESTED = "revision_requested"


@dataclass(frozen=True, slots=True)
class AssignmentDraft:
    class_id: uuid.UUID
    activity_version_id: uuid.UUID
    title: str
    instructions: str | None
    due_on: date | None

    def validated(self, today: date) -> AssignmentDraft:
        title = (self.title or "").strip()
        if not TITLE_MIN <= len(title) <= TITLE_MAX:
            raise SubmissionInputError(
                f"The assignment title must be {TITLE_MIN}–{TITLE_MAX} characters."
            )
        instructions = (self.instructions or "").strip() or None
        if instructions is not None and len(instructions) > INSTRUCTIONS_MAX:
            raise SubmissionInputError(
                f"Instructions must be at most {INSTRUCTIONS_MAX} characters."
            )
        if self.due_on is not None and self.due_on < today:
            raise SubmissionInputError("The due date cannot be in the past.")
        return AssignmentDraft(
            self.class_id, self.activity_version_id, title, instructions, self.due_on
        )


@dataclass(frozen=True, slots=True)
class AssignmentSummary:
    id: uuid.UUID
    title: str
    instructions: str | None
    due_on: date | None
    status: AssignmentStatus
    created_at: datetime
    activity_id: uuid.UUID
    activity_version_id: uuid.UUID
    activity_version: int
    category: ActivityCategory
    active_learners: int
    submitted: int
    reviewed: int
    revision_requested: int

    @property
    def not_started(self) -> int:
        return max(
            self.active_learners - self.submitted - self.reviewed - self.revision_requested, 0
        )


@dataclass(frozen=True, slots=True)
class SubmissionDraft:
    evidence_note: str | None
    evidence_url: str | None
    answers: dict[str, Any] = field(default_factory=dict)

    def validated(self, blocks: tuple[Block, ...]) -> SubmissionDraft:
        note = (self.evidence_note or "").strip() or None
        url = (self.evidence_url or "").strip() or None
        if note is not None and len(note) > EVIDENCE_MAX:
            raise SubmissionInputError(
                f"The evidence note must be at most {EVIDENCE_MAX} characters."
            )
        if url is not None and not URL.match(url):
            raise SubmissionInputError("The evidence link must start with http:// or https://.")
        try:
            answers = validate_answers(blocks, self.answers)
        except BlockValidationError as err:
            raise SubmissionInputError(str(err)) from err
        if note is None and url is None and not answers:
            raise SubmissionInputError("Record some evidence: a note, a link or answers.")
        return SubmissionDraft(note, url, answers)


@dataclass(frozen=True, slots=True)
class ReviewDecision:
    decision: SubmissionStatus
    feedback: str
    next_step: str | None

    def validated(self) -> ReviewDecision:
        if self.decision is SubmissionStatus.SUBMITTED:
            raise SubmissionInputError("Decide: reviewed, or revision requested.")
        feedback = (self.feedback or "").strip()
        if not FEEDBACK_MIN <= len(feedback) <= FEEDBACK_MAX:
            raise SubmissionInputError(
                "Give specific feedback: name what worked and one concrete improvement."
            )
        next_step = (self.next_step or "").strip() or None
        if next_step is not None and len(next_step) > NEXT_STEP_MAX:
            raise SubmissionInputError(f"The next step must be at most {NEXT_STEP_MAX} characters.")
        return ReviewDecision(self.decision, feedback, next_step)


@dataclass(frozen=True, slots=True)
class SubmissionAttempt:
    id: uuid.UUID
    attempt: int
    status: SubmissionStatus
    evidence_note: str | None
    evidence_url: str | None
    answers: dict[str, Any]
    submitted_at: datetime
    feedback: str | None
    next_step: str | None
    reviewed_at: datetime | None
    reviewed_by: str | None


@dataclass(frozen=True, slots=True)
class LearnerAttempts:
    enrolment_id: uuid.UUID
    learner_name: str
    attempts: tuple[SubmissionAttempt, ...]  # newest first

    @property
    def progress(self) -> LearnerProgress:
        if not self.attempts:
            return LearnerProgress.NOT_STARTED
        return LearnerProgress(self.attempts[0].status.value)


@dataclass(frozen=True, slots=True)
class ReviewBoard:
    id: uuid.UUID
    class_id: uuid.UUID
    class_name: str
    title: str
    instructions: str | None
    due_on: date | None
    status: AssignmentStatus
    created_at: datetime
    activity_id: uuid.UUID
    activity_version_id: uuid.UUID
    activity_version: int
    activity_title: str
    category: ActivityCategory
    blocks: tuple[Block, ...]
    learners: tuple[LearnerAttempts, ...]

    def answer_checks(self, attempt: SubmissionAttempt) -> dict[str, Any]:
        return check_answers(self.blocks, attempt.answers)
