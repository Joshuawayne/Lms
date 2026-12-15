"""Private teacher reflections on their own practice.

Only the author can read or change a reflection — not administrators, not other teachers — and
reflections never feed reports. The prompts follow a simple structured cycle (what happened, what
to change, who needs what next) so a two-minute note after a session is still useful later.
"""

from __future__ import annotations

import uuid
from dataclasses import dataclass
from datetime import date, datetime
from enum import StrEnum

WORKED_MAX = 2000
CHANGE_MAX = 2000
NOTES_MAX = 4000
MIN_CONTENT = 3


class ReflectionKind(StrEnum):
    SESSION = "session"
    LEARNER_SUPPORT = "learner_support"
    GENERAL = "general"


@dataclass(frozen=True, slots=True)
class ReflectionPrompts:
    kind: ReflectionKind
    label: str
    what_worked: str
    what_to_change: str
    notes: str


PROMPTS: dict[ReflectionKind, ReflectionPrompts] = {
    ReflectionKind.SESSION: ReflectionPrompts(
        ReflectionKind.SESSION,
        "After a session",
        "What worked — and what did learners do that showed it?",
        "What will I change or try next session?",
        "Who needs something different next time, and what?",
    ),
    ReflectionKind.LEARNER_SUPPORT: ReflectionPrompts(
        ReflectionKind.LEARNER_SUPPORT,
        "Supporting a learner",
        "What support did I try, and how did they respond?",
        "What will I try next, or keep doing?",
        "Anything to remember (private to me)",
    ),
    ReflectionKind.GENERAL: ReflectionPrompts(
        ReflectionKind.GENERAL,
        "My teaching",
        "What is going well?",
        "What do I want to improve or experiment with?",
        "Notes",
    ),
}


class ReflectionInputError(ValueError):
    """A reflection draft does not meet the agreed rules."""


def _clean(value: str | None) -> str | None:
    if value is None:
        return None
    stripped = value.strip()
    return stripped or None


@dataclass(frozen=True, slots=True)
class ReflectionDraft:
    kind: ReflectionKind
    what_worked: str | None
    what_to_change: str | None
    notes: str | None
    class_id: uuid.UUID | None = None
    session_id: uuid.UUID | None = None
    enrolment_id: uuid.UUID | None = None

    def validated(self) -> ReflectionDraft:
        worked, change, notes = (
            _clean(self.what_worked),
            _clean(self.what_to_change),
            _clean(self.notes),
        )
        for label, value, limit in (
            ("The first answer", worked, WORKED_MAX),
            ("The second answer", change, CHANGE_MAX),
            ("Notes", notes, NOTES_MAX),
        ):
            if value is not None and len(value) > limit:
                raise ReflectionInputError(f"{label} must be at most {limit} characters.")
        if len((worked or "") + (change or "") + (notes or "")) < MIN_CONTENT:
            raise ReflectionInputError("Write at least a few words in one of the boxes.")
        if self.kind is ReflectionKind.SESSION and self.session_id is None:
            raise ReflectionInputError("A session reflection needs a session.")
        if self.kind is ReflectionKind.LEARNER_SUPPORT and self.enrolment_id is None:
            raise ReflectionInputError("A learner-support reflection needs a learner.")
        if self.kind is ReflectionKind.GENERAL and (self.session_id or self.enrolment_id):
            raise ReflectionInputError(
                "A general reflection is not linked to a session or learner."
            )
        if self.kind is not ReflectionKind.SESSION and self.session_id is not None:
            raise ReflectionInputError("Only a session reflection can link a session.")
        if self.kind is not ReflectionKind.LEARNER_SUPPORT and self.enrolment_id is not None:
            raise ReflectionInputError("Only a learner-support reflection can link a learner.")
        return ReflectionDraft(
            self.kind,
            worked,
            change,
            notes,
            self.class_id,
            self.session_id,
            self.enrolment_id,
        )


@dataclass(frozen=True, slots=True)
class Reflection:
    id: uuid.UUID
    kind: ReflectionKind
    class_id: uuid.UUID | None
    class_name: str | None
    session_id: uuid.UUID | None
    session_on: date | None
    session_topic: str | None
    enrolment_id: uuid.UUID | None
    learner_name: str | None
    reflected_on: date
    what_worked: str | None
    what_to_change: str | None
    notes: str | None
    archived_at: datetime | None
    created_at: datetime
    updated_at: datetime


@dataclass(frozen=True, slots=True)
class SessionToReflect:
    session_id: uuid.UUID
    class_id: uuid.UUID
    class_name: str
    scheduled_on: date
    topic: str | None


# How far back held sessions without a reflection are offered as prompts.
REFLECT_WINDOW_DAYS = 14
