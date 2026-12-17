"""What a parent sees about their child, and how it is framed (pure).

The parent view follows the growth model: no scores, ranks or totals; attendance is context, not a
grade; teacher feedback and next steps are shown as written; and the page offers a few
conversation starters drawn from the child's actual work. Starters praise effort and strategy
("how did you figure that out?") rather than results, which is what helps children keep going.

Raw observations, rubric judgments, drafts and private teacher notes are never part of this view.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date, datetime, time
from enum import StrEnum

MAX_PROMPTS = 4


class ApplicationStage(StrEnum):
    RECEIVED = "received"
    UNDER_REVIEW = "under_review"
    VERIFYING_RELATIONSHIP = "verifying_relationship"
    RECORDS_OPEN = "records_open"
    NOT_OFFERED = "not_offered"
    WITHDRAWN = "withdrawn"


STAGE_TEXT: dict[ApplicationStage, str] = {
    ApplicationStage.RECEIVED: "Received — the school will review it soon.",
    ApplicationStage.UNDER_REVIEW: "Being reviewed by the school.",
    ApplicationStage.VERIFYING_RELATIONSHIP: (
        "Offered a place. The school is confirming your relationship to the child "
        "before their records open to you."
    ),
    ApplicationStage.RECORDS_OPEN: "Your child's records are open to you.",
    ApplicationStage.NOT_OFFERED: "A place was not offered this time.",
    ApplicationStage.WITHDRAWN: "Withdrawn.",
}


@dataclass(frozen=True, slots=True)
class ChildEnrolment:
    enrolment_id: str
    class_id: str
    class_name: str
    program_title: str
    enrolled_on: date | None
    teacher_name: str | None


@dataclass(frozen=True, slots=True)
class ChildSummary:
    learner_id: str
    first_name: str
    display_name: str
    relationship: str
    enrolments: tuple[ChildEnrolment, ...]


@dataclass(frozen=True, slots=True)
class HeldSession:
    session_id: str
    class_name: str
    on: date
    topic: str | None
    status: str | None  # present / late / absent / excused, or None when not recorded


@dataclass(frozen=True, slots=True)
class UpcomingSession:
    session_id: str
    class_name: str
    program_title: str
    on: date
    starts_at: time | None
    ends_at: time | None
    topic: str | None
    live_url: str | None
    live_status: str | None
    recording_url: str | None


@dataclass(frozen=True, slots=True)
class ReviewedWork:
    submission_id: str
    assignment_title: str
    class_name: str
    category: str | None
    attempt: int
    status: str  # reviewed / revision_requested
    evidence_note: str | None
    evidence_url: str | None
    feedback: str | None
    next_step: str | None
    submitted_at: datetime | None
    reviewed_at: datetime | None


@dataclass(frozen=True, slots=True)
class ReportSectionView:
    key: str
    title: str
    body: str


@dataclass(frozen=True, slots=True)
class ReleasedReport:
    report_id: str
    version: int
    class_name: str
    program_title: str
    period_start: date
    period_end: date
    released_at: datetime | None
    sections: tuple[ReportSectionView, ...]


@dataclass(frozen=True, slots=True)
class ChildRecords:
    learner_id: str
    first_name: str
    display_name: str
    held_sessions: tuple[HeldSession, ...]
    upcoming_sessions: tuple[UpcomingSession, ...]
    work: tuple[ReviewedWork, ...]
    reports: tuple[ReleasedReport, ...]


@dataclass(frozen=True, slots=True)
class AttendanceContext:
    """Plain counts over held sessions, offered as context — never a percentage or a grade."""

    held: int
    attended: int
    late: int
    absent: int
    excused: int
    not_recorded: int
    sentence: str


@dataclass(frozen=True, slots=True)
class Goal:
    text: str
    source: str  # "work" or "report"
    from_title: str
    set_on: date | None


@dataclass(frozen=True, slots=True)
class FamilyApplication:
    application_id: str
    reference: str | None
    program_title: str
    program_slug: str
    learner_name: str
    status: str
    stage: ApplicationStage
    submitted_at: datetime | None
    learner_id: str | None

    @property
    def stage_text(self) -> str:
        return STAGE_TEXT[self.stage]


@dataclass(frozen=True, slots=True)
class ChildOverview:
    records: ChildRecords
    attendance: AttendanceContext
    goals: tuple[Goal, ...]
    prompts: tuple[str, ...] = field(default_factory=tuple)


def attendance_context(first_name: str, sessions: tuple[HeldSession, ...]) -> AttendanceContext:
    counts = {"present": 0, "late": 0, "absent": 0, "excused": 0}
    unrecorded = 0
    for s in sessions:
        if s.status in counts:
            counts[s.status] += 1
        else:
            unrecorded += 1
    held = len(sessions)
    attended = counts["present"] + counts["late"]
    if held == 0:
        sentence = f"No sessions have been held for {first_name} yet."
    else:
        sessions_word = "session" if held == 1 else "sessions"
        sentence = f"{first_name} took part in {attended} of {held} {sessions_word} held."
        if counts["excused"]:
            sentence += f" {counts['excused']} excused."
        if counts["absent"]:
            sentence += (
                " If something is making it hard to attend, the teacher would like to know — "
                "it helps them plan support."
            )
    return AttendanceContext(
        held=held,
        attended=attended,
        late=counts["late"],
        absent=counts["absent"],
        excused=counts["excused"],
        not_recorded=unrecorded,
        sentence=sentence,
    )


def current_goals(records: ChildRecords) -> tuple[Goal, ...]:
    """Next steps from the latest review of each piece of work, plus the latest report's goals."""
    goals: list[Goal] = []
    seen_titles: set[str] = set()
    for w in sorted(
        records.work, key=lambda w: (w.reviewed_at is None, w.reviewed_at), reverse=True
    ):
        if w.assignment_title in seen_titles:
            continue
        seen_titles.add(w.assignment_title)
        if w.next_step and w.next_step.strip():
            goals.append(
                Goal(
                    text=w.next_step.strip(),
                    source="work",
                    from_title=w.assignment_title,
                    set_on=w.reviewed_at.date() if w.reviewed_at else None,
                )
            )
    if records.reports:
        latest = max(records.reports, key=lambda r: (r.released_at is not None, r.released_at))
        for section in latest.sections:
            if section.key == "goals" and section.body.strip():
                goals.append(
                    Goal(
                        text=section.body.strip(),
                        source="report",
                        from_title=f"Report for {latest.class_name}",
                        set_on=latest.released_at.date() if latest.released_at else None,
                    )
                )
    return tuple(goals)


