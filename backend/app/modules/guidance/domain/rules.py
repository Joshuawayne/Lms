"""Explainable guidance for teachers: suggestions and a fair observation focus.

Every rule here is a plain, testable function over recorded evidence. Each suggestion states the
evidence it rests on, and the teacher decides what to do with it (docs/product/system-algorithm.md,
step 7). The rules follow the growth model:

* Attendance is context, never a score. Absence suggests a recap or a friendly check-in, not a
  judgment about ability or values. "Not recorded" is uncertainty and is never counted as absent.
* "Not yet observed" is a gap in the teacher's evidence, not a low result.
* Observations rotate fairly across learners: nobody needs every value assessed every session,
  but nobody should go unseen for long (docs/product/teacher-workload.md).
* Open next steps come back as follow-ups until the teacher closes them, because a goal that is
  revisited is far more likely to be acted on than one that is set and forgotten.
* Nothing here infers personality, learning style, effort or character.
"""

from __future__ import annotations

import uuid
from collections.abc import Iterable, Sequence
from dataclasses import dataclass, field
from datetime import date
from enum import StrEnum

from app.modules.assessments.domain.framework import COMPETENCIES, VALUES, FocusArea

# Attended this many sessions with no observation at all → suggest a first observation.
FIRST_OBSERVATION_AFTER = 2
# Attended this many sessions since the last observation → suggest observing again.
OBSERVE_AGAIN_AFTER = 3
# Absent at least this many of the most recent recorded sessions → suggest a check-in.
CHECK_IN_ABSENCES = 2
CHECK_IN_WINDOW = 3
# How many learners the daily observation focus proposes.
DEFAULT_FOCUS_SIZE = 4

ATTENDED = frozenset({"present", "late"})


class SuggestionKind(StrEnum):
    FOLLOW_UP_NEXT_STEP = "follow_up_next_step"
    RECAP_AFTER_ABSENCE = "recap_after_absence"
    CHECK_IN_ATTENDANCE = "check_in_attendance"
    FIRST_OBSERVATION = "first_observation"
    OBSERVE_AGAIN = "observe_again"


# Lower number shows first. Follow-ups lead because they close the loop on an agreed goal.
_PRIORITY: dict[SuggestionKind, int] = {
    SuggestionKind.FOLLOW_UP_NEXT_STEP: 1,
    SuggestionKind.RECAP_AFTER_ABSENCE: 2,
    SuggestionKind.CHECK_IN_ATTENDANCE: 3,
    SuggestionKind.FIRST_OBSERVATION: 4,
    SuggestionKind.OBSERVE_AGAIN: 5,
}


class NextStepSource(StrEnum):
    OBSERVATION = "observation"
    ASSESSMENT = "assessment"


@dataclass(frozen=True, slots=True)
class OpenNextStep:
    item_id: uuid.UUID  # the observation or project assessment that holds the next step
    next_step: str
    agreed_on: date
    source: NextStepSource = NextStepSource.OBSERVATION


@dataclass(frozen=True, slots=True)
class RecentMark:
    on: date
    status: str | None  # None = not recorded


@dataclass(frozen=True, slots=True)
class LearnerEvidence:
    """The facts the rules may use for one learner in one class. Nothing else is consulted."""

    enrolment_id: uuid.UUID
    learner_name: str
    held_sessions: int
    present: int
    late: int
    absent: int
    excused: int
    recent: tuple[RecentMark, ...]  # newest first, held sessions only
    observations_total: int
    last_observed_on: date | None
    attended_since_last_observation: int
    observed_focuses: frozenset[str] = field(default_factory=frozenset)  # "domain:code" keys
    open_next_steps: tuple[OpenNextStep, ...] = ()

    @property
    def attended(self) -> int:
        return self.present + self.late

    @property
    def not_recorded(self) -> int:
        return max(self.held_sessions - self.present - self.late - self.absent - self.excused, 0)


@dataclass(frozen=True, slots=True)
class Suggestion:
    kind: SuggestionKind
    title: str
    reason: str  # the evidence, in plain words
    action: str  # what the teacher might do; always optional
    item_id: uuid.UUID | None = None  # follow-ups: the observation or assessment to close
    source: NextStepSource | None = None

    @property
    def priority(self) -> int:
        return _PRIORITY[self.kind]


@dataclass(frozen=True, slots=True)
class FocusCandidate:
    enrolment_id: uuid.UUID
    learner_name: str
    reason: str
    suggested_area: FocusArea | None


@dataclass(frozen=True, slots=True)
class CoverageItem:
    area: FocusArea
    observations: int
    last_observed_on: date | None

    @property
    def observed(self) -> bool:
        return self.observations > 0


def _fmt(day: date) -> str:
    return f"{day.day} {day.strftime('%b %Y')}"


def _plural(count: int, word: str) -> str:
    return f"{count} {word}" if count == 1 else f"{count} {word}s"


