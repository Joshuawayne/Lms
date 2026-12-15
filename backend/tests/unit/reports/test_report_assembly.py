"""Unit tests for assembling report drafts from records."""

from __future__ import annotations

import uuid
from datetime import UTC, date, datetime

import pytest

from app.modules.assessments.domain.framework import ObservationDomain
from app.modules.assessments.domain.observations import (
    AttendanceMark,
    LearnerGrowth,
    NextStepStatus,
    Observation,
)
from app.modules.assessments.domain.projects import (
    CriterionResult,
    ProjectAssessment,
    RubricLevel,
)
from app.modules.reports.domain.assembly import (
    ReportAudience,
    ReportInputError,
    SectionKey,
    assemble_report,
    teacher_comment_ready,
    validate_period,
    validate_sections,
)

START, END = date(2026, 11, 1), date(2026, 12, 15)


def _mark(month: int, day: int, status: str | None) -> AttendanceMark:
    return AttendanceMark(uuid.uuid4(), date(2026, month, day), None, status, None)


def _obs(
    day: date,
    domain: ObservationDomain,
    focus: str,
    text: str,
    next_step: str | None = None,
    status: NextStepStatus | None = None,
) -> Observation:
    return Observation(
        id=uuid.uuid4(),
        session_id=None,
        observed_on=day,
        domain=domain,
        focus=focus,
        observation=text,
        evidence_note="photo in folder",
        feedback_given=None,
        next_step=next_step,
        next_step_status=status,
        follow_up_note="She did it alone" if status is NextStepStatus.DONE else None,
        followed_up_at=None,
        recorded_at=datetime(2026, 12, 1, tzinfo=UTC),
        recorded_by="Mr Otieno",
    )


def _project(day: date) -> ProjectAssessment:
    c = [
        CriterionResult(uuid.uuid4(), 1, "Functionality", "x", RubricLevel.EXCEEDING, None),
        CriterionResult(
            uuid.uuid4(), 2, "Problem solving", "x", RubricLevel.DEVELOPING, "With help"
        ),
        CriterionResult(uuid.uuid4(), 3, "Creativity", "x", None, None),
    ]
    return ProjectAssessment(
        id=uuid.uuid4(),
        enrolment_id=uuid.uuid4(),
        learner_name="Amani Wanjiru",
        class_id=uuid.uuid4(),
        class_name="Club",
        session_id=None,
        assessed_on=day,
        project_title="Arduino traffic light",
        group_project=True,
        contribution="Wrote the timing code.",
        overall_feedback="Great timing",
        evidence_note=None,
        next_step="Add a pedestrian button",
        next_step_status=NextStepStatus.OPEN,
        follow_up_note=None,
        followed_up_at=None,
        recorded_at=datetime(2026, 12, 5, tzinfo=UTC),
        recorded_by=None,
        rubric_id=uuid.uuid4(),
        rubric_family_id=uuid.uuid4(),
        rubric_version=1,
        rubric_title="Practical project",
        criteria=tuple(c),
    )


def _growth() -> LearnerGrowth:
    return LearnerGrowth(
        enrolment_id=uuid.uuid4(),
        enrolment_status="active",
        enrolled_on=date(2026, 10, 1),
        learner_name="Amani Wanjiru",
        class_id=uuid.uuid4(),
        class_name="Club",
        program_title="Coding",
        attendance=(
            _mark(12, 12, "present"),
            _mark(12, 5, "late"),
            _mark(11, 28, None),
            _mark(11, 21, "absent"),
            _mark(10, 10, "present"),  # outside the period
        ),
        observations=(
            _obs(
                date(2026, 12, 5),
                ObservationDomain.COMPETENCY,
                "critical_thinking_problem_solving",
                "Tested one LED at a time.",
                "Read the error line first",
                NextStepStatus.DONE,
            ),
            _obs(date(2026, 11, 21), ObservationDomain.VALUE, "integrity", "Credited her partner."),
            _obs(date(2026, 10, 3), ObservationDomain.VALUE, "respect", "Too early."),
        ),
        assessments=(_project(date(2026, 12, 12)),),
    )


def _body(sections: tuple, key: SectionKey) -> str:  # type: ignore[type-arg]
    return next(s.body for s in sections if s.key is key)


