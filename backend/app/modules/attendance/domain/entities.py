"""Class sessions and attendance: when and where learning evidence happened.

Growth model: attendance is context, not judgment. It never produces a score and must not be used
to infer a learner's values or character. "Not recorded" (no record) is kept distinct from
"absent", so missing data reads as uncertainty rather than as a learner's choice.
"""

from __future__ import annotations

import uuid
from dataclasses import dataclass
from datetime import date, datetime, time, timedelta
from enum import StrEnum

MAX_SESSIONS_PER_SCHEDULE = 60


class SessionStatus(StrEnum):
    SCHEDULED = "scheduled"
    HELD = "held"
    CANCELLED = "cancelled"


class AttendanceStatus(StrEnum):
    PRESENT = "present"
    LATE = "late"
    ABSENT = "absent"
    EXCUSED = "excused"


def weekly_dates(first: date, until: date | None) -> list[date]:
    """The first date, then the same weekday every week up to and including ``until``."""
    if until is None:
        return [first]
    dates: list[date] = []
    current = first
    while current <= until:
        dates.append(current)
        current += timedelta(days=7)
    return dates


@dataclass(frozen=True)
class AttendanceCounts:
    present: int = 0
    late: int = 0
    absent: int = 0
    excused: int = 0
    active_roster: int = 0

    @property
    def recorded(self) -> int:
        return self.present + self.late + self.absent + self.excused

    @property
    def not_recorded(self) -> int:
        return max(self.active_roster - self.recorded, 0)


@dataclass(frozen=True)
class ClassSession:
    id: uuid.UUID
    class_id: uuid.UUID
    scheduled_on: date
    starts_at: time | None
    ends_at: time | None
    topic: str | None
    status: SessionStatus
    cancellation_reason: str | None
    created_at: datetime
    updated_at: datetime
    counts: AttendanceCounts = AttendanceCounts()


@dataclass(frozen=True)
class SessionListing:
    class_id: uuid.UUID
    class_name: str
    class_status: str
    sessions: tuple[ClassSession, ...]


@dataclass(frozen=True)
class RegisterEntry:
    """One learner's line in a session register."""

    enrolment_id: uuid.UUID
    learner_profile_id: uuid.UUID
    learner_name: str
    enrolment_status: str
    status: AttendanceStatus | None  # None = not recorded
    note: str | None
    recorded_at: datetime | None
    previous_status: AttendanceStatus | None  # at the class's previous held session

    @property
    def recap_suggested(self) -> bool:
        """Explainable hint: the learner was recorded absent at the previous held session.

        A prompt to offer a short recap, not a judgment. It appears only when that evidence exists.
        """
        return self.previous_status == AttendanceStatus.ABSENT


@dataclass(frozen=True)
class SessionRegister:
    session: ClassSession
    class_name: str
    program_id: uuid.UUID
    entries: tuple[RegisterEntry, ...]


@dataclass(frozen=True)
class AttendanceEntry:
    enrolment_id: uuid.UUID
    status: AttendanceStatus
    note: str | None = None


@dataclass(frozen=True)
class TeacherClassSummary:
    """A class on the teacher's "My classes" page, with what needs their attention."""

    class_id: uuid.UUID
    class_name: str
    program_id: uuid.UUID
    program_title: str
    class_status: str
    schedule_notes: str | None
    starts_on: date | None
    ends_on: date | None
    active_learners: int
    next_session_id: uuid.UUID | None
    next_session_on: date | None
    next_session_starts_at: time | None
    registers_to_take: int
