"""Unit tests for observation commands and the learner growth view."""

from __future__ import annotations

import asyncio
import uuid
from datetime import UTC, date, datetime

import pytest

from app.modules.assessments.application.commands.observations import (
    CloseNextStepUseCase,
    RecordObservationUseCase,
)
from app.modules.assessments.application.ports import (
    ClassGrowthSnapshot,
    ObservationValidationError,
    TeacherNextStep,
)
from app.modules.assessments.application.queries.growth import (
    GetLearnerGrowthUseCase,
    evidence_from_growth,
)
from app.modules.assessments.domain.framework import (
    COMPETENCIES,
    ObservationDomain,
    find_focus,
)
from app.modules.assessments.domain.observations import (
    AttendanceMark,
    LearnerGrowth,
    NextStepStatus,
    Observation,
    ObservationDraft,
)
from app.modules.guidance.domain.rules import SuggestionKind
from app.modules.people.application.ports import PortalTxScope

SCOPE = PortalTxScope(
    account_id=uuid.uuid4(),
    supabase_user_id=uuid.uuid4(),
    session_token_hash="hash",
    account_email="otieno.trainer@jjengacode.test",
)
ENROLMENT = uuid.uuid4()
CLASS = uuid.uuid4()


def _mark(day: int, status: str | None) -> AttendanceMark:
    return AttendanceMark(uuid.uuid4(), date(2026, 12, day), None, status, None)


def _obs(
    day: int,
    *,
    focus: str = "critical_thinking_problem_solving",
    domain: ObservationDomain = ObservationDomain.COMPETENCY,
    next_step: str | None = None,
    status: NextStepStatus | None = None,
) -> Observation:
    return Observation(
        id=uuid.uuid4(),
        session_id=None,
        observed_on=date(2026, 12, day),
        domain=domain,
        focus=focus,
        observation="Tested one LED at a time to find the fault.",
        evidence_note=None,
        feedback_given=None,
        next_step=next_step,
        next_step_status=status,
        follow_up_note=None,
        followed_up_at=None,
        recorded_at=datetime(2026, 12, day, 10, tzinfo=UTC),
        recorded_by="Otieno",
    )


class FakeRepository:
    def __init__(self, growth: LearnerGrowth) -> None:
        self.growth = growth
        self.recorded: list[ObservationDraft] = []
        self.closed: list[tuple[uuid.UUID, NextStepStatus, str | None]] = []

    async def record_observation(self, scope: PortalTxScope, draft: ObservationDraft) -> uuid.UUID:
        self.recorded.append(draft)
        return uuid.uuid4()

    async def close_next_step(
        self,
        scope: PortalTxScope,
        observation_id: uuid.UUID,
        status: NextStepStatus,
        note: str | None,
    ) -> uuid.UUID:
        self.closed.append((observation_id, status, note))
        return self.growth.enrolment_id

    async def class_growth(self, scope: PortalTxScope, class_id: uuid.UUID) -> ClassGrowthSnapshot:
        raise NotImplementedError

    async def learner_growth(self, scope: PortalTxScope, enrolment_id: uuid.UUID) -> LearnerGrowth:
        return self.growth

    async def open_next_steps(self, scope: PortalTxScope) -> list[TeacherNextStep]:
        return []


def _growth(
    attendance: tuple[AttendanceMark, ...] = (), observations: tuple[Observation, ...] = ()
) -> LearnerGrowth:
    return LearnerGrowth(
        enrolment_id=ENROLMENT,
        enrolment_status="active",
        enrolled_on=date(2026, 11, 1),
        learner_name="Amani W.",
        class_id=CLASS,
        class_name="Saturday Club A",
        program_title="Saturday Coding Club",
        attendance=attendance,
        observations=observations,
    )


def _draft(**overrides: object) -> ObservationDraft:
    values: dict[str, object] = {
        "enrolment_id": ENROLMENT,
        "session_id": None,
        "domain": ObservationDomain.COMPETENCY,
        "focus": "creativity_imagination",
        "observation": "  Added a buzzer that sounds on red.  ",
        "evidence_note": "  ",
        "feedback_given": "You tested the buzzer before wiring it in.",
        "next_step": "  Add a pedestrian button  ",
    }
    values.update(overrides)
    return ObservationDraft(**values)  # type: ignore[arg-type]


