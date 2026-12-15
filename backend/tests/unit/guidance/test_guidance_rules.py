"""Unit tests for the explainable guidance rules and the fair observation focus."""

from __future__ import annotations

import uuid
from datetime import date

from app.modules.assessments.domain.framework import COMPETENCIES, VALUES
from app.modules.guidance.domain.rules import (
    LearnerEvidence,
    OpenNextStep,
    RecentMark,
    SuggestionKind,
    coverage,
    next_focus_area,
    observation_focus,
    suggestions_for,
)


def _evidence(
    name: str = "Amani",
    *,
    present: int = 0,
    late: int = 0,
    absent: int = 0,
    excused: int = 0,
    held: int | None = None,
    recent: tuple[RecentMark, ...] = (),
    observations_total: int = 0,
    last_observed_on: date | None = None,
    attended_since: int = 0,
    focuses: frozenset[str] = frozenset(),
    steps: tuple[OpenNextStep, ...] = (),
) -> LearnerEvidence:
    return LearnerEvidence(
        enrolment_id=uuid.uuid4(),
        learner_name=name,
        held_sessions=held if held is not None else present + late + absent + excused,
        present=present,
        late=late,
        absent=absent,
        excused=excused,
        recent=recent,
        observations_total=observations_total,
        last_observed_on=last_observed_on,
        attended_since_last_observation=attended_since,
        observed_focuses=focuses,
        open_next_steps=steps,
    )


def _kinds(evidence: LearnerEvidence) -> list[SuggestionKind]:
    return [s.kind for s in suggestions_for(evidence)]


def test_new_learner_with_no_sessions_gets_no_suggestions() -> None:
    assert suggestions_for(_evidence()) == []


def test_first_observation_after_two_attended_sessions_with_reason() -> None:
    assert _kinds(_evidence(present=1)) == []
    found = suggestions_for(_evidence(present=1, late=1))
    assert [s.kind for s in found] == [SuggestionKind.FIRST_OBSERVATION]
    assert "Attended 2 sessions" in found[0].reason


def test_observe_again_after_three_attended_sessions_since_last_observation() -> None:
    base = {"present": 5, "observations_total": 1, "last_observed_on": date(2026, 11, 7)}
    assert _kinds(_evidence(**base, attended_since=2)) == []  # type: ignore[arg-type]
    found = suggestions_for(_evidence(**base, attended_since=3))  # type: ignore[arg-type]
    assert [s.kind for s in found] == [SuggestionKind.OBSERVE_AGAIN]
    assert "3 sessions since the last observation on 7 Nov 2026" in found[0].reason


def test_recap_only_when_the_most_recent_session_was_absent() -> None:
    absent_last = (
        RecentMark(date(2026, 12, 5), "absent"),
        RecentMark(date(2026, 11, 28), "present"),
    )
    present_last = (
        RecentMark(date(2026, 12, 5), "present"),
        RecentMark(date(2026, 11, 28), "absent"),
    )
    found = suggestions_for(_evidence(present=1, absent=1, recent=absent_last))
    assert [s.kind for s in found] == [SuggestionKind.RECAP_AFTER_ABSENCE]
    assert "5 Dec 2026" in found[0].reason
    assert SuggestionKind.RECAP_AFTER_ABSENCE not in _kinds(
        _evidence(present=1, absent=1, recent=present_last)
    )


def test_not_recorded_is_never_treated_as_absent() -> None:
    unknown = (
        RecentMark(date(2026, 12, 5), None),
        RecentMark(date(2026, 11, 28), None),
        RecentMark(date(2026, 11, 21), None),
    )
    evidence = _evidence(held=3, recent=unknown)
    assert evidence.not_recorded == 3
    assert suggestions_for(evidence) == []


def test_check_in_needs_two_absences_in_the_last_three_recorded_sessions() -> None:
    two_of_three = (
        RecentMark(date(2026, 12, 5), "absent"),
        RecentMark(date(2026, 11, 28), "present"),
        RecentMark(date(2026, 11, 21), "absent"),
    )
    found = suggestions_for(_evidence(present=1, absent=2, recent=two_of_three))
    check = [s for s in found if s.kind is SuggestionKind.CHECK_IN_ATTENDANCE]
    assert len(check) == 1
    assert "2 of the last 3" in check[0].reason
    assert "not a judgment" in check[0].reason

    # Only two sessions recorded so far: too little evidence for a check-in.
    short = two_of_three[:2]
    assert SuggestionKind.CHECK_IN_ATTENDANCE not in _kinds(
        _evidence(present=1, absent=1, recent=short)
    )


