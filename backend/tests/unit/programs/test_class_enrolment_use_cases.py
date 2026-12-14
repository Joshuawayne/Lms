"""Unit tests for classes, enrolment of admitted learners and capacity overrides."""

from __future__ import annotations

import asyncio
import uuid
from collections.abc import Coroutine
from datetime import date, timedelta
from typing import Any

import pytest

from app.modules.people.application.ports import PortalTxScope
from app.modules.programs.application.enrolment_ports import (
    CreateClassInput,
    EnrolApplicationInput,
    UpdateClassInput,
)
from app.modules.programs.application.enrolment_use_cases import (
    CreateClassUseCase,
    EnrolApplicationUseCase,
    GetClassDetailUseCase,
    ListEligibleTeachersUseCase,
    ListEnrolmentsUseCase,
    ListProgramClassesUseCase,
    UpdateClassUseCase,
    WithdrawEnrolmentUseCase,
)
from app.modules.programs.application.errors import (
    CapacityReachedError,
    ClassEnrolmentConflictError,
    ClassEnrolmentNotFoundError,
    ClassEnrolmentValidationError,
)
from app.modules.programs.domain.enrolment import (
    ClassStatus,
    EnrolmentStatus,
    ProgramClass,
    can_change_class_status,
    is_full,
    is_meaningful_reason,
)
from app.modules.programs.infrastructure.enrolment_in_memory import (
    InMemoryClassEnrolmentRepository,
)


def _run[T](coro: Coroutine[Any, Any, T]) -> T:
    return asyncio.run(coro)


def _scope() -> PortalTxScope:
    return PortalTxScope(
        account_id=uuid.uuid4(),
        supabase_user_id=uuid.uuid4(),
        session_token_hash="unit-session",
        account_email="admin@jjengacode.test",
    )


def _create_class(
    repo: InMemoryClassEnrolmentRepository,
    scope: PortalTxScope,
    program_id: uuid.UUID,
    name: str = "Saturday Group A",
    capacity: int | None = None,
    teacher: uuid.UUID | None = None,
) -> ProgramClass:
    return _run(
        CreateClassUseCase(repo).execute(
            scope,
            CreateClassInput(
                program_id=program_id,
                name=name,
                capacity=capacity,
                lead_teacher_account_id=teacher,
            ),
        )
    )


def _enrol(
    repo: InMemoryClassEnrolmentRepository,
    scope: PortalTxScope,
    application_id: uuid.UUID,
    class_id: uuid.UUID,
    reason: str | None = None,
) -> Any:
    return _run(
        EnrolApplicationUseCase(repo).execute(
            scope,
            EnrolApplicationInput(
                application_id=application_id,
                class_id=class_id,
                capacity_override_reason=reason,
            ),
        )
    )


# ─── domain rules ───────────────────────────────────────────────────────────


def test_class_lifecycle_rules() -> None:
    assert can_change_class_status(ClassStatus.PLANNED, ClassStatus.ACTIVE)
    assert can_change_class_status(ClassStatus.PLANNED, ClassStatus.CANCELLED)
    assert can_change_class_status(ClassStatus.ACTIVE, ClassStatus.COMPLETED)
    assert can_change_class_status(ClassStatus.ACTIVE, ClassStatus.ACTIVE)
    assert not can_change_class_status(ClassStatus.PLANNED, ClassStatus.COMPLETED)
    assert not can_change_class_status(ClassStatus.ACTIVE, ClassStatus.PLANNED)
    assert not can_change_class_status(ClassStatus.CANCELLED, ClassStatus.ACTIVE)


def test_capacity_and_reason_rules() -> None:
    assert not is_full(5, None)
    assert not is_full(4, 5)
    assert is_full(5, 5)
    assert is_full(6, 5)
    assert not is_meaningful_reason(None)
    assert not is_meaningful_reason("  ok  ")
    assert is_meaningful_reason("Sibling already in group")


# ─── classes ────────────────────────────────────────────────────────────────