def suggestions_for(evidence: LearnerEvidence) -> list[Suggestion]:
    """Explainable suggestions for one learner, most useful first."""
    found: list[Suggestion] = [
        Suggestion(
            kind=SuggestionKind.FOLLOW_UP_NEXT_STEP,
            title=f"Follow up: {step.next_step}",
            reason=(
                f"Next step agreed on {_fmt(step.agreed_on)}"
                + (" in a project assessment" if step.source is NextStepSource.ASSESSMENT else "")
                + " and still open."
            ),
            action="Check in on it, then mark it done or dropped with a short note.",
            item_id=step.item_id,
            source=step.source,
        )
        for step in evidence.open_next_steps
    ]

    recorded = [mark for mark in evidence.recent if mark.status is not None]
    if evidence.recent and evidence.recent[0].status == "absent":
        found.append(
            Suggestion(
                kind=SuggestionKind.RECAP_AFTER_ABSENCE,
                title="Offer a short recap",
                reason=f"Absent from the last session ({_fmt(evidence.recent[0].on)}).",
                action="Give a two-minute recap or pair them with a peer before new work.",
            )
        )
    window = recorded[:CHECK_IN_WINDOW]
    absences = sum(1 for mark in window if mark.status == "absent")
    if len(window) >= CHECK_IN_WINDOW and absences >= CHECK_IN_ABSENCES:
        found.append(
            Suggestion(
                kind=SuggestionKind.CHECK_IN_ATTENDANCE,
                title="Friendly check-in about attending",
                reason=(
                    f"Absent at {absences} of the last {len(window)} recorded sessions. "
                    "Attendance is context, not a judgment."
                ),
                action="Ask what would help; tell the administrator if the family needs contact.",
            )
        )

    if evidence.observations_total == 0:
        if evidence.attended >= FIRST_OBSERVATION_AFTER:
            found.append(
                Suggestion(
                    kind=SuggestionKind.FIRST_OBSERVATION,
                    title="Make a first observation",
                    reason=(
                        f"Attended {_plural(evidence.attended, 'session')}; nothing observed yet."
                    ),
                    action="Note one thing they did well and one next step.",
                )
            )
    elif evidence.attended_since_last_observation >= OBSERVE_AGAIN_AFTER:
        last = _fmt(evidence.last_observed_on) if evidence.last_observed_on else "an earlier date"
        found.append(
            Suggestion(
                kind=SuggestionKind.OBSERVE_AGAIN,
                title="Observe again soon",
                reason=(
                    f"Attended {_plural(evidence.attended_since_last_observation, 'session')} "
                    f"since the last observation on {last}."
                ),
                action="Look for change since then, or a competency not yet observed.",
            )
        )

    return sorted(found, key=lambda s: s.priority)


def next_focus_area(observed_focuses: Iterable[str]) -> FocusArea | None:
    """First competency not yet observed, then first value; None when all have evidence."""
    seen = set(observed_focuses)
    for area in (*COMPETENCIES, *VALUES):
        if area.key not in seen:
            return area
    return None


def coverage(
    observations: Sequence[tuple[str, date]],
) -> list[CoverageItem]:
    """Per competency and value: observation count and latest date. Zero = not yet observed."""
    counts: dict[str, int] = {}
    latest: dict[str, date] = {}
    for key, observed_on in observations:
        counts[key] = counts.get(key, 0) + 1
        if key not in latest or observed_on > latest[key]:
            latest[key] = observed_on
    return [
        CoverageItem(
            area=area, observations=counts.get(area.key, 0), last_observed_on=latest.get(area.key)
        )
        for area in (*COMPETENCIES, *VALUES)
    ]


def observation_focus(
    learners: Sequence[LearnerEvidence], limit: int = DEFAULT_FOCUS_SIZE
) -> list[FocusCandidate]:
    """Who to observe next: a fair rotation, with the reason for each pick.

    Order: learners never observed who have attended (most sessions first), then learners by
    sessions attended since their last observation (most first), then the longest since observed.
    Learners who have not attended since their last observation are left out: there is nothing
    new to see yet. Ties break by name so the list is stable.
    """
    if limit <= 0:
        return []
    eligible: list[tuple[tuple[int, int, date, str], FocusCandidate]] = []
    for learner in learners:
        never = learner.observations_total == 0
        gap = learner.attended if never else learner.attended_since_last_observation
        if gap <= 0:
            continue
        if never:
            reason = f"Not observed yet; attended {_plural(gap, 'session')}."
        else:
            last = _fmt(learner.last_observed_on) if learner.last_observed_on else "earlier"
            reason = f"{_plural(gap, 'session')} attended since last observed ({last})."
        key = (
            0 if never else 1,
            -gap,
            learner.last_observed_on or date.min,
            learner.learner_name.casefold(),
        )
        eligible.append(
            (
                key,
                FocusCandidate(
                    enrolment_id=learner.enrolment_id,
                    learner_name=learner.learner_name,
                    reason=reason,
                    suggested_area=next_focus_area(learner.observed_focuses),
                ),
            )
        )
    eligible.sort(key=lambda pair: pair[0])
    return [candidate for _, candidate in eligible[:limit]]