def test_teacher_draft_keeps_dimensions_separate_and_lists_sources() -> None:
    out = assemble_report(_growth(), ReportAudience.TEACHER, START, END)
    keys = [s.key for s in out.sections]
    assert keys == [
        SectionKey.ATTENDANCE,
        SectionKey.PROJECTS,
        SectionKey.COMPETENCIES,
        SectionKey.VALUES,
        SectionKey.GOALS,
        SectionKey.TEACHER_COMMENT,
    ]
    attendance = _body(out.sections, SectionKey.ATTENDANCE)
    assert attendance.startswith("Attended 2 of 4 sessions held between 1 Nov 2026 and 15 Dec 2026")
    assert "arrived late 1 time" in attendance
    assert "not recorded for 1 session" in attendance
    assert "not a score" in attendance
    projects = _body(out.sections, SectionKey.PROJECTS)
    assert "Functionality: Exceeding" in projects and "Not assessed: Creativity" in projects
    assert "Their part: Wrote the timing code." in projects
    competencies = _body(out.sections, SectionKey.COMPETENCIES)
    assert "Critical thinking and problem solving (1 observation)" in competencies
    assert "not a low result" in competencies
    values = _body(out.sections, SectionKey.VALUES)
    assert "Integrity" in values and "Too early" not in values  # period filter
    goals = _body(out.sections, SectionKey.GOALS)
    assert "Read the error line first (She did it alone)" in goals
    assert "Add a pedestrian button" in goals
    assert _body(out.sections, SectionKey.TEACHER_COMMENT) == ""
    assert len(out.sources.attendance_session_ids) == 4
    assert len(out.sources.observation_ids) == 2
    assert len(out.sources.assessment_ids) == 1
    for word in ("score:", "total", "grade", "average"):
        assert word not in projects.lower()


def test_parent_draft_is_plain_and_has_a_conversation_prompt() -> None:
    out = assemble_report(_growth(), ReportAudience.PARENT, START, END, "Amani has grown a lot.")
    projects = _body(out.sections, SectionKey.PROJECTS)
    assert "showed strength in functionality" in projects
    assert "is still developing problem solving" in projects
    assert "Practical project v1" not in projects
    competencies = _body(out.sections, SectionKey.COMPETENCIES)
    assert "not a low result" not in competencies
    assert "photo in folder" not in competencies  # evidence notes stay with staff
    goals = _body(out.sections, SectionKey.GOALS)
    assert "She did it alone" not in goals
    prompt = _body(out.sections, SectionKey.CONVERSATION)
    assert prompt.startswith("Ask Amani to show you or describe their Arduino traffic light")
    assert "Add a pedestrian button" in prompt
    assert _body(out.sections, SectionKey.TEACHER_COMMENT) == "Amani has grown a lot."


def test_empty_period_says_so_plainly() -> None:
    out = assemble_report(_growth(), ReportAudience.TEACHER, date(2026, 1, 1), date(2026, 1, 31))
    assert _body(out.sections, SectionKey.ATTENDANCE) == "No sessions were held in this period."
    assert _body(out.sections, SectionKey.PROJECTS) == "No projects were assessed in this period."
    assert "No competencies were observed" in _body(out.sections, SectionKey.COMPETENCIES)


def test_period_rules() -> None:
    today = date(2026, 12, 15)
    validate_period(START, END, today)
    with pytest.raises(ReportInputError, match="start on or before"):
        validate_period(END, START, today)
    with pytest.raises(ReportInputError, match="future"):
        validate_period(START, date(2026, 12, 16), today)
    with pytest.raises(ReportInputError, match="about a year"):
        validate_period(date(2025, 1, 1), END, today)


def test_section_edits_must_keep_structure() -> None:
    keys = ["attendance", "projects", "competencies", "values", "goals", "teacher_comment"]
    clean = validate_sections([(k, f" {k} text ") for k in keys], ReportAudience.TEACHER)
    assert clean[0].body == "attendance text"
    assert teacher_comment_ready(clean)
    with pytest.raises(ReportInputError, match="sections, in order"):
        validate_sections([(k, "x") for k in reversed(keys)], ReportAudience.TEACHER)
    with pytest.raises(ReportInputError, match="sections, in order"):
        validate_sections([(k, "x") for k in keys], ReportAudience.PARENT)
    with pytest.raises(ReportInputError, match="Unknown"):
        validate_sections([("secret", "x")], ReportAudience.TEACHER)
    short = validate_sections([(k, "ok") for k in keys], ReportAudience.TEACHER)
    assert not teacher_comment_ready(short)
