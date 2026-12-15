"""Unit tests for assignment, submission and review rules."""

from __future__ import annotations

import uuid
from datetime import date

import pytest

from app.modules.activities.domain.blocks import validate_blocks
from app.modules.submissions.domain.entities import (
    AssignmentDraft,
    ReviewDecision,
    SubmissionDraft,
    SubmissionInputError,
    SubmissionStatus,
)

TODAY = date(2026, 12, 15)
BLOCKS = validate_blocks(
    [
        {
            "id": "q1",
            "type": "question",
            "data": {
                "prompt": "Loop?",
                "kind": "single_choice",
                "options": [{"id": "a", "text": "Repeats"}, {"id": "b", "text": "Stops"}],
            },
        }
    ]
)


def test_assignment_rules() -> None:
    draft = AssignmentDraft(uuid.uuid4(), uuid.uuid4(), "  Traffic light ", "  ", TODAY)
    clean = draft.validated(TODAY)
    assert clean.title == "Traffic light" and clean.instructions is None
    with pytest.raises(SubmissionInputError, match="past"):
        AssignmentDraft(
            uuid.uuid4(), uuid.uuid4(), "Traffic light", None, date(2026, 12, 14)
        ).validated(TODAY)
    with pytest.raises(SubmissionInputError, match="title"):
        AssignmentDraft(uuid.uuid4(), uuid.uuid4(), "ab", None, None).validated(TODAY)


def test_submission_needs_some_evidence_and_valid_answers() -> None:
    assert SubmissionDraft(" Built it ", None).validated(BLOCKS).evidence_note == "Built it"
    assert SubmissionDraft(None, None, {"q1": "a"}).validated(BLOCKS).answers == {"q1": "a"}
    with pytest.raises(SubmissionInputError, match="some evidence"):
        SubmissionDraft("  ", " ").validated(BLOCKS)
    with pytest.raises(SubmissionInputError, match="http"):
        SubmissionDraft(None, "ftp://x").validated(BLOCKS)
    with pytest.raises(SubmissionInputError, match="not a question"):
        SubmissionDraft(None, None, {"q9": "a"}).validated(BLOCKS)


def test_review_needs_specific_feedback() -> None:
    ok = ReviewDecision(
        SubmissionStatus.REVIEWED, " Testing each LED found the fault. ", " "
    ).validated()
    assert ok.feedback.startswith("Testing") and ok.next_step is None
    with pytest.raises(SubmissionInputError, match="specific feedback"):
        ReviewDecision(SubmissionStatus.REVIEWED, "ok", None).validated()
    with pytest.raises(SubmissionInputError, match="Decide"):
        ReviewDecision(SubmissionStatus.SUBMITTED, "Great work here", None).validated()
