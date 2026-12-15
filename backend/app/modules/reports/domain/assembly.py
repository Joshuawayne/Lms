"""Assemble a learner report draft from existing records.

The assembler only reads recorded evidence for one enrolment and period and writes it out in
ordinary language. It never invents evidence, never scores, and keeps the dimensions apart:
attendance (context), project performance (per criterion), competencies and values (observed
evidence), and goals. Areas with no evidence are described as "not yet observed", never as low.
Private teacher reflections are not an input.

The teacher reviews and edits every section and must add their own comment before submitting.
"""

from __future__ import annotations

from collections import defaultdict
from collections.abc import Iterable
from dataclasses import dataclass
from datetime import date
from enum import StrEnum
from typing import Any

from app.modules.assessments.domain.framework import COMPETENCIES, VALUES, FocusArea
from app.modules.assessments.domain.observations import (
    LearnerGrowth,
    NextStepStatus,
    Observation,
)
from app.modules.assessments.domain.projects import LEVEL_LABELS, ProjectAssessment, RubricLevel

SECTION_BODY_MAX = 6000
TEACHER_COMMENT_MIN = 10
STRENGTH_LEVELS = frozenset({RubricLevel.ACHIEVING, RubricLevel.EXCEEDING})


class ReportAudience(StrEnum):
    TEACHER = "teacher"
    PARENT = "parent"


class SectionKey(StrEnum):
    ATTENDANCE = "attendance"
    PROJECTS = "projects"
    COMPETENCIES = "competencies"
    VALUES = "values"
    GOALS = "goals"
    CONVERSATION = "conversation_prompt"
    TEACHER_COMMENT = "teacher_comment"


SECTION_TITLES: dict[SectionKey, str] = {
    SectionKey.ATTENDANCE: "Attendance",
    SectionKey.PROJECTS: "Projects",
    SectionKey.COMPETENCIES: "Competencies",
    SectionKey.VALUES: "Values",
    SectionKey.GOALS: "Goals and next steps",
    SectionKey.CONVERSATION: "A conversation to have at home",
    SectionKey.TEACHER_COMMENT: "Teacher's comment",
}


class ReportInputError(ValueError):
    """A report request or edit breaks the agreed rules."""


@dataclass(frozen=True, slots=True)
class ReportSection:
    key: SectionKey
    title: str
    body: str

    def as_json(self) -> dict[str, str]:
        return {"key": self.key.value, "title": self.title, "body": self.body}


@dataclass(frozen=True, slots=True)
class ReportSources:
    """Exactly which records a draft was assembled from (kept with every version)."""

    attendance_session_ids: tuple[str, ...]
    observation_ids: tuple[str, ...]
    assessment_ids: tuple[str, ...]
    period_start: date
    period_end: date

    def as_json(self) -> dict[str, Any]:
        return {
            "attendance_session_ids": list(self.attendance_session_ids),
            "observation_ids": list(self.observation_ids),
            "assessment_ids": list(self.assessment_ids),
            "period_start": self.period_start.isoformat(),
            "period_end": self.period_end.isoformat(),
        }


@dataclass(frozen=True, slots=True)
class AssembledReport:
    sections: tuple[ReportSection, ...]
    sources: ReportSources


def _fmt(day: date) -> str:
    return f"{day.day} {day.strftime('%b %Y')}"


def _plural(n: int, word: str) -> str:
    return f"{n} {word}" if n == 1 else f"{n} {word}s"


def _join(items: Iterable[str]) -> str:
    parts = list(items)
    if len(parts) <= 1:
        return "".join(parts)
    return ", ".join(parts[:-1]) + " and " + parts[-1]


def first_name(display_name: str) -> str:
    return display_name.split()[0] if display_name.strip() else "Your child"


def validate_period(start: date, end: date, today: date) -> None:
    if start > end:
        raise ReportInputError("The period must start on or before it ends.")
    if end > today:
        raise ReportInputError("The period cannot end in the future.")
    if (end - start).days > 400:
        raise ReportInputError("A report can cover at most about a year.")


def _attendance(
    growth: LearnerGrowth, start: date, end: date, audience: ReportAudience
) -> tuple[str, list[str]]:
    marks = [m for m in growth.attendance if start <= m.on <= end]
    ids = [str(m.session_id) for m in marks]
    if not marks:
        return "No sessions were held in this period.", ids
    attended = sum(1 for m in marks if m.status in {"present", "late"})
    late = sum(1 for m in marks if m.status == "late")
    excused = sum(1 for m in marks if m.status == "excused")
    unknown = sum(1 for m in marks if m.status is None)
    text = f"Attended {attended} of {_plural(len(marks), 'session')} held"
    text += f" between {_fmt(start)} and {_fmt(end)}"
    extras = []
    if late:
        extras.append(f"arrived late {_plural(late, 'time')}")
    if excused:
        extras.append(f"{_plural(excused, 'excused absence')}")
    if extras:
        text += f" ({_join(extras)})"
    text += "."
    if unknown:
        text += f" Attendance was not recorded for {_plural(unknown, 'session')}."
    if audience is ReportAudience.TEACHER:
        text += " Attendance is context for the rest of this report, not a score."
    return text, ids


