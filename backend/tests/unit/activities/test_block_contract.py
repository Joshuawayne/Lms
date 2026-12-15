"""Unit tests for the activity block contract (builder ↔ player)."""

from __future__ import annotations

import re
from pathlib import Path
from typing import Any

import pytest

from app.modules.activities.domain.blocks import (
    BlockType,
    BlockValidationError,
    check_answers,
    validate_answers,
    validate_blocks,
)
from app.modules.activities.domain.entities import ActivityContent

QUIZ: list[dict[str, Any]] = [
    {
        "id": "q1",
        "type": "question",
        "data": {
            "prompt": "  What does a loop do? ",
            "kind": "single_choice",
            "options": [{"id": "a", "text": "Repeats"}, {"id": "b", "text": "Stops"}],
            "correct_option_id": "a",
        },
    },
    {
        "id": "q2",
        "type": "question",
        "data": {"prompt": "Describe a loop.", "kind": "short_answer"},
    },
]


def test_every_reserved_family_has_a_validator() -> None:
    blocks = validate_blocks(
        [
            {"id": "i", "type": "instruction", "data": {"text": " Build it "}},
            {"id": "r", "type": "resource", "data": {"title": "Guide", "url": "https://x.org/a"}},
            *QUIZ,
            {
                "id": "v",
                "type": "video",
                "data": {
                    "url": "https://video.example/1",
                    "prompts": [
                        {"at_seconds": 90, "prompt": "Why?"},
                        {"at_seconds": 10, "prompt": "What?"},
                    ],
                },
            },
            {
                "id": "d",
                "type": "decision",
                "data": {
                    "prompt": "Which path?",
                    "choices": [
                        {"id": "x", "label": "Hardware", "goto": "c"},
                        {"id": "y", "label": "Finish", "goto": "end"},
                    ],
                },
            },
            {
                "id": "c",
                "type": "code",
                "data": {"language": "python", "starter": "print(1)\n\n", "hints": [" Try "]},
            },
            {
                "id": "p",
                "type": "project",
                "data": {"brief": "Robot", "milestones": ["Wire"], "group_work": True},
            },
            {"id": "f", "type": "reflection", "data": {"prompts": ["What worked?"]}},
        ]
    )
    assert {b.type for b in blocks} == set(BlockType)
    by_id = {b.id: b for b in blocks}
    assert by_id["i"].data["text"] == "Build it"
    assert by_id["q1"].data["prompt"] == "What does a loop do?"
    assert by_id["q2"].data["options"] == []
    assert [p["at_seconds"] for p in by_id["v"].data["prompts"]] == [10, 90]
    assert by_id["c"].data == {"language": "python", "starter": "print(1)", "hints": ["Try"]}


@pytest.mark.parametrize(
    ("blocks", "message"),
    [
        ("nope", "must be a list"),
        ([{"id": "A!", "type": "instruction", "data": {"text": "x"}}], "short lowercase id"),
        (
            [
                {"id": "a", "type": "instruction", "data": {"text": "x"}},
                {"id": "a", "type": "instruction", "data": {"text": "y"}},
            ],
            "used twice",
        ),
        ([{"id": "a", "type": "hologram", "data": {}}], "unknown block type"),
        (
            [{"id": "a", "type": "instruction", "data": {"text": "x", "html": "<b>"}}],
            "unexpected field",
        ),
        (
            [{"id": "a", "type": "resource", "data": {"title": "x", "url": "javascript:alert(1)"}}],
            "web link",
        ),
        (
            [
                {
                    "id": "a",
                    "type": "question",
                    "data": {
                        "prompt": "x",
                        "kind": "single_choice",
                        "options": [{"id": "a", "text": "only"}],
                    },
                }
            ],
            "2–8 options",
        ),
        (
            [
                {
                    "id": "a",
                    "type": "question",
                    "data": {
                        "prompt": "x",
                        "kind": "single_choice",
                        "options": [{"id": "a", "text": "1"}, {"id": "b", "text": "2"}],
                        "correct_option_id": "z",
                    },
                }
            ],
            "one of the options",
        ),
        (
            [
                {
                    "id": "d",
                    "type": "decision",
                    "data": {
                        "prompt": "x",
                        "choices": [
                            {"id": "a", "label": "1", "goto": "missing"},
                            {"id": "b", "label": "2", "goto": "end"},
                        ],
                    },
                }
            ],
            "not another block",
        ),
        (
            [
                {
                    "id": "d",
                    "type": "decision",
                    "data": {
                        "prompt": "x",
                        "choices": [
                            {"id": "a", "label": "1", "goto": "d"},
                            {"id": "b", "label": "2", "goto": "end"},
                        ],
                    },
                }
            ],
            "not another block",
        ),
        ([{"id": "c", "type": "code", "data": {"language": "cobol", "starter": ""}}], "language"),
        ([{"id": "f", "type": "reflection", "data": {"prompts": []}}], "1–12 items"),
        (
            [{"id": f"b{i}", "type": "instruction", "data": {"text": "x"}} for i in range(61)],
            "at most 60",
        ),
    ],
)
def test_contract_rejects(blocks: Any, message: str) -> None:
    with pytest.raises(BlockValidationError, match=message):
        validate_blocks(blocks)


def test_publishing_needs_at_least_one_block_and_a_title() -> None:
    assert ActivityContent.parse("Draft", None, "lesson", []).blocks == ()
    with pytest.raises(BlockValidationError, match="at least one block"):
        ActivityContent.parse("Draft", None, "lesson", [], publishing=True)
    with pytest.raises(BlockValidationError, match="title"):
        ActivityContent.parse("ab", None, "lesson", [])
    with pytest.raises(BlockValidationError, match="category"):
        ActivityContent.parse("Fine title", None, "exam", [])


def test_answers_are_checked_for_feedback_only() -> None:
    blocks = validate_blocks(QUIZ)
    answers = validate_answers(blocks, {"q1": "b", "q2": "  It repeats  "})
    assert answers == {"q1": "b", "q2": "It repeats"}
    assert check_answers(blocks, answers) == {
        "q1": {"given": "b", "correct": False},
        "q2": {"given": "It repeats", "correct": None},
    }
    with pytest.raises(BlockValidationError, match="not a question"):
        validate_answers(blocks, {"zz": "a"})
    with pytest.raises(BlockValidationError, match="one of its options"):
        validate_answers(blocks, {"q1": "c"})


def test_seeded_templates_meet_the_contract() -> None:
    """The templates inserted by the migration must validate, or duplicates could not be saved."""
    import json

    root = Path(__file__).resolve().parents[4]
    sql = (
        root / "supabase/migrations/20261222000001_activities_assignments_submissions.sql"
    ).read_text()
    found = re.findall(r"'(\[\{.*?\}\])'::jsonb", sql, re.DOTALL)
    assert len(found) == 3
    for raw in found:
        blocks = validate_blocks(json.loads(raw.replace("''", "'")), allow_empty=False)
        assert blocks
