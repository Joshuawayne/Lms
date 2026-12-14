"""In-memory class and enrolment repository mirroring the PostgreSQL functions' rules.

Used by unit tests and local wiring without a database. Seed programs, approved applications and
teachers through the public ``add_*`` helpers.
"""

from __future__ import annotations

import uuid
from dataclasses import dataclass, replace
from datetime import UTC, datetime

from app.modules.people.application.ports import PortalTxScope
from app.modules.programs.application.enrolment_ports import (
    ClassEnrolmentRepositoryPort,
    CreateClassInput,
    EnrolApplicationInput,
    UpdateClassInput,
)
from app.modules.programs.application.errors import (
    CapacityReachedError,
    ClassEnrolmentConflictError,
    ClassEnrolmentNotFoundError,
    ClassEnrolmentValidationError,
)
from app.modules.programs.domain.enrolment import (
    ClassStatus,
    Enrolment,
    EnrolmentStatus,
    ProgramClass,
    ProgramClassDetail,
    ProgramClassListing,
    TeacherOption,
    can_change_class_status,
    is_final_class_status,
    is_full,
    is_meaningful_reason,
)


@dataclass
class _Program:
    id: uuid.UUID
    title: str
    max_enrolments: int | None


@dataclass
class _Application:
    id: uuid.UUID
    program_id: uuid.UUID
    status: str
    matched_learner_profile_id: uuid.UUID | None
    learner_name: str


@dataclass
class _Teacher:
    account_id: uuid.UUID
    email: str
    display_name: str | None
    program_id: uuid.UUID | None


