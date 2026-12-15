"""Unit tests for private reflection drafts."""

from __future__ import annotations

import uuid

import pytest

from app.modules.guidance.domain.reflections import (
    PROMPTS,
    ReflectionDraft,
    ReflectionInputError,
    ReflectionKind,
)


def test_every_kind_has_three_prompts() -> None:
    assert set(PROMPTS) == set(ReflectionKind)
    for p in PROMPTS.values():
        assert p.what_worked and p.what_to_change and p.notes


def test_draft_is_trimmed_and_blank_answers_become_none() -> None:
    clean = ReflectionDraft(ReflectionKind.GENERAL, "  Pairing worked  ", "   ", None).validated()
    assert clean.what_worked == "Pairing worked"
    assert clean.what_to_change is None


@pytest.mark.parametrize(
    ("draft", "message"),
    [
        (ReflectionDraft(ReflectionKind.GENERAL, " ", "", None), "a few words"),
        (ReflectionDraft(ReflectionKind.SESSION, "Good energy", None, None), "needs a session"),
        (
            ReflectionDraft(ReflectionKind.LEARNER_SUPPORT, "Tried pairing", None, None),
            "needs a learner",
        ),
        (
            ReflectionDraft(ReflectionKind.GENERAL, "Note", None, None, session_id=uuid.uuid4()),
            "not linked",
        ),
        (
            ReflectionDraft(
                ReflectionKind.SESSION,
                "Note",
                None,
                None,
                session_id=uuid.uuid4(),
                enrolment_id=uuid.uuid4(),
            ),
            "Only a learner-support",
        ),
        (ReflectionDraft(ReflectionKind.GENERAL, "x" * 2001, None, None), "at most 2000"),
    ],
)
def test_draft_rules(draft: ReflectionDraft, message: str) -> None:
    with pytest.raises(ReflectionInputError, match=message):
        draft.validated()
