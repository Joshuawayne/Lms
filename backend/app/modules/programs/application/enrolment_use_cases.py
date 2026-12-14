"""Use cases for class administration and enrolling admitted learners.

Each use case validates the request first, so obvious mistakes never reach the database, and then
delegates to the repository, where the same rules are enforced again under row locks.
"""

from __future__ import annotations

import uuid
from dataclasses import replace
from datetime import date

from app.modules.people.application.ports import PortalTxScope
from app.modules.programs.application.enrolment_ports import (
    ClassEnrolmentRepositoryPort,
    CreateClassInput,
    EnrolApplicationInput,
    UpdateClassInput,
)
from app.modules.programs.application.errors import (
    ClassEnrolmentNotFoundError,
    ClassEnrolmentValidationError,
)
from app.modules.programs.domain.enrolment import (
    MIN_REASON_LENGTH,
    Enrolment,
    ProgramClass,
    ProgramClassDetail,
    ProgramClassListing,
    TeacherOption,
)

_NAME_MIN, _NAME_MAX = 2, 120
_SCHEDULE_MAX = 500
_NOTES_MAX = 1000
_REASON_MAX = 500


def _clean(value: str | None) -> str | None:
    if value is None:
        return None
    stripped = value.strip()
    return stripped or None


def _validate_class_fields(
    *,
    name: str,
    schedule_notes: str | None,
    starts_on: date | None,
    ends_on: date | None,
    capacity: int | None,
) -> None:
    if not _NAME_MIN <= len(name.strip()) <= _NAME_MAX:
        raise ClassEnrolmentValidationError(
            f"Class name must be {_NAME_MIN} to {_NAME_MAX} characters."
        )
    if schedule_notes is not None and len(schedule_notes) > _SCHEDULE_MAX:
        raise ClassEnrolmentValidationError(
            f"Schedule notes must be at most {_SCHEDULE_MAX} characters."
        )
    if starts_on is not None and ends_on is not None and ends_on < starts_on:
        raise ClassEnrolmentValidationError("The class end date cannot be before its start date.")
    if capacity is not None and capacity < 1:
        raise ClassEnrolmentValidationError("Capacity must be at least 1, or left empty for none.")


def _validate_reason(reason: str | None, label: str) -> None:
    if reason is None:
        return
    if not MIN_REASON_LENGTH <= len(reason) <= _REASON_MAX:
        raise ClassEnrolmentValidationError(
            f"{label} must be {MIN_REASON_LENGTH} to {_REASON_MAX} characters."
        )


class ListProgramClassesUseCase:
    def __init__(self, repository: ClassEnrolmentRepositoryPort) -> None:
        self._repository = repository

    async def execute(self, scope: PortalTxScope, program_id: uuid.UUID) -> ProgramClassListing:
        listing = await self._repository.list_program_classes(scope, program_id)
        if listing is None:
            raise ClassEnrolmentNotFoundError(f"Program '{program_id}' was not found.")
        return listing


class GetClassDetailUseCase:
    def __init__(self, repository: ClassEnrolmentRepositoryPort) -> None:
        self._repository = repository

    async def execute(self, scope: PortalTxScope, class_id: uuid.UUID) -> ProgramClassDetail:
        detail = await self._repository.get_class_detail(scope, class_id)
        if detail is None:
            raise ClassEnrolmentNotFoundError(f"Class '{class_id}' was not found.")
        return detail


class CreateClassUseCase:
    """Create a class under a program. A lead teacher is optional and can be set later."""

    def __init__(self, repository: ClassEnrolmentRepositoryPort) -> None:
        self._repository = repository

    async def execute(self, scope: PortalTxScope, data: CreateClassInput) -> ProgramClass:
        cleaned = replace(
            data, name=data.name.strip(), schedule_notes=_clean(data.schedule_notes)
        )
        _validate_class_fields(
            name=cleaned.name,
            schedule_notes=cleaned.schedule_notes,
            starts_on=cleaned.starts_on,
            ends_on=cleaned.ends_on,
            capacity=cleaned.capacity,
        )
        return await self._repository.create_class(scope, cleaned)


class UpdateClassUseCase:
    """Edit a class, including its lifecycle status. Final statuses are enforced in storage."""

    def __init__(self, repository: ClassEnrolmentRepositoryPort) -> None:
        self._repository = repository

    async def execute(self, scope: PortalTxScope, data: UpdateClassInput) -> ProgramClass:
        cleaned = replace(
            data, name=data.name.strip(), schedule_notes=_clean(data.schedule_notes)
        )
        _validate_class_fields(
            name=cleaned.name,
            schedule_notes=cleaned.schedule_notes,
            starts_on=cleaned.starts_on,
            ends_on=cleaned.ends_on,
            capacity=cleaned.capacity,
        )
        return await self._repository.update_class(scope, cleaned)


class EnrolApplicationUseCase:
    """Place the learner from an approved, profile-matched application into a class.

    Retrying with the same application and class returns the existing enrolment. Over capacity,
    the repository raises CapacityReachedError unless an override reason is supplied.
    """

    def __init__(self, repository: ClassEnrolmentRepositoryPort) -> None:
        self._repository = repository

    async def execute(self, scope: PortalTxScope, data: EnrolApplicationInput) -> Enrolment:
        notes = _clean(data.notes)
        reason = _clean(data.capacity_override_reason)
        if notes is not None and len(notes) > _NOTES_MAX:
            raise ClassEnrolmentValidationError(
                f"Enrolment notes must be at most {_NOTES_MAX} characters."
            )
        _validate_reason(reason, "The capacity override reason")
        return await self._repository.enrol_application(
            scope, replace(data, notes=notes, capacity_override_reason=reason)
        )


class WithdrawEnrolmentUseCase:
    """End a learner's seat in a class. The enrolment record and its history are kept."""

    def __init__(self, repository: ClassEnrolmentRepositoryPort) -> None:
        self._repository = repository

    async def execute(
        self, scope: PortalTxScope, enrolment_id: uuid.UUID, reason: str
    ) -> Enrolment:
        cleaned = _clean(reason)
        if cleaned is None:
            raise ClassEnrolmentValidationError("A withdrawal reason is required.")
        _validate_reason(cleaned, "The withdrawal reason")
        return await self._repository.withdraw_enrolment(scope, enrolment_id, cleaned)


class ListEnrolmentsUseCase:
    def __init__(self, repository: ClassEnrolmentRepositoryPort) -> None:
        self._repository = repository

    async def execute(
        self,
        scope: PortalTxScope,
        *,
        application_id: uuid.UUID | None = None,
        learner_profile_id: uuid.UUID | None = None,
        class_id: uuid.UUID | None = None,
    ) -> list[Enrolment]:
        if application_id is None and learner_profile_id is None and class_id is None:
            raise ClassEnrolmentValidationError(
                "Filter enrolments by application_id, learner_profile_id or class_id."
            )
        return await self._repository.list_enrolments(
            scope,
            application_id=application_id,
            learner_profile_id=learner_profile_id,
            class_id=class_id,
        )


class ListEligibleTeachersUseCase:
    def __init__(self, repository: ClassEnrolmentRepositoryPort) -> None:
        self._repository = repository

    async def execute(
        self, scope: PortalTxScope, program_id: uuid.UUID | None = None
    ) -> list[TeacherOption]:
        return await self._repository.list_eligible_teachers(scope, program_id)