class InMemoryClassEnrolmentRepository(ClassEnrolmentRepositoryPort):
    def __init__(self) -> None:
        self.programs: dict[uuid.UUID, _Program] = {}
        self.applications: dict[uuid.UUID, _Application] = {}
        self.teachers: dict[uuid.UUID, _Teacher] = {}
        self.classes: dict[uuid.UUID, ProgramClass] = {}
        self.enrolments: dict[uuid.UUID, Enrolment] = {}
        self.events: list[tuple[uuid.UUID, str, dict[str, object]]] = []

    # ─── seeding helpers ────────────────────────────────────────────────

    def add_program(self, title: str, max_enrolments: int | None = None) -> uuid.UUID:
        program_id = uuid.uuid4()
        self.programs[program_id] = _Program(program_id, title, max_enrolments)
        return program_id

    def add_application(
        self,
        program_id: uuid.UUID,
        *,
        status: str = "approved",
        matched_learner_profile_id: uuid.UUID | None = None,
        learner_name: str = "Test Learner",
    ) -> uuid.UUID:
        application_id = uuid.uuid4()
        self.applications[application_id] = _Application(
            application_id, program_id, status, matched_learner_profile_id, learner_name
        )
        return application_id

    def add_teacher(
        self, email: str, *, program_id: uuid.UUID | None = None, display_name: str | None = None
    ) -> uuid.UUID:
        account_id = uuid.uuid4()
        self.teachers[account_id] = _Teacher(account_id, email, display_name, program_id)
        return account_id

    # ─── helpers ────────────────────────────────────────────────────────

    def _active_in_class(self, class_id: uuid.UUID) -> int:
        return sum(
            1
            for e in self.enrolments.values()
            if e.class_id == class_id and e.status == EnrolmentStatus.ACTIVE
        )

    def _active_in_program(self, program_id: uuid.UUID) -> int:
        return sum(
            1
            for e in self.enrolments.values()
            if e.program_id == program_id and e.status == EnrolmentStatus.ACTIVE
        )

    def _with_counts(self, program_class: ProgramClass) -> ProgramClass:
        teacher = (
            self.teachers.get(program_class.lead_teacher_account_id)
            if program_class.lead_teacher_account_id
            else None
        )
        return replace(
            program_class,
            active_enrolment_count=self._active_in_class(program_class.id),
            lead_teacher_email=teacher.email if teacher else None,
        )

    def _assert_teacher(self, account_id: uuid.UUID | None, program_id: uuid.UUID) -> None:
        if account_id is None:
            return
        teacher = self.teachers.get(account_id)
        if teacher is None or teacher.program_id not in (None, program_id):
            raise ClassEnrolmentValidationError(
                "Lead teacher must be an active account with an active teacher role "
                "for this program."
            )

    def _assert_unique_name(
        self, program_id: uuid.UUID, name: str, exclude: uuid.UUID | None = None
    ) -> None:
        for c in self.classes.values():
            if (
                c.program_id == program_id
                and c.id != exclude
                and c.name.strip().lower() == name.strip().lower()
            ):
                raise ClassEnrolmentConflictError(
                    "Class name conflict: this program already has a class with that name."
                )

    # ─── port ───────────────────────────────────────────────────────────

    async def list_program_classes(
        self, scope: PortalTxScope, program_id: uuid.UUID
    ) -> ProgramClassListing | None:
        program = self.programs.get(program_id)
        if program is None:
            return None
        classes = sorted(
            (self._with_counts(c) for c in self.classes.values() if c.program_id == program_id),
            key=lambda c: (c.starts_on is None, c.starts_on, c.name.lower()),
        )
        return ProgramClassListing(
            program_id=program.id,
            program_title=program.title,
            program_capacity=program.max_enrolments,
            program_active_enrolment_count=self._active_in_program(program_id),
            classes=tuple(classes),
        )

    async def get_class_detail(
        self, scope: PortalTxScope, class_id: uuid.UUID
    ) -> ProgramClassDetail | None:
        program_class = self.classes.get(class_id)
        if program_class is None:
            return None
        program = self.programs[program_class.program_id]
        roster = sorted(
            (e for e in self.enrolments.values() if e.class_id == class_id),
            key=lambda e: (e.status != EnrolmentStatus.ACTIVE, e.learner_name or ""),
        )
        return ProgramClassDetail(
            program_class=self._with_counts(program_class),
            program_title=program.title,
            program_capacity=program.max_enrolments,
            program_active_enrolment_count=self._active_in_program(program.id),
            roster=tuple(roster),
        )

    async def create_class(self, scope: PortalTxScope, data: CreateClassInput) -> ProgramClass:
        if data.program_id not in self.programs:
            raise ClassEnrolmentNotFoundError(f"Program {data.program_id} not found.")
        self._assert_teacher(data.lead_teacher_account_id, data.program_id)
        self._assert_unique_name(data.program_id, data.name)
        now = datetime.now(UTC)
        program_class = ProgramClass(
            id=uuid.uuid4(),
            program_id=data.program_id,
            name=data.name,
            schedule_notes=data.schedule_notes,
            starts_on=data.starts_on,
            ends_on=data.ends_on,
            capacity=data.capacity,
            lead_teacher_account_id=data.lead_teacher_account_id,
            status=ClassStatus.PLANNED,
            created_at=now,
            updated_at=now,
        )
        self.classes[program_class.id] = program_class
        self.events.append((program_class.id, "created", {"actor": scope.account_id}))
        return self._with_counts(program_class)

    async def update_class(self, scope: PortalTxScope, data: UpdateClassInput) -> ProgramClass:
        current = self.classes.get(data.class_id)
        if current is None:
            raise ClassEnrolmentNotFoundError(f"Class {data.class_id} not found.")
        if current.updated_at != data.expected_updated_at:
            raise ClassEnrolmentConflictError(
                "Class update conflict: the class was changed by someone else. "
                "Reload and try again."
            )
        if is_final_class_status(current.status):
            raise ClassEnrolmentValidationError(
                f"Class is {current.status.value} and can no longer be changed."
            )
        if not can_change_class_status(current.status, data.status):
            raise ClassEnrolmentValidationError(
                f"Class status cannot move from {current.status.value} to {data.status.value}."
            )
        self._assert_teacher(data.lead_teacher_account_id, current.program_id)
        self._assert_unique_name(current.program_id, data.name, exclude=current.id)
        updated = replace(
            current,
            name=data.name,
            schedule_notes=data.schedule_notes,
            starts_on=data.starts_on,
            ends_on=data.ends_on,
            capacity=data.capacity,
            lead_teacher_account_id=data.lead_teacher_account_id,
            status=data.status,
            updated_at=datetime.now(UTC),
        )
        self.classes[current.id] = updated
        self.events.append((current.id, "updated", {"to_status": data.status.value}))
        return self._with_counts(updated)

    async def enrol_application(
        self, scope: PortalTxScope, data: EnrolApplicationInput
    ) -> Enrolment:
        app = self.applications.get(data.application_id)
        if app is None:
            raise ClassEnrolmentNotFoundError(f"Application {data.application_id} not found.")
        existing = next(
            (e for e in self.enrolments.values() if e.application_id == data.application_id),
            None,
        )
        if existing is not None:
            if existing.class_id == data.class_id:
                return existing
            raise ClassEnrolmentConflictError(
                "Enrolment conflict: this application is already enrolled in a different class."
            )
        if app.status != "approved":
            raise ClassEnrolmentValidationError(
                f"Only approved applications can be enrolled (current status: {app.status})."
            )
        if app.matched_learner_profile_id is None:
            raise ClassEnrolmentValidationError(
                "Application must be matched to a learner profile before enrolment."
            )
        program_class = self.classes.get(data.class_id)
        if program_class is None:
            raise ClassEnrolmentNotFoundError(f"Class {data.class_id} not found.")
        if program_class.program_id != app.program_id:
            raise ClassEnrolmentValidationError(
                "The class belongs to a different program than the application."
            )
        if not program_class.accepts_enrolments:
            raise ClassEnrolmentValidationError(
                f"Class is {program_class.status.value} and is not accepting enrolments."
            )
        if any(
            e.learner_profile_id == app.matched_learner_profile_id
            and e.class_id == data.class_id
            and e.status == EnrolmentStatus.ACTIVE
            for e in self.enrolments.values()
        ):
            raise ClassEnrolmentConflictError(
                "Enrolment conflict: this learner is already actively enrolled in the class."
            )
        program = self.programs[app.program_id]
        class_active = self._active_in_class(data.class_id)
        program_active = self._active_in_program(app.program_id)
        over = is_full(class_active, program_class.capacity) or is_full(
            program_active, program.max_enrolments
        )
        if over and not is_meaningful_reason(data.capacity_override_reason):
            raise CapacityReachedError(
                f"Capacity reached: class {class_active}/{program_class.capacity or 'unlimited'}, "
                f"program {program_active}/{program.max_enrolments or 'unlimited'}. Record a "
                "reason of at least 5 characters to enrol over capacity."
            )
        enrolment = Enrolment(
            id=uuid.uuid4(),
            learner_profile_id=app.matched_learner_profile_id,
            program_id=app.program_id,
            class_id=data.class_id,
            application_id=app.id,
            status=EnrolmentStatus.ACTIVE,
            notes=data.notes,
            capacity_override_reason=data.capacity_override_reason if over else None,
            enrolled_at=datetime.now(UTC),
            enrolled_by_account_id=scope.account_id,
            withdrawn_at=None,
            withdrawal_reason=None,
            learner_name=app.learner_name,
            class_name=program_class.name,
        )
        self.enrolments[enrolment.id] = enrolment
        self.events.append((enrolment.id, "enrolled", {"class_id": data.class_id}))
        if over:
            self.events.append(
                (enrolment.id, "capacity_overridden", {"reason": data.capacity_override_reason})
            )
        return enrolment

    async def withdraw_enrolment(
        self, scope: PortalTxScope, enrolment_id: uuid.UUID, reason: str
    ) -> Enrolment:
        current = self.enrolments.get(enrolment_id)
        if current is None:
            raise ClassEnrolmentNotFoundError(f"Enrolment {enrolment_id} not found.")
        if current.status == EnrolmentStatus.WITHDRAWN:
            return current
        if current.status != EnrolmentStatus.ACTIVE:
            raise ClassEnrolmentValidationError(
                f"Only active enrolments can be withdrawn (current status: {current.status.value})."
            )
        updated = replace(
            current,
            status=EnrolmentStatus.WITHDRAWN,
            withdrawn_at=datetime.now(UTC),
            withdrawal_reason=reason,
        )
        self.enrolments[enrolment_id] = updated
        self.events.append((enrolment_id, "withdrawn", {"reason": reason}))
        return updated

    async def list_enrolments(
        self,
        scope: PortalTxScope,
        *,
        application_id: uuid.UUID | None = None,
        learner_profile_id: uuid.UUID | None = None,
        class_id: uuid.UUID | None = None,
    ) -> list[Enrolment]:
        items = [
            e
            for e in self.enrolments.values()
            if (application_id is None or e.application_id == application_id)
            and (learner_profile_id is None or e.learner_profile_id == learner_profile_id)
            and (class_id is None or e.class_id == class_id)
        ]
        return sorted(items, key=lambda e: e.enrolled_at, reverse=True)

    async def list_eligible_teachers(
        self, scope: PortalTxScope, program_id: uuid.UUID | None = None
    ) -> list[TeacherOption]:
        return sorted(
            (
                TeacherOption(t.account_id, t.email, t.display_name)
                for t in self.teachers.values()
                if t.program_id is None or t.program_id == program_id
            ),
            key=lambda t: t.email,
        )
