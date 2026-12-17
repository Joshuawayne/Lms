from __future__ import annotations

import pytest

from app.modules.activities.domain.blocks import blocks_from_stored, check_for_learner, for_learner
from app.modules.submissions.domain.learner_work import (
    LearnerWorkError,
    validate_client_events,
    validate_evidence_url,
)

RAW = [
    {"id": "t1", "type": "instruction", "data": {"text": "Read this"}},
    {
        "id": "q1",
        "type": "question",
        "data": {
            "kind": "single_choice",
            "prompt": "Loop?",
            "options": [{"id": "a", "text": "Repeat"}, {"id": "b", "text": "Stop"}],
            "correct_option_id": "a",
            "feedback": "A loop repeats.",
        },
    },
    {"id": "q2", "type": "question", "data": {"kind": "short_text", "prompt": "Why?"}},
]
BLOCKS = blocks_from_stored(RAW)


def test_for_learner_hides_answer_keys() -> None:
    clean = for_learner(BLOCKS)
    q = next(b for b in clean if b["id"] == "q1")
    assert "correct_option_id" not in q["data"] and "feedback" not in q["data"]
    assert q["data"]["options"][0]["text"] == "Repeat"
    assert BLOCKS[1].data["correct_option_id"] == "a"  # original untouched


def test_check_only_marks_answered_choice_questions() -> None:
    results = check_for_learner(BLOCKS, {"q1": "b", "q2": "because"})
    assert results == {"q1": {"correct": False, "feedback": "A loop repeats."}}
    assert check_for_learner(BLOCKS, {"q1": "a"})["q1"]["correct"] is True
    assert check_for_learner(BLOCKS, {}) == {}


def test_client_events_are_limited() -> None:
    ok = validate_client_events([{"event_type": "hint_opened", "block_id": "q1", "elapsed_ms": 10}])
    assert ok[0].as_json()["event_type"] == "hint_opened"
    for bad in (
        [{"event_type": "submitted"}],
        [{"event_type": "hint_opened", "block_id": "bad id!"}],
        [{"event_type": "hint_opened", "elapsed_ms": -1}],
        [{"event_type": "hint_opened"}] * 51,
    ):
        with pytest.raises(LearnerWorkError):
            validate_client_events(bad)


@pytest.mark.parametrize("url", ["javascript:alert(1)", "ftp://x.test/a", "notaurl"])
def test_evidence_url_must_be_web_link(url: str) -> None:
    with pytest.raises(LearnerWorkError):
        validate_evidence_url(url)


def test_evidence_url_accepts_https_and_blank() -> None:
    assert (
        validate_evidence_url("https://scratch.mit.edu/projects/1")
        == "https://scratch.mit.edu/projects/1"
    )
    assert validate_evidence_url("  ") is None
    assert validate_evidence_url(None) is None
