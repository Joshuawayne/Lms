"""Unit tests for scheduling, the register rules and the recap hint."""

from __future__ import annotations

import asyncio
import uuid
from datetime import UTC, date, datetime, time
from typing import Any

import pytest

from app.modules.attendance.application.ports import (
    AttendanceNotFoundError,
    AttendanceValidationError,
)
from app.modules.attendance.application.use_cases import (
    CancelSessionUseCase,
    GetSessionRegisterUseCase,
    RecordAttendanceUseCase,
    ScheduleSessionsInput,
    ScheduleSessionsUseCase,
)
from app.modules.attendance.domain.entities import (
    AttendanceCounts,
    AttendanceEntry,
    AttendanceStatus,
    ClassSession,
    RegisterEntry,
    SessionListing,
    SessionRegister,
    SessionStatus,
    weekly_dates,
)
from app.modules.people.application.ports import PortalTxScope

SCOPE = PortalTxScope(
    account_id=uuid.uuid4(),
    supabase_user_id=uuid.uuid4(),
    session_token_hash="unit",
    account_email="admin@jjengacode.test",
)


def _session(day: date, session_id: uuid.UUID | None = None) -> ClassSession:
    now = datetime.now(UTC)
    return ClassSession(
        id=session_id or uuid.uuid4(),
        class_id=uuid.uuid4(),
        scheduled_on=day,
        starts_at=None,
        ends_at=None,
        topic=None,
        status=SessionStatus.SCHEDULED,
        cancellation_reason=None,
        created_at=now,
        updated_at=now,
    )


class FakeRepository:
    """Records calls; mimics 'existing slots are skipped' for scheduling."""

    def __init__(self) -> None:
        self.existing: set[date] = set()
        self.recorded: list[AttendanceEntry] = []
        self.cancel_reason: str | None = None
        self.session_id = uuid.uuid4()

    async def list_class_sessions(self, scope: Any, class_id: uuid.UUID) -> SessionListing | None:
        return None

    async def schedule_sessions(
        self, scope: Any, class_id: uuid.UUID, dates: list[date], *args: Any
    ) -> list[ClassSession]:
        new = [d for d in dates if d not in self.existing]
        self.existing.update(new)
        return [_session(d) for d in new]

    async def cancel_session(self, scope: Any, session_id: uuid.UUID, reason: str) -> ClassSession:
        self.cancel_reason = reason
        return _session(date.today(), session_id)

    async def get_register(self, scope: Any, session_id: uuid.UUID) -> SessionRegister | None:
        if session_id != self.session_id:
            return None
        return SessionRegister(
            session=_session(date.today(), session_id),
            class_name="Group",
            program_id=uuid.uuid4(),
            entries=(),
        )

    async def record_attendance(
        self, scope: Any, session_id: uuid.UUID, entries: list[AttendanceEntry]
    ) -> int:
        self.recorded = entries
        return len(entries)


def _entry(
    previous: AttendanceStatus | None, status: AttendanceStatus | None = None
) -> RegisterEntry:
    return RegisterEntry(
        enrolment_id=uuid.uuid4(),
        learner_profile_id=uuid.uuid4(),
        learner_name="Test Learner",
        enrolment_status="active",
        status=status,
        note=None,
        recorded_at=None,
        previous_status=previous,
    )


def test_weekly_dates_and_counts() -> None:
    assert weekly_dates(date(2027, 1, 9), None) == [date(2027, 1, 9)]
    assert weekly_dates(date(2027, 1, 9), date(2027, 1, 30)) == [
        date(2027, 1, 9),
        date(2027, 1, 16),
        date(2027, 1, 23),
        date(2027, 1, 30),
    ]
    assert weekly_dates(date(2027, 1, 9), date(2027, 1, 15)) == [date(2027, 1, 9)]
    counts = AttendanceCounts(present=3, late=1, absent=1, excused=0, active_roster=7)
    assert counts.recorded == 5
    assert counts.not_recorded == 2


def test_recap_hint_needs_evidence_of_absence() -> None:
    assert _entry(AttendanceStatus.ABSENT).recap_suggested
    # Not recorded last time is uncertainty, not absence: no hint.
    assert not _entry(None).recap_suggested
    assert not _entry(AttendanceStatus.EXCUSED).recap_suggested
    assert not _entry(AttendanceStatus.LATE).recap_suggested


def test_schedule_weekly_reports_skipped_slots_and_validates() -> None:
    repo = FakeRepository()
    use_case = ScheduleSessionsUseCase(repo)  # type: ignore[arg-type]
    data = ScheduleSessionsInput(
        class_id=uuid.uuid4(),
        first_date=date(2027, 1, 9),
        repeat_weekly_until=date(2027, 1, 23),
        starts_at=time(9),
        ends_at=time(12),
        topic="  Loops  ",
    )
    first = asyncio.run(use_case.execute(SCOPE, data))
    assert (first.requested, len(first.created), first.skipped) == (3, 3, 0)
    retry = asyncio.run(use_case.execute(SCOPE, data))
    assert (retry.requested, len(retry.created), retry.skipped) == (3, 0, 3)

    with pytest.raises(AttendanceValidationError, match="end time"):
        asyncio.run(
            use_case.execute(
                SCOPE,
                ScheduleSessionsInput(
                    class_id=uuid.uuid4(),
                    first_date=date(2027, 1, 9),
                    starts_at=time(12),
                    ends_at=time(9),
                ),
            )
        )
    with pytest.raises(AttendanceValidationError, match="at most 60"):
        asyncio.run(
            use_case.execute(
                SCOPE,
                ScheduleSessionsInput(
                    class_id=uuid.uuid4(),
                    first_date=date(2027, 1, 1),
                    repeat_weekly_until=date(2028, 6, 1),
                ),
            )
        )


def test_record_attendance_rejects_duplicates_and_trims_notes() -> None:
    repo = FakeRepository()
    use_case = RecordAttendanceUseCase(repo)  # type: ignore[arg-type]
    learner = uuid.uuid4()
    with pytest.raises(AttendanceValidationError, match="at least one"):
        asyncio.run(use_case.execute(SCOPE, repo.session_id, []))
    with pytest.raises(AttendanceValidationError, match="only once"):
        asyncio.run(
            use_case.execute(
                SCOPE,
                repo.session_id,
                [
                    AttendanceEntry(learner, AttendanceStatus.PRESENT),
                    AttendanceEntry(learner, AttendanceStatus.ABSENT),
                ],
            )
        )
    changed, register = asyncio.run(
        use_case.execute(
            SCOPE, repo.session_id, [AttendanceEntry(learner, AttendanceStatus.LATE, "  Bus  ")]
        )
    )
    assert changed == 1 and register.class_name == "Group"
    assert repo.recorded[0].note == "Bus"
    with pytest.raises(AttendanceNotFoundError):
        asyncio.run(GetSessionRegisterUseCase(repo).execute(SCOPE, uuid.uuid4()))  # type: ignore[arg-type]


def test_cancel_requires_a_reason() -> None:
    repo = FakeRepository()
    use_case = CancelSessionUseCase(repo)  # type: ignore[arg-type]
    with pytest.raises(AttendanceValidationError, match="reason"):
        asyncio.run(use_case.execute(SCOPE, uuid.uuid4(), " no "))
    asyncio.run(use_case.execute(SCOPE, uuid.uuid4(), "  Public holiday "))
    assert repo.cancel_reason == "Public holiday"
