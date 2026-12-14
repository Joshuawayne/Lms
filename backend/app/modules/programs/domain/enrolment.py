"""Classes and enrolments: where an admitted learner is actually placed.

An approved application records an admissions decision only. A learner occupies a seat when an
administrator enrols them in a class (a teachable group) of the same program. These objects carry
no HTTP or database knowledge; the database enforces the same rules again under row locks.
"""

from __future__ import annotations

import uuid
from dataclasses import dataclass
from datetime import date, datetime
from enum import StrEnum


class ClassStatus(StrEnum):
    """Lifecycle of a class. COMPLETED and CANCELLED are final."""

    PLANNED = "planned"
    ACTIVE = "active"
    COMPLETED = "completed"
    CANCELLED = "cancelled"


class EnrolmentStatus(StrEnum):
    """Lifecycle of a learner's seat in a class."""

    ACTIVE = "active"
    WITHDRAWN = "withdrawn"
    COMPLETED = "completed"


# Allowed moves between different statuses; staying in the same status is always allowed.
CLASS_STATUS_TRANSITIONS: dict[ClassStatus, frozenset[ClassStatus]] = {
    ClassStatus.PLANNED: frozenset({ClassStatus.ACTIVE, ClassStatus.CANCELLED}),
    ClassStatus.ACTIVE: frozenset({ClassStatus.COMPLETED, ClassStatus.CANCELLED}),
    ClassStatus.COMPLETED: frozenset(),
    ClassStatus.CANCELLED: frozenset(),
}

ENROLLABLE_CLASS_STATUSES = frozenset({ClassStatus.PLANNED, ClassStatus.ACTIVE})
MIN_REASON_LENGTH = 5


def is_final_class_status(status: ClassStatus) -> bool:
    """Completed and cancelled classes can no longer be edited or enrolled into."""
    return not CLASS_STATUS_TRANSITIONS[status]


def can_change_class_status(current: ClassStatus, target: ClassStatus) -> bool:
    """Whether a class may move from ``current`` to ``target``."""
    return target == current or target in CLASS_STATUS_TRANSITIONS[current]


def is_full(active_count: int, capacity: int | None) -> bool:
    """A NULL capacity means no limit."""
    return capacity is not None and active_count >= capacity


def is_meaningful_reason(reason: str | None) -> bool:
    """Override and withdrawal reasons must say something (at least five characters)."""
    return reason is not None and len(reason.strip()) >= MIN_REASON_LENGTH


@dataclass(frozen=True)
class ProgramClass:
    """A teachable group under a program, with its own optional capacity and lead teacher."""

    id: uuid.UUID
    program_id: uuid.UUID
    name: str
    schedule_notes: str | None
    starts_on: date | None
    ends_on: date | None
    capacity: int | None
    lead_teacher_account_id: uuid.UUID | None
    status: ClassStatus
    created_at: datetime
    updated_at: datetime
    lead_teacher_email: str | None = None
    active_enrolment_count: int = 0

    @property
    def is_full(self) -> bool:
        return is_full(self.active_enrolment_count, self.capacity)

    @property
    def accepts_enrolments(self) -> bool:
        return self.status in ENROLLABLE_CLASS_STATUSES


@dataclass(frozen=True)
class Enrolment:
    """One learner's seat in one class of a program."""

    id: uuid.UUID
    learner_profile_id: uuid.UUID
    program_id: uuid.UUID
    class_id: uuid.UUID
    application_id: uuid.UUID | None
    status: EnrolmentStatus
    notes: str | None
    capacity_override_reason: str | None
    enrolled_at: datetime
    enrolled_by_account_id: uuid.UUID | None
    withdrawn_at: datetime | None
    withdrawal_reason: str | None
    learner_name: str | None = None
    class_name: str | None = None


@dataclass(frozen=True)
class ProgramClassListing:
    """A program's classes plus the program-wide capacity picture."""

    program_id: uuid.UUID
    program_title: str
    program_capacity: int | None
    program_active_enrolment_count: int
    classes: tuple[ProgramClass, ...]

    @property
    def program_is_full(self) -> bool:
        return is_full(self.program_active_enrolment_count, self.program_capacity)


@dataclass(frozen=True)
class ProgramClassDetail:
    """A class with its program context and full roster (active and past enrolments)."""

    program_class: ProgramClass
    program_title: str
    program_capacity: int | None
    program_active_enrolment_count: int
    roster: tuple[Enrolment, ...]


@dataclass(frozen=True)
class TeacherOption:
    """An account that may be assigned as a class's lead teacher."""

    account_id: uuid.UUID
    email: str
    display_name: str | None