def _project_line(a: ProjectAssessment, audience: ReportAudience) -> str:
    rated = [c for c in a.criteria if c.level is not None]
    strengths = [c.label for c in rated if c.level in STRENGTH_LEVELS]
    growing = [c.label for c in rated if c.level not in STRENGTH_LEVELS]
    head = f"{a.project_title} ({_fmt(a.assessed_on)})"
    if a.group_project:
        head += ", a group project"
    if audience is ReportAudience.TEACHER:
        levels = "; ".join(
            f"{c.label}: {LEVEL_LABELS[c.level]}" + (f" — {c.comment}" if c.comment else "")
            for c in rated
            if c.level is not None
        )
        line = f"{head} [{a.rubric_title} v{a.rubric_version}]. {levels}."
        not_assessed = [c.label for c in a.criteria if c.level is None]
        if not_assessed:
            line += f" Not assessed: {_join(not_assessed)}."
    else:
        bits = []
        if strengths:
            bits.append(f"showed strength in {_join(s.lower() for s in strengths)}")
        if growing:
            bits.append(f"is still developing {_join(g.lower() for g in growing)}")
        line = f"{head}: " + ("; ".join(bits) if bits else "assessed") + "."
    if a.contribution:
        line += f" Their part: {a.contribution}"
        if not line.endswith("."):
            line += "."
    if a.overall_feedback:
        line += f" Feedback: {a.overall_feedback}"
        if not line.endswith((".", "!", "?")):
            line += "."
    return line


def _projects(assessments: list[ProjectAssessment], audience: ReportAudience) -> str:
    if not assessments:
        return "No projects were assessed in this period."
    return "\n".join(f"• {_project_line(a, audience)}" for a in assessments)


def _observed_section(
    areas: tuple[FocusArea, ...],
    observations: list[Observation],
    audience: ReportAudience,
    learner: str,
    kind: str,
) -> str:
    by_focus: dict[str, list[Observation]] = defaultdict(list)
    for o in observations:
        by_focus[o.focus].append(o)
    lines: list[str] = []
    for area in areas:
        seen = by_focus.get(area.code)
        if not seen:
            continue
        latest = sorted(seen, key=lambda o: o.observed_on, reverse=True)
        if audience is ReportAudience.TEACHER:
            examples = " | ".join(f"{_fmt(o.observed_on)}: {o.observation}" for o in latest[:3])
            lines.append(f"• {area.label} ({_plural(len(seen), 'observation')}): {examples}")
        else:
            lines.append(f"• {area.label}: {latest[0].observation}")
    missing = [a.label for a in areas if a.code not in by_focus]
    if not lines:
        intro = (
            f"No {kind} were observed for {learner} in this period."
            if audience is ReportAudience.TEACHER
            else f"We will share observations of {kind} as the term goes on."
        )
        return intro
    text = "\n".join(lines)
    if missing:
        if audience is ReportAudience.TEACHER:
            text += (
                f"\nNot yet observed: {_join(missing)}. "
                "This means no evidence yet — not a low result."
            )
        else:
            text += "\nOther areas will be observed in the coming sessions."
    return text


def _goals(
    observations: list[Observation],
    assessments: list[ProjectAssessment],
    audience: ReportAudience,
) -> str:
    open_steps: list[str] = []
    done: list[str] = []
    items: list[Observation | ProjectAssessment] = [*observations, *assessments]
    for item in items:
        if item.next_step is None:
            continue
        if item.next_step_status is NextStepStatus.OPEN:
            open_steps.append(item.next_step)
        elif item.next_step_status is NextStepStatus.DONE:
            note = (
                f" ({item.follow_up_note})"
                if item.follow_up_note and audience is ReportAudience.TEACHER
                else ""
            )
            done.append(item.next_step + note)
    if not open_steps and not done:
        return "No next steps were agreed in this period."
    parts = []
    if done:
        parts.append("Achieved:\n" + "\n".join(f"• {s}" for s in done))
    if open_steps:
        parts.append("Working on now:\n" + "\n".join(f"• {s}" for s in open_steps))
    return "\n".join(parts)