def test_record_normalises_the_draft_and_returns_the_refreshed_view() -> None:
    repo = FakeRepository(_growth())
    _, view = asyncio.run(RecordObservationUseCase(repo).execute(SCOPE, _draft()))
    saved = repo.recorded[0]
    assert saved.observation == "Added a buzzer that sounds on red."
    assert saved.evidence_note is None
    assert saved.next_step == "Add a pedestrian button"
    assert view.growth.enrolment_id == ENROLMENT


@pytest.mark.parametrize(
    ("overrides", "message"),
    [
        ({"focus": "grit"}, "not a competency focus"),
        ({"domain": ObservationDomain.VALUE, "focus": "digital_literacy"}, "not a value focus"),
        ({"domain": ObservationDomain.PROCESS, "focus": "love"}, "not a process focus"),
        ({"observation": "ok"}, "Describe what you saw"),
        ({"next_step": "go"}, "next step"),
        ({"feedback_given": "x" * 501}, "Feedback"),
    ],
)
def test_record_rejects_drafts_outside_the_framework(
    overrides: dict[str, object], message: str
) -> None:
    repo = FakeRepository(_growth())
    with pytest.raises(ObservationValidationError, match=message):
        asyncio.run(RecordObservationUseCase(repo).execute(SCOPE, _draft(**overrides)))
    assert repo.recorded == []


def test_framework_has_seven_competencies_eight_values_and_no_score_fields() -> None:
    assert len(COMPETENCIES) == 7
    assert find_focus("value", "integrity") is not None
    assert find_focus("value", "grit") is None
    assert find_focus("nonsense", "love") is None
    assert not hasattr(_obs(1), "rating")
    assert not hasattr(_obs(1), "score")


def test_close_rejects_reopening_and_long_notes() -> None:
    repo = FakeRepository(_growth())
    use_case = CloseNextStepUseCase(repo)
    with pytest.raises(ObservationValidationError):
        asyncio.run(use_case.execute(SCOPE, uuid.uuid4(), NextStepStatus.OPEN, None))
    with pytest.raises(ObservationValidationError):
        asyncio.run(use_case.execute(SCOPE, uuid.uuid4(), NextStepStatus.DONE, "x" * 301))
    assert repo.closed == []
    asyncio.run(use_case.execute(SCOPE, uuid.uuid4(), NextStepStatus.DONE, "  It helped  "))
    assert repo.closed[0][2] == "It helped"


def test_evidence_from_growth_counts_only_attendance_after_the_last_observation() -> None:
    growth = _growth(
        attendance=(
            _mark(12, "present"),
            _mark(10, None),
            _mark(8, "late"),
            _mark(5, "present"),
            _mark(3, "absent"),
        ),
        observations=(
            _obs(5, next_step="Explain your loop to a partner", status=NextStepStatus.OPEN),
            _obs(3, domain=ObservationDomain.VALUE, focus="integrity"),
        ),
    )
    evidence = evidence_from_growth(growth)
    assert (evidence.present, evidence.late, evidence.absent, evidence.not_recorded) == (2, 1, 1, 1)
    assert evidence.last_observed_on == date(2026, 12, 5)
    assert evidence.attended_since_last_observation == 2  # 8th (late) and 12th (present)
    assert [m.status for m in evidence.recent] == ["present", None, "late"]
    assert evidence.observed_focuses == {
        "competency:critical_thinking_problem_solving",
        "value:integrity",
    }
    assert [s.next_step for s in evidence.open_next_steps] == ["Explain your loop to a partner"]


def test_growth_view_brings_coverage_focus_and_suggestions_together() -> None:
    growth = _growth(
        attendance=(_mark(12, "absent"), _mark(10, "present"), _mark(8, "present")),
        observations=(_obs(1, next_step="Try a nested loop", status=NextStepStatus.OPEN),),
    )
    view = asyncio.run(GetLearnerGrowthUseCase(FakeRepository(growth)).execute(SCOPE, ENROLMENT))
    kinds = [s.kind for s in view.suggestions]
    assert kinds[0] is SuggestionKind.FOLLOW_UP_NEXT_STEP
    assert SuggestionKind.RECAP_AFTER_ABSENCE in kinds
    observed = [c for c in view.coverage if c.observed]
    assert [c.area.code for c in observed] == ["critical_thinking_problem_solving"]
    assert view.suggested_focus == COMPETENCIES[0]