def _quoted(text: str, limit: int = 80) -> str:
    cleaned = " ".join(text.split())
    if len(cleaned) > limit:
        cleaned = cleaned[: limit - 1].rstrip() + "…"
    return f"“{cleaned}”"


def conversation_prompts(records: ChildRecords) -> tuple[str, ...]:
    """A few starters grounded in real work; effort and strategy, never marks or comparison."""
    name = records.first_name
    prompts: list[str] = []

    if records.reports:
        latest = max(records.reports, key=lambda r: (r.released_at is not None, r.released_at))
        for section in latest.sections:
            if section.key == "conversation_prompt" and section.body.strip():
                prompts.append(section.body.strip())

    reviewed = sorted(
        records.work, key=lambda w: (w.reviewed_at is None, w.reviewed_at), reverse=True
    )
    revising = next((w for w in reviewed if w.status == "revision_requested"), None)
    if revising is not None:
        prompts.append(
            f"{name} is improving {_quoted(revising.assignment_title)}. Ask what they are "
            "changing and why — notice the effort, not just the result."
        )
    done = next((w for w in reviewed if w.status == "reviewed"), None)
    if done is not None:
        prompts.append(
            f"Ask {name} to show you {_quoted(done.assignment_title)} and walk you through "
            "how they made it. What part are they proudest of?"
        )
        if done.next_step and done.next_step.strip():
            prompts.append(
                f"The teacher suggested a next step: {_quoted(done.next_step)}. "
                f"Ask {name} how they plan to try it."
            )

    topic = next((s.topic for s in records.held_sessions if s.topic), None)
    if topic:
        prompts.append(
            f"In class they worked on {_quoted(topic)}. Ask what was tricky and how they "
            "figured it out."
        )

    if not prompts:
        prompts.append(
            f"Ask {name} what they are curious to build next, and what they would need to "
            "learn to make it."
        )

    unique: list[str] = []
    for p in prompts:
        if p not in unique:
            unique.append(p)
    return tuple(unique[:MAX_PROMPTS])


def build_overview(records: ChildRecords) -> ChildOverview:
    return ChildOverview(
        records=records,
        attendance=attendance_context(records.first_name, records.held_sessions),
        goals=current_goals(records),
        prompts=conversation_prompts(records),
    )