def test_follow_ups_come_first_and_name_the_observation() -> None:
    obs_id = uuid.uuid4()
    step = OpenNextStep(obs_id, "Comment each loop before running it", date(2026, 11, 28))
    recent = (RecentMark(date(2026, 12, 5), "absent"),)
    found = suggestions_for(
        _evidence(present=4, absent=1, recent=recent, observations_total=1, steps=(step,))
    )
    assert found[0].kind is SuggestionKind.FOLLOW_UP_NEXT_STEP
    assert found[0].item_id == obs_id
    assert found[0].title == "Follow up: Comment each loop before running it"
    assert found[1].kind is SuggestionKind.RECAP_AFTER_ABSENCE


def test_every_suggestion_states_its_evidence_and_an_optional_action() -> None:
    recent = (
        RecentMark(date(2026, 12, 5), "absent"),
        RecentMark(date(2026, 11, 28), "absent"),
        RecentMark(date(2026, 11, 21), "present"),
    )
    step = OpenNextStep(uuid.uuid4(), "Try a while loop", date(2026, 11, 1))
    for s in suggestions_for(_evidence(present=3, absent=2, recent=recent, steps=(step,))):
        assert s.reason.strip() and s.action.strip()


def test_next_focus_area_walks_competencies_then_values() -> None:
    assert next_focus_area([]) == COMPETENCIES[0]
    all_competencies = [a.key for a in COMPETENCIES]
    assert next_focus_area(all_competencies) == VALUES[0]
    assert next_focus_area([a.key for a in (*COMPETENCIES, *VALUES)]) is None


def test_coverage_counts_and_keeps_not_yet_observed_at_zero() -> None:
    first = COMPETENCIES[2].key
    items = coverage(
        [
            (first, date(2026, 11, 1)),
            (first, date(2026, 12, 1)),
            ("process:general", date(2026, 12, 1)),
        ]
    )
    assert len(items) == len(COMPETENCIES) + len(VALUES)
    by_key = {i.area.key: i for i in items}
    assert by_key[first].observations == 2
    assert by_key[first].last_observed_on == date(2026, 12, 1)
    assert not by_key[COMPETENCIES[0].key].observed
    assert by_key[COMPETENCIES[0].key].last_observed_on is None


def test_observation_focus_is_a_fair_rotation_with_reasons() -> None:
    never_long = _evidence("Zawadi", present=4)
    never_short = _evidence("Baraka", present=1)
    gap_big = _evidence(
        "Imani",
        present=6,
        observations_total=2,
        last_observed_on=date(2026, 11, 1),
        attended_since=4,
    )
    gap_small = _evidence(
        "Otieno",
        present=6,
        observations_total=2,
        last_observed_on=date(2026, 11, 20),
        attended_since=1,
    )
    just_seen = _evidence(
        "Wanjiku",
        present=6,
        observations_total=3,
        last_observed_on=date(2026, 12, 5),
        attended_since=0,
    )
    absent_only = _evidence("Kip", absent=3)

    picks = observation_focus([gap_small, just_seen, never_short, gap_big, never_long, absent_only])
    assert [p.learner_name for p in picks] == ["Zawadi", "Baraka", "Imani", "Otieno"]
    assert picks[0].reason == "Not observed yet; attended 4 sessions."
    assert picks[2].reason == "4 sessions attended since last observed (1 Nov 2026)."
    assert picks[0].suggested_area == COMPETENCIES[0]


def test_observation_focus_respects_the_limit_and_breaks_ties_by_name() -> None:
    learners = [_evidence(n, present=2) for n in ("Neema", "achieng", "Musa")]
    assert [p.learner_name for p in observation_focus(learners, limit=2)] == ["achieng", "Musa"]
    assert observation_focus(learners, limit=0) == []
