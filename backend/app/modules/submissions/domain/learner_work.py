"""A learner's own work: drafts, handing in, checking answers, and learning events (pure)."""

from __future__ import annotations

import re
import uuid
from dataclasses import dataclass
from datetime import date, datetime
from enum import StrEnum
from typing import Any

MAX_EVENTS = 50
MAX_ELAPSED_MS = 86_400_000
BLOCK_ID = re.compile(r"^[a-z0-9][a-z0-9_-]{0,39}$")
LESSON_CATEGORIES = frozenset({"lesson", "interactive_video"})


class LearnerWorkError(ValueError):
    pass


class ClientEvent(StrEnum):
    """Events the learner's browser may report. The server records the rest itself."""

    ACTIVITY_OPENED = "activity_opened"
    ANSWER_CHANGED = "answer_changed"
    HINT_OPENED = "hint_opened"
    FEEDBACK_VIEWED = "feedback_viewed"


@dataclass(frozen=True, slots=True)
class LearningEvent:
    event_type: str
    assignment_id: uuid.UUID | None = None
    block_id: str | None = None
    correct: bool | None = None
    elapsed_ms: int | None = None

    def as_json(self) -> dict[str, Any]:
        return {
            "event_type": self.event_type,
            "assignment_id": str(self.assignment_id) if self.assignment_id else None,
            "block_id": self.block_id,
            "correct": self.correct,
            "elapsed_ms": self.elapsed_ms,
        }


def validate_client_events(raw: list[dict[str, Any]]) -> list[LearningEvent]:
    if len(raw) > MAX_EVENTS:
        raise LearnerWorkError(f"Send up to {MAX_EVENTS} events at a time.")
    events: list[LearningEvent] = []
    for item in raw:
        try:
            kind = ClientEvent(str(item.get("event_type")))
        except ValueError as err:
            raise LearnerWorkError("Unknown event type.") from err
        block = item.get("block_id")
        if block is not None and (not isinstance(block, str) or not BLOCK_ID.match(block)):
            raise LearnerWorkError("Invalid block id.")
        elapsed = item.get("elapsed_ms")
        if elapsed is not None and (
            not isinstance(elapsed, int)
            or isinstance(elapsed, bool)
            or not 0 <= elapsed <= MAX_ELAPSED_MS
        ):
            raise LearnerWorkError("Invalid elapsed time.")
        assignment = item.get("assignment_id")
        try:
            assignment_id = uuid.UUID(str(assignment)) if assignment else None
        except ValueError as err:
            raise LearnerWorkError("Invalid assignment id.") from err
        events.append(LearningEvent(kind.value, assignment_id, block, None, elapsed))
    return events


def validate_evidence_url(url: str | None) -> str | None:
    if url is None or not url.strip():
        return None
    cleaned = url.strip()
    if len(cleaned) > 500 or not re.match(r"^https?://\S+$", cleaned, re.IGNORECASE):
        raise LearnerWorkError("Links must start with http:// or https://.")
    return cleaned


@dataclass(frozen=True, slots=True)
class LearnerAssignmentSummary:
    assignment_id: str
    title: str
    class_name: str
    category: str
    due_on: date | None
    status: str
    created_at: datetime | None
    latest_attempt: int | None
    latest_status: str | None
    has_draft: bool

    @property
    def is_lesson(self) -> bool:
        return self.category in LESSON_CATEGORIES

    @property
    def state(self) -> str:
        """What the learner should understand at a glance."""
        if self.latest_status == "revision_requested":
            return "improve"
        if self.latest_status == "submitted":
            return "waiting"
        if self.latest_status == "reviewed":
            return "done"
        if self.status == "closed":
            return "closed"
        return "in_progress" if self.has_draft else "to_do"
