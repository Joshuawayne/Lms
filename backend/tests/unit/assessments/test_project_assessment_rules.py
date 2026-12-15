"""Unit tests for rubric drafts, project assessment drafts and assessment next steps."""

from __future__ import annotations

import uuid
from dataclasses import replace
from datetime import UTC, date, datetime

import pytest

from app.modules.assessments.application.queries.growth import evidence_from_growth
from app.modules.assessments.domain.observations import (
    LearnerGrowth,
    NextStepStatus,
    ObservationInputError,
)
from app.modules.assessments.domain.projects import (
    AssessmentDraft,
    CriterionDraft,
    CriterionResult,
    ProjectAssessment,
    RatingDraft,
    RubricDraft,
    RubricLevel,
)
from app.modules.guidance.domain.rules import NextStepSource, SuggestionKind, suggestions_for

C1, C2 = uuid.uuid4(), uuid.uuid4()


def _rubric(**over: object) -> RubricDraft:
    base: dict[str, object] = {
        "title": "  Scratch game  ",
        "description": " ",
        "criteria": (
            CriterionDraft("  Playable ", "The game starts, runs and ends."),
            CriterionDraft("Debugging", "Finds and fixes a bug, explains it."),
        ),
    }
    base.update(over)
    return RubricDraft(**base)  # type: ignore[arg-type]


def _assessment(**over: object) -> AssessmentDraft:
    base: dict[str, object] = {
        "enrolment_id": uuid.uuid4(),
        "rubric_id": uuid.uuid4(),
        "session_id": None,
        "project_title": " Traffic light ",
        "ratings": (RatingDraft(C1, RubricLevel.ACHIEVING, "  Clear  "),),
    }
    base.update(over)
    return AssessmentDraft(**base)  # type: ignore[arg-type]


def test_rubric_draft_is_normalised() -> None:
    clean = _rubric().validated()
    assert clean.title == "Scratch game"
    assert clean.description is None
    assert clean.criteria[0].label == "Playable"


@pytest.mark.parametrize(
    ("over", "message"),
    [
        ({"title": "ab"}, "title"),
        ({"criteria": ()}, "1–12 criteria"),
        ({"criteria": tuple(CriterionDraft(f"C{i}", "look for it") for i in range(13))}, "1–12"),
        ({"criteria": (CriterionDraft("Same", "look"), CriterionDraft("same", "look"))}, "twice"),
        ({"criteria": (CriterionDraft("Ok", "x"),)}, "look for"),
    ],
)
def test_rubric_draft_rejects(over: dict[str, object], message: str) -> None:
    with pytest.raises(ObservationInputError, match=message):
        _rubric(**over).validated()


def test_assessment_draft_is_normalised_and_drops_contribution_for_solo_work() -> None:
    clean = _assessment(contribution="  I wired it  ").validated()
    assert clean.project_title == "Traffic light"
    assert clean.ratings[0].comment == "Clear"
    assert clean.contribution is None


@pytest.mark.parametrize(
    ("over", "message"),
    [
        ({"ratings": ()}, "at least one"),
        (
            {
                "ratings": (
                    RatingDraft(C1, RubricLevel.BEGINNING),
                    RatingDraft(C1, RubricLevel.EXCEEDING),
                )
            },
            "once",
        ),
        ({"group_project": True, "contribution": None}, "own contribution"),
        ({"next_step": "no"}, "next step"),
        ({"ratings": (RatingDraft(C2, RubricLevel.DEVELOPING, "x" * 301),)}, "comment"),
    ],
)
def test_assessment_draft_rejects(over: dict[str, object], message: str) -> None:
    with pytest.raises(ObservationInputError, match=message):
        _assessment(**over).validated()


def _project(next_step: str | None, status: NextStepStatus | None) -> ProjectAssessment:
    return ProjectAssessment(
        id=uuid.uuid4(),
        enrolment_id=uuid.uuid4(),
        learner_name="Amani",
        class_id=uuid.uuid4(),
        class_name="Club",
        session_id=None,
        assessed_on=date(2026, 12, 5),
        project_title="Traffic light",
        group_project=False,
        contribution=None,
        overall_feedback=None,
        evidence_note=None,
        next_step=next_step,
        next_step_status=status,
        follow_up_note=None,
        followed_up_at=None,
        recorded_at=datetime(2026, 12, 5, tzinfo=UTC),
        recorded_by=None,
        rubric_id=uuid.uuid4(),
        rubric_family_id=uuid.uuid4(),
        rubric_version=1,
        rubric_title="Practical project",
        criteria=(
            CriterionResult(C1, 1, "Understanding", "x", RubricLevel.ACHIEVING, None),
            CriterionResult(C2, 2, "Creativity", "y", None, None),
        ),
    )


def test_unrated_criteria_count_as_not_assessed() -> None:
    assert _project(None, None).rated == 1


def test_open_assessment_next_steps_become_follow_ups() -> None:
    growth = LearnerGrowth(
        enrolment_id=uuid.uuid4(),
        enrolment_status="active",
        enrolled_on=date(2026, 11, 1),
        learner_name="Amani",
        class_id=uuid.uuid4(),
        class_name="Club",
        program_title="Coding",
        attendance=(),
        observations=(),
        assessments=(
            _project("Add a pedestrian button", NextStepStatus.OPEN),
            _project("Old step", NextStepStatus.DONE),
        ),
    )
    evidence = evidence_from_growth(growth)
    assert [s.next_step for s in evidence.open_next_steps] == ["Add a pedestrian button"]
    assert evidence.open_next_steps[0].source is NextStepSource.ASSESSMENT
    assert evidence.observations_total == 0  # assessments are not observations
    found = suggestions_for(replace(evidence))
    assert found[0].kind is SuggestionKind.FOLLOW_UP_NEXT_STEP
    assert found[0].source is NextStepSource.ASSESSMENT
    assert "in a project assessment" in found[0].reason