def _conversation(
    learner: str, assessments: list[ProjectAssessment], observations: list[Observation]
) -> str:
    name = first_name(learner)
    items: list[Observation | ProjectAssessment] = [*assessments, *observations]
    open_step = next(
        (i.next_step for i in items if i.next_step and i.next_step_status is NextStepStatus.OPEN),
        None,
    )
    if assessments:
        latest = max(assessments, key=lambda a: a.assessed_on)
        prompt = (
            f"Ask {name} to show you or describe their {latest.project_title} and to explain one "
            "problem they solved while building it."
        )
    elif observations:
        prompt = f"Ask {name} what they built or fixed recently, and what they would try next."
    else:
        prompt = (
            f"Ask {name} what they enjoy most in the sessions and what they want to build next."
        )
    if open_step:
        prompt += f" You could also ask how they are getting on with: “{open_step}”."
    return prompt


def assemble_report(
    growth: LearnerGrowth,
    audience: ReportAudience,
    start: date,
    end: date,
    teacher_comment: str = "",
) -> AssembledReport:
    """Build the draft sections and the source snapshot for one enrolment and period."""
    observations = sorted(
        (o for o in growth.observations if start <= o.observed_on <= end),
        key=lambda o: o.observed_on,
    )
    assessments = sorted(
        (a for a in growth.assessments if start <= a.assessed_on <= end),
        key=lambda a: a.assessed_on,
    )
    attendance_text, session_ids = _attendance(growth, start, end, audience)
    competency_obs = [o for o in observations if o.domain.value == "competency"]
    value_obs = [o for o in observations if o.domain.value == "value"]

    sections = [
        ReportSection(
            SectionKey.ATTENDANCE, SECTION_TITLES[SectionKey.ATTENDANCE], attendance_text
        ),
        ReportSection(
            SectionKey.PROJECTS,
            SECTION_TITLES[SectionKey.PROJECTS],
            _projects(assessments, audience),
        ),
        ReportSection(
            SectionKey.COMPETENCIES,
            SECTION_TITLES[SectionKey.COMPETENCIES],
            _observed_section(
                COMPETENCIES, competency_obs, audience, growth.learner_name, "competencies"
            ),
        ),
        ReportSection(
            SectionKey.VALUES,
            SECTION_TITLES[SectionKey.VALUES],
            _observed_section(VALUES, value_obs, audience, growth.learner_name, "values"),
        ),
        ReportSection(
            SectionKey.GOALS,
            SECTION_TITLES[SectionKey.GOALS],
            _goals(observations, assessments, audience),
        ),
    ]
    if audience is ReportAudience.PARENT:
        sections.append(
            ReportSection(
                SectionKey.CONVERSATION,
                SECTION_TITLES[SectionKey.CONVERSATION],
                _conversation(growth.learner_name, assessments, observations),
            )
        )
    sections.append(
        ReportSection(
            SectionKey.TEACHER_COMMENT, SECTION_TITLES[SectionKey.TEACHER_COMMENT], teacher_comment
        )
    )
    sources = ReportSources(
        attendance_session_ids=tuple(session_ids),
        observation_ids=tuple(str(o.id) for o in observations),
        assessment_ids=tuple(str(a.id) for a in assessments),
        period_start=start,
        period_end=end,
    )
    return AssembledReport(tuple(sections), sources)


def validate_sections(
    edited: Iterable[tuple[str, str]], audience: ReportAudience
) -> tuple[ReportSection, ...]:
    """Check an edited set of sections: the expected keys, in order, with bodies within limits."""
    expected = [
        SectionKey.ATTENDANCE,
        SectionKey.PROJECTS,
        SectionKey.COMPETENCIES,
        SectionKey.VALUES,
        SectionKey.GOALS,
        *([SectionKey.CONVERSATION] if audience is ReportAudience.PARENT else []),
        SectionKey.TEACHER_COMMENT,
    ]
    pairs = list(edited)
    try:
        keys = [SectionKey(k) for k, _ in pairs]
    except ValueError as err:
        raise ReportInputError("Unknown report section.") from err
    if keys != expected:
        raise ReportInputError("The report must keep its sections, in order.")
    out = []
    for key, body in zip(keys, (b for _, b in pairs), strict=True):
        text = (body or "").strip()
        if len(text) > SECTION_BODY_MAX:
            raise ReportInputError(
                f"{SECTION_TITLES[key]} must be at most {SECTION_BODY_MAX} characters."
            )
        out.append(ReportSection(key, SECTION_TITLES[key], text))
    return tuple(out)


def teacher_comment_ready(sections: Iterable[ReportSection]) -> bool:
    return any(
        s.key is SectionKey.TEACHER_COMMENT and len(s.body.strip()) >= TEACHER_COMMENT_MIN
        for s in sections
    )