def test_create_and_list_classes_with_teacher_and_validation() -> None:
    repo = InMemoryClassEnrolmentRepository()
    scope = _scope()
    program_id = repo.add_program("Saturday Coding Club", max_enrolments=20)
    teacher = repo.add_teacher("trainer@jjengacode.test")
    other_program_teacher = repo.add_teacher("other@jjengacode.test", program_id=uuid.uuid4())

    created = _create_class(repo, scope, program_id, capacity=12, teacher=teacher)
    assert created.status == ClassStatus.PLANNED
    assert created.lead_teacher_email == "trainer@jjengacode.test"

    with pytest.raises(ClassEnrolmentConflictError):
        _create_class(repo, scope, program_id, name="  saturday group a ")
    with pytest.raises(ClassEnrolmentValidationError, match="teacher role"):
        _create_class(repo, scope, program_id, name="Group B", teacher=other_program_teacher)
    with pytest.raises(ClassEnrolmentValidationError, match="name"):
        _create_class(repo, scope, program_id, name=" x ")
    with pytest.raises(ClassEnrolmentValidationError, match="end date"):
        _run(
            CreateClassUseCase(repo).execute(
                scope,
                CreateClassInput(
                    program_id=program_id,
                    name="Backwards",
                    starts_on=date(2027, 2, 1),
                    ends_on=date(2027, 1, 1),
                ),
            )
        )
    with pytest.raises(ClassEnrolmentNotFoundError):
        _create_class(repo, scope, uuid.uuid4(), name="Nowhere")

    listing = _run(ListProgramClassesUseCase(repo).execute(scope, program_id))
    assert [c.name for c in listing.classes] == ["Saturday Group A"]
    assert listing.program_capacity == 20
    with pytest.raises(ClassEnrolmentNotFoundError):
        _run(ListProgramClassesUseCase(repo).execute(scope, uuid.uuid4()))

    teachers = _run(ListEligibleTeachersUseCase(repo).execute(scope, program_id))
    assert [t.email for t in teachers] == ["trainer@jjengacode.test"]


def test_update_class_enforces_lifecycle_and_optimistic_lock() -> None:
    repo = InMemoryClassEnrolmentRepository()
    scope = _scope()
    program_id = repo.add_program("Holiday Robotics")
    created = _create_class(repo, scope, program_id)

    def update(current: ProgramClass, status: ClassStatus, **changes: Any) -> ProgramClass:
        return _run(
            UpdateClassUseCase(repo).execute(
                scope,
                UpdateClassInput(
                    class_id=current.id,
                    expected_updated_at=changes.pop("expected", current.updated_at),
                    name=changes.pop("name", current.name),
                    schedule_notes=current.schedule_notes,
                    starts_on=current.starts_on,
                    ends_on=current.ends_on,
                    capacity=changes.pop("capacity", current.capacity),
                    lead_teacher_account_id=current.lead_teacher_account_id,
                    status=status,
                ),
            )
        )

    with pytest.raises(ClassEnrolmentValidationError, match="cannot move"):
        update(created, ClassStatus.COMPLETED)

    active = update(created, ClassStatus.ACTIVE, capacity=8)
    assert active.status == ClassStatus.ACTIVE and active.capacity == 8

    with pytest.raises(ClassEnrolmentConflictError, match="changed by someone else"):
        update(active, ClassStatus.ACTIVE, expected=created.updated_at - timedelta(seconds=1))

    completed = update(active, ClassStatus.COMPLETED)
    with pytest.raises(ClassEnrolmentValidationError, match="no longer be changed"):
        update(completed, ClassStatus.COMPLETED, name="Renamed")


# ─── enrolment ──────────────────────────────────────────────────────────────


def test_enrol_approved_application_is_idempotent_and_guarded() -> None:
    repo = InMemoryClassEnrolmentRepository()
    scope = _scope()
    program_id = repo.add_program("School Term Coding")
    group_a = _create_class(repo, scope, program_id, name="Group A")
    group_b = _create_class(repo, scope, program_id, name="Group B")
    learner_id = uuid.uuid4()
    app_id = repo.add_application(
        program_id, matched_learner_profile_id=learner_id, learner_name="Achieng Otieno"
    )

    enrolment = _enrol(repo, scope, app_id, group_a.id)
    assert enrolment.status == EnrolmentStatus.ACTIVE
    assert enrolment.learner_profile_id == learner_id
    assert enrolment.capacity_override_reason is None

    # Same application, same class: safe replay. Different class: conflict.
    assert _enrol(repo, scope, app_id, group_a.id).id == enrolment.id
    with pytest.raises(ClassEnrolmentConflictError, match="different class"):
        _enrol(repo, scope, app_id, group_b.id)

    under_review = repo.add_application(
        program_id, status="under_review", matched_learner_profile_id=uuid.uuid4()
    )
    with pytest.raises(ClassEnrolmentValidationError, match="Only approved"):
        _enrol(repo, scope, under_review, group_a.id)

    unmatched = repo.add_application(program_id)
    with pytest.raises(ClassEnrolmentValidationError, match="matched to a learner"):
        _enrol(repo, scope, unmatched, group_a.id)

    other_program = repo.add_program("Other Program")
    other_class = _create_class(repo, scope, other_program, name="Elsewhere")
    stray = repo.add_application(program_id, matched_learner_profile_id=uuid.uuid4())
    with pytest.raises(ClassEnrolmentValidationError, match="different program"):
        _enrol(repo, scope, stray, other_class.id)

    roster = _run(GetClassDetailUseCase(repo).execute(scope, group_a.id)).roster
    assert [e.learner_name for e in roster] == ["Achieng Otieno"]


