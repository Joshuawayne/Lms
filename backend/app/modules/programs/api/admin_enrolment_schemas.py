"""Request and response contracts for administrator class and enrolment endpoints."""

from __future__ import annotations

import uuid
from datetime import date, datetime
from typing import Literal, Self

from pydantic import BaseModel, ConfigDict, Field, model_validator

from app.modules.programs.domain.enrolment import (
    Enrolment,
    ProgramClass,
    ProgramClassDetail,
    ProgramClassListing,
    TeacherOption,
)

ClassStatusValue = Literal["planned", "active", "completed", "cancelled"]


class _ClassFields(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str = Field(..., min_length=2, max_length=120)
    schedule_notes: str | None = Field(default=None, max_length=500)
    starts_on: date | None = None
    ends_on: date | None = None
    capacity: int | None = Field(default=None, ge=1, le=32767)
    lead_teacher_account_id: uuid.UUID | None = None

    @model_validator(mode="after")
    def dates_in_order(self) -> Self:
        if self.starts_on and self.ends_on and self.ends_on < self.starts_on:
            raise ValueError("ends_on cannot be before starts_on")
        return self


class CreateProgramClassRequest(_ClassFields):
    """Create a class under a program. New classes start as 'planned'."""


class UpdateProgramClassRequest(_ClassFields):
    """Replace a class's editable fields. Send expected_updated_at from the last read."""

    expected_updated_at: datetime
    status: ClassStatusValue


class EnrolApplicationRequest(BaseModel):
    """Place the learner from an approved application into a class of the same program."""

    model_config = ConfigDict(extra="forbid")

    class_id: uuid.UUID
    notes: str | None = Field(default=None, max_length=1000)
    capacity_override_reason: str | None = Field(default=None, max_length=500)


class WithdrawEnrolmentRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    reason: str = Field(..., min_length=5, max_length=500)


class ProgramClassResponse(BaseModel):
    id: uuid.UUID
    program_id: uuid.UUID
    name: str
    schedule_notes: str | None = None
    starts_on: date | None = None
    ends_on: date | None = None
    capacity: int | None = None
    lead_teacher_account_id: uuid.UUID | None = None
    lead_teacher_email: str | None = None
    status: ClassStatusValue
    active_enrolment_count: int
    is_full: bool
    accepts_enrolments: bool
    created_at: datetime
    updated_at: datetime

    @classmethod
    def from_domain(cls, entity: ProgramClass) -> ProgramClassResponse:
        return cls(
            id=entity.id,
            program_id=entity.program_id,
            name=entity.name,
            schedule_notes=entity.schedule_notes,
            starts_on=entity.starts_on,
            ends_on=entity.ends_on,
            capacity=entity.capacity,
            lead_teacher_account_id=entity.lead_teacher_account_id,
            lead_teacher_email=entity.lead_teacher_email,
            status=entity.status.value,
            active_enrolment_count=entity.active_enrolment_count,
            is_full=entity.is_full,
            accepts_enrolments=entity.accepts_enrolments,
            created_at=entity.created_at,
            updated_at=entity.updated_at,
        )


class ProgramClassListResponse(BaseModel):
    program_id: uuid.UUID
    program_title: str
    program_capacity: int | None = None
    program_active_enrolment_count: int
    program_is_full: bool
    items: list[ProgramClassResponse]

    @classmethod
    def from_domain(cls, entity: ProgramClassListing) -> ProgramClassListResponse:
        return cls(
            program_id=entity.program_id,
            program_title=entity.program_title,
            program_capacity=entity.program_capacity,
            program_active_enrolment_count=entity.program_active_enrolment_count,
            program_is_full=entity.program_is_full,
            items=[ProgramClassResponse.from_domain(c) for c in entity.classes],
        )


class EnrolmentResponse(BaseModel):
    id: uuid.UUID
    learner_profile_id: uuid.UUID
    learner_name: str | None = None
    program_id: uuid.UUID
    class_id: uuid.UUID
    class_name: str | None = None
    application_id: uuid.UUID | None = None
    status: Literal["active", "withdrawn", "completed"]
    notes: str | None = None
    capacity_override_reason: str | None = None
    enrolled_at: datetime
    enrolled_by_account_id: uuid.UUID | None = None
    withdrawn_at: datetime | None = None
    withdrawal_reason: str | None = None

    @classmethod
    def from_domain(cls, entity: Enrolment) -> EnrolmentResponse:
        return cls(
            id=entity.id,
            learner_profile_id=entity.learner_profile_id,
            learner_name=entity.learner_name,
            program_id=entity.program_id,
            class_id=entity.class_id,
            class_name=entity.class_name,
            application_id=entity.application_id,
            status=entity.status.value,
            notes=entity.notes,
            capacity_override_reason=entity.capacity_override_reason,
            enrolled_at=entity.enrolled_at,
            enrolled_by_account_id=entity.enrolled_by_account_id,
            withdrawn_at=entity.withdrawn_at,
            withdrawal_reason=entity.withdrawal_reason,
        )


class EnrolmentListResponse(BaseModel):
    items: list[EnrolmentResponse]


class ProgramClassDetailResponse(BaseModel):
    program_class: ProgramClassResponse
    program_title: str
    program_capacity: int | None = None
    program_active_enrolment_count: int
    roster: list[EnrolmentResponse]

    @classmethod
    def from_domain(cls, entity: ProgramClassDetail) -> ProgramClassDetailResponse:
        return cls(
            program_class=ProgramClassResponse.from_domain(entity.program_class),
            program_title=entity.program_title,
            program_capacity=entity.program_capacity,
            program_active_enrolment_count=entity.program_active_enrolment_count,
            roster=[EnrolmentResponse.from_domain(e) for e in entity.roster],
        )


class TeacherOptionResponse(BaseModel):
    account_id: uuid.UUID
    email: str
    display_name: str | None = None

    @classmethod
    def from_domain(cls, entity: TeacherOption) -> TeacherOptionResponse:
        return cls(
            account_id=entity.account_id, email=entity.email, display_name=entity.display_name
        )


class TeacherOptionListResponse(BaseModel):
    items: list[TeacherOptionResponse]
