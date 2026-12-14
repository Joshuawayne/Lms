"""Repository contract for class and enrolment administration.

Runs under the restricted ``lms_portal`` role with the caller's transaction-local RLS scope, so
every call takes the ``PortalTxScope`` resolved by the API layer.
"""

from __future__ import annotations

import uuid
from dataclasses import dataclass
from datetime import date, datetime
from typing import Protocol

from app.modules.people.application.ports import PortalTxScope
from app.modules.programs.domain.enrolment import (
    ClassStatus,
    Enrolment,
    ProgramClass,
    ProgramClassDetail,
    ProgramClassListing,
    TeacherOption,
)


@dataclass(frozen=True)
class CreateClassInput:
    program_id: uuid.UUID
    name: str
    schedule_notes: str | None = None
    starts_on: date | None = None
    ends_on: date | None = None
    capacity: int | None = None
    lead_teacher_account_id: uuid.UUID | None = None


@dataclass(frozen=True)
class UpdateClassInput:
    """Full replacement of a class's editable fields, guarded by ``expected_updated_at``."""

    class_id: uuid.UUID
    expected_updated_at: datetime
    name: str
    schedule_notes: str | None
    starts_on: date | None
    ends_on: date | None
    capacity: int | None
    lead_teacher_account_id: uuid.UUID | None
    status: ClassStatus


@dataclass(frozen=True)
class EnrolApplicationInput:
    application_id: uuid.UUID
    class_id: uuid.UUID
    notes: str | None = None
    capacity_override_reason: str | None = None


class ClassEnrolmentRepositoryPort(Protocol):
    async def list_program_classes(
        self, scope: PortalTxScope, program_id: uuid.UUID
    ) -> ProgramClassListing | None: ...

    async def get_class_detail(
        self, scope: PortalTxScope, class_id: uuid.UUID
    ) -> ProgramClassDetail | None: ...

    async def create_class(self, scope: PortalTxScope, data: CreateClassInput) -> ProgramClass: ...

    async def update_class(self, scope: PortalTxScope, data: UpdateClassInput) -> ProgramClass: ...

    async def enrol_application(
        self, scope: PortalTxScope, data: EnrolApplicationInput
    ) -> Enrolment: ...

    async def withdraw_enrolment(
        self, scope: PortalTxScope, enrolment_id: uuid.UUID, reason: str
    ) -> Enrolment: ...

    async def list_enrolments(
        self,
        scope: PortalTxScope,
        *,
        application_id: uuid.UUID | None = None,
        learner_profile_id: uuid.UUID | None = None,
        class_id: uuid.UUID | None = None,
    ) -> list[Enrolment]: ...

    async def list_eligible_teachers(
        self, scope: PortalTxScope, program_id: uuid.UUID | None = None
    ) -> list[TeacherOption]: ...