def test_capacity_is_a_warning_that_needs_a_recorded_reason() -> None:
    repo = InMemoryClassEnrolmentRepository()
    scope = _scope()
    program_id = repo.add_program("Saturday Club", max_enrolments=None)
    small = _create_class(repo, scope, program_id, name="Small Group", capacity=1)
    first = repo.add_application(program_id, matched_learner_profile_id=uuid.uuid4())
    second = repo.add_application(program_id, matched_learner_profile_id=uuid.uuid4())

    _enrol(repo, scope, first, small.id)
    with pytest.raises(CapacityReachedError, match="Capacity reached: class 1/1"):
        _enrol(repo, scope, second, small.id)
    with pytest.raises(ClassEnrolmentValidationError, match="override reason"):
        _enrol(repo, scope, second, small.id, reason="ok")

    over = _enrol(repo, scope, second, small.id, reason="Twin of an enrolled learner")
    assert over.capacity_override_reason == "Twin of an enrolled learner"
    assert "capacity_overridden" in {event for _, event, _ in repo.events}


def test_program_capacity_also_triggers_the_warning() -> None:
    repo = InMemoryClassEnrolmentRepository()
    scope = _scope()
    program_id = repo.add_program("Holiday Camp", max_enrolments=1)
    group_a = _create_class(repo, scope, program_id, name="Morning")
    group_b = _create_class(repo, scope, program_id, name="Afternoon")
    first = repo.add_application(program_id, matched_learner_profile_id=uuid.uuid4())
    _enrol(repo, scope, first, group_a.id)
    with pytest.raises(CapacityReachedError, match="program 1/1"):
        _enrol(
            repo,
            scope,
            repo.add_application(program_id, matched_learner_profile_id=uuid.uuid4()),
            group_b.id,
        )


def test_cancelled_class_refuses_enrolment_and_withdrawal_frees_a_seat() -> None:
    repo = InMemoryClassEnrolmentRepository()
    scope = _scope()
    program_id = repo.add_program("Term Robotics")
    group = _create_class(repo, scope, program_id, name="Robotics 1", capacity=1)
    app_id = repo.add_application(program_id, matched_learner_profile_id=uuid.uuid4())
    enrolment = _enrol(repo, scope, app_id, group.id)

    with pytest.raises(ClassEnrolmentValidationError, match="reason"):
        _run(WithdrawEnrolmentUseCase(repo).execute(scope, enrolment.id, "  "))
    withdrawn = _run(
        WithdrawEnrolmentUseCase(repo).execute(scope, enrolment.id, "Family moved away")
    )
    assert withdrawn.status == EnrolmentStatus.WITHDRAWN
    assert withdrawn.withdrawal_reason == "Family moved away"
    # Replay is harmless.
    again = _run(WithdrawEnrolmentUseCase(repo).execute(scope, enrolment.id, "Second click"))
    assert again.withdrawal_reason == "Family moved away"

    # The seat is free again: no override needed for the next learner.
    nxt = repo.add_application(program_id, matched_learner_profile_id=uuid.uuid4())
    assert _enrol(repo, scope, nxt, group.id).capacity_override_reason is None

    cancelled = _run(
        UpdateClassUseCase(repo).execute(
            scope,
            UpdateClassInput(
                class_id=group.id,
                expected_updated_at=repo.classes[group.id].updated_at,
                name=group.name,
                schedule_notes=None,
                starts_on=None,
                ends_on=None,
                capacity=1,
                lead_teacher_account_id=None,
                status=ClassStatus.CANCELLED,
            ),
        )
    )
    assert cancelled.status == ClassStatus.CANCELLED
    late = repo.add_application(program_id, matched_learner_profile_id=uuid.uuid4())
    with pytest.raises(ClassEnrolmentValidationError, match="not accepting"):
        _enrol(repo, scope, late, group.id)


def test_list_enrolments_requires_a_filter() -> None:
    repo = InMemoryClassEnrolmentRepository()
    scope = _scope()
    with pytest.raises(ClassEnrolmentValidationError, match="Filter"):
        _run(ListEnrolmentsUseCase(repo).execute(scope))
    program_id = repo.add_program("Club")
    group = _create_class(repo, scope, program_id)
    app_id = repo.add_application(program_id, matched_learner_profile_id=uuid.uuid4())
    _enrol(repo, scope, app_id, group.id)
    found = _run(ListEnrolmentsUseCase(repo).execute(scope, application_id=app_id))
    assert len(found) == 1 and found[0].class_name == group.name
