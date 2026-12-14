"""Request and response contracts for sessions and attendance."""

from __future__ import annotations

import uuid
from datetime import date, datetime, time
from typing import Literal, Self

from pydantic import BaseModel, ConfigDict, Field, model_validator

from app.modules.attendance.domain.entities import (
    ClassSession,
    RegisterEntry,
    SessionListing,
    SessionRegister,
)

AttendanceStatusValue = Literal["present", "late", "absent", "excused"]
SessionStatusValue = Literal["scheduled", "held", "cancelled"]


class ScheduleSessionsRequest(BaseModel):
    """Schedule one session, or the same weekday every week until repeat_weekly_until."""

    model_config = ConfigDict(extra="forbid")

    first_date: date
    repeat_weekly_until: date | None = None
    starts_at: time | None = None
    ends_at: time | None = None
    topic: str | None = Field(default=None, max_length=200)

    @model_validator(mode="after")
    def ordered(self) -> Self:
        if self.repeat_weekly_until and self.repeat_weekly_until < self.first_date:
            raise ValueError("repeat_weekly_until cannot be before first_date")
        if self.starts_at and self.ends_at and self.ends_at <= self.starts_at:
            raise ValueError("ends_at must be after starts_at")
        return self


class CancelSessionRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    reason: str = Field(..., min_length=5, max_length=500)


class AttendanceEntryRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    enrolment_id: uuid.UUID
    status: AttendanceStatusValue
    note: str | None = Field(default=None, max_length=300)


class RecordAttendanceRequest(BaseModel):
    """Learners not listed stay 'not recorded'."""

    model_config = ConfigDict(extra="forbid")

    entries: list[AttendanceEntryRequest] = Field(..., min_length=1, max_length=200)


class AttendanceCountsResponse(BaseModel):
    present: int
    late: int
    absent: int
    excused: int
    recorded: int
    not_recorded: int
    active_roster: int


class ClassSessionResponse(BaseModel):
    id: uuid.UUID
    class_id: uuid.UUID
    scheduled_on: date
    starts_at: time | None = None
    ends_at: time | None = None
    topic: str | None = None
    status: SessionStatusValue
    cancellation_reason: str | None = None
    counts: AttendanceCountsResponse
    created_at: datetime
    updated_at: datetime

    @classmethod
    def from_domain(cls, entity: ClassSession) -> ClassSessionResponse:
        c = entity.counts
        return cls(
            id=entity.id,
            class_id=entity.class_id,
            scheduled_on=entity.scheduled_on,
            starts_at=entity.starts_at,
            ends_at=entity.ends_at,
            topic=entity.topic,
            status=entity.status.value,
            cancellation_reason=entity.cancellation_reason,
            counts=AttendanceCountsResponse(
                present=c.present,
                late=c.late,
                absent=c.absent,
                excused=c.excused,
                recorded=c.recorded,
                not_recorded=c.not_recorded,
                active_roster=c.active_roster,
            ),
            created_at=entity.created_at,
            updated_at=entity.updated_at,
        )


class SessionListResponse(BaseModel):
    class_id: uuid.UUID
    class_name: str
    class_status: str
    items: list[ClassSessionResponse]

    @classmethod
    def from_domain(cls, entity: SessionListing) -> SessionListResponse:
        return cls(
            class_id=entity.class_id,
            class_name=entity.class_name,
            class_status=entity.class_status,
            items=[ClassSessionResponse.from_domain(s) for s in entity.sessions],
        )


class ScheduleSessionsResponse(BaseModel):
    requested: int
    created: int
    skipped: int
    items: list[ClassSessionResponse]


class RegisterEntryResponse(BaseModel):
    enrolment_id: uuid.UUID
    learner_profile_id: uuid.UUID
    learner_name: str
    enrolment_status: str
    status: AttendanceStatusValue | None = Field(
        default=None, description="null means not recorded (never treated as absent)"
    )
    note: str | None = None
    recorded_at: datetime | None = None
    previous_status: AttendanceStatusValue | None = None
    recap_suggested: bool = Field(
        description="Recorded absent at the class's previous held session: offer a short recap"
    )

    @classmethod
    def from_domain(cls, entity: RegisterEntry) -> RegisterEntryResponse:
        return cls(
            enrolment_id=entity.enrolment_id,
            learner_profile_id=entity.learner_profile_id,
            learner_name=entity.learner_name,
            enrolment_status=entity.enrolment_status,
            status=entity.status.value if entity.status else None,
            note=entity.note,
            recorded_at=entity.recorded_at,
            previous_status=entity.previous_status.value if entity.previous_status else None,
            recap_suggested=entity.recap_suggested,
        )


class SessionRegisterResponse(BaseModel):
    session: ClassSessionResponse
    class_name: str
    program_id: uuid.UUID
    entries: list[RegisterEntryResponse]
    changed: int | None = Field(default=None, description="Records changed by this save")

    @classmethod
    def from_domain(
        cls, entity: SessionRegister, changed: int | None = None
    ) -> SessionRegisterResponse:
        return cls(
            session=ClassSessionResponse.from_domain(entity.session),
            class_name=entity.class_name,
            program_id=entity.program_id,
            entries=[RegisterEntryResponse.from_domain(e) for e in entity.entries],
            changed=changed,
        )
