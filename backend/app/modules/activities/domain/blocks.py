"""The versioned block contract shared by the activity builder and player (contract version 1).

An activity is an ordered list of blocks: ``{"id": "b1", "type": "<family>", "data": {...}}``.
Each reserved family has one validator here; the frontend has a matching editor and renderer.
A genuinely new interaction therefore needs all three (plan.md "Our activity builder and player").

Validation normalises text (trims, drops empty optional values) and rejects anything outside the
contract, including unknown fields, so stored activities always mean exactly what the player shows.
Branching ("decision") targets must point at another block in the same activity or "end".
No learner code is executed: "code" blocks carry starter code and hints only.
"""

from __future__ import annotations

import re
from collections.abc import Callable
from dataclasses import dataclass
from enum import StrEnum
from typing import Any

CONTRACT_VERSION = 1
MAX_BLOCKS = 60
TEXT_MAX = 4000
SHORT_MAX = 300
LIST_MAX = 12
CODE_MAX = 20_000
BLOCK_ID = re.compile(r"^[a-z0-9][a-z0-9_-]{0,31}$")
URL = re.compile(r"^https?://[^\s]{3,490}$", re.IGNORECASE)


class BlockType(StrEnum):
    INSTRUCTION = "instruction"
    RESOURCE = "resource"
    QUESTION = "question"
    VIDEO = "video"
    DECISION = "decision"
    CODE = "code"
    PROJECT = "project"
    REFLECTION = "reflection"


class ActivityCategory(StrEnum):
    LESSON = "lesson"
    WORKSHEET = "worksheet"
    QUIZ = "quiz"
    INTERACTIVE_VIDEO = "interactive_video"
    BRANCHING = "branching"
    CODING = "coding"
    PROJECT = "project"
    REFLECTION = "reflection"


CODE_LANGUAGES = ("scratch", "blockly", "python", "arduino", "html", "javascript", "other")
QUESTION_KINDS = ("single_choice", "short_answer")


class BlockValidationError(ValueError):
    """A block or activity breaks the contract. The message names the block."""


@dataclass(frozen=True, slots=True)
class Block:
    id: str
    type: BlockType
    data: dict[str, Any]

    def as_json(self) -> dict[str, Any]:
        return {"id": self.id, "type": self.type.value, "data": self.data}


# ─── field helpers ──────────────────────────────────────────────────────────


def _only(data: dict[str, Any], allowed: set[str], where: str) -> None:
    extra = set(data) - allowed
    if extra:
        raise BlockValidationError(f"{where}: unexpected field(s) {', '.join(sorted(extra))}.")


def _text(
    data: dict[str, Any], key: str, where: str, *, required: bool = True, limit: int = TEXT_MAX
) -> str | None:
    value = data.get(key)
    if value is None or (isinstance(value, str) and not value.strip()):
        if required:
            raise BlockValidationError(f"{where}: '{key}' is required.")
        return None
    if not isinstance(value, str):
        raise BlockValidationError(f"{where}: '{key}' must be text.")
    text = value.strip()
    if len(text) > limit:
        raise BlockValidationError(f"{where}: '{key}' must be at most {limit} characters.")
    return text


def _url(data: dict[str, Any], key: str, where: str, *, required: bool = True) -> str | None:
    value = _text(data, key, where, required=required, limit=500)
    if value is not None and not URL.match(value):
        raise BlockValidationError(f"{where}: '{key}' must be a web link starting with http(s)://.")
    return value


def _text_list(
    data: dict[str, Any], key: str, where: str, *, min_items: int = 0, limit: int = SHORT_MAX
) -> list[str]:
    raw = data.get(key, [])
    if not isinstance(raw, list):
        raise BlockValidationError(f"{where}: '{key}' must be a list.")
    if any(not isinstance(i, str) for i in raw):
        raise BlockValidationError(f"{where}: every item in '{key}' must be text.")
    items = [i.strip() for i in raw if i.strip()]
    if not min_items <= len(items) <= LIST_MAX:
        raise BlockValidationError(f"{where}: '{key}' needs {min_items}–{LIST_MAX} items.")
    for item in items:
        if len(item) > limit:
            raise BlockValidationError(
                f"{where}: items in '{key}' must be at most {limit} characters."
            )
    return items


def _option_id(value: Any, where: str) -> str:
    if not isinstance(value, str) or not BLOCK_ID.match(value):
        raise BlockValidationError(f"{where}: option ids must be short lowercase codes.")
    return value


# ─── one validator per block family ─────────────────────────────────────────


def _instruction(data: dict[str, Any], where: str) -> dict[str, Any]:
    _only(data, {"text"}, where)
    return {"text": _text(data, "text", where)}


def _resource(data: dict[str, Any], where: str) -> dict[str, Any]:
    _only(data, {"title", "url", "note"}, where)
    out: dict[str, Any] = {
        "title": _text(data, "title", where, limit=120),
        "url": _url(data, "url", where),
    }
    note = _text(data, "note", where, required=False, limit=SHORT_MAX)
    if note:
        out["note"] = note
    return out


def _question(data: dict[str, Any], where: str) -> dict[str, Any]:
    _only(data, {"prompt", "kind", "options", "correct_option_id", "feedback"}, where)
    kind = data.get("kind")
    if kind not in QUESTION_KINDS:
        raise BlockValidationError(f"{where}: 'kind' must be one of {', '.join(QUESTION_KINDS)}.")
    out: dict[str, Any] = {"prompt": _text(data, "prompt", where, limit=1000), "kind": kind}
    raw_options = data.get("options", [])
    if not isinstance(raw_options, list):
        raise BlockValidationError(f"{where}: 'options' must be a list.")
    options = []
    for opt in raw_options:
        if not isinstance(opt, dict):
            raise BlockValidationError(f"{where}: each option needs an id and text.")
        _only(opt, {"id", "text"}, where)
        options.append(
            {"id": _option_id(opt.get("id"), where), "text": _text(opt, "text", where, limit=200)}
        )
    if kind == "single_choice":
        if not 2 <= len(options) <= 8:
            raise BlockValidationError(f"{where}: a choice question needs 2–8 options.")
        ids = [o["id"] for o in options]
        if len(set(ids)) != len(ids):
            raise BlockValidationError(f"{where}: option ids must be unique.")
        correct = data.get("correct_option_id")
        if correct is not None and correct not in ids:
            raise BlockValidationError(f"{where}: the correct answer must be one of the options.")
        out["options"] = options
        if correct is not None:
            out["correct_option_id"] = correct
    else:
        if options or data.get("correct_option_id") is not None:
            raise BlockValidationError(f"{where}: a short-answer question has no options.")
        out["options"] = []
    feedback = _text(data, "feedback", where, required=False, limit=SHORT_MAX)
    if feedback:
        out["feedback"] = feedback
    return out


def _video(data: dict[str, Any], where: str) -> dict[str, Any]:
    _only(data, {"url", "prompts"}, where)
    raw = data.get("prompts", [])
    if not isinstance(raw, list) or len(raw) > LIST_MAX:
        raise BlockValidationError(f"{where}: 'prompts' must be a list of up to {LIST_MAX}.")
    prompts: list[dict[str, Any]] = []
    for p in raw:
        if not isinstance(p, dict):
            raise BlockValidationError(f"{where}: each video prompt needs a time and text.")
        _only(p, {"at_seconds", "prompt"}, where)
        at = p.get("at_seconds")
        if not isinstance(at, int) or isinstance(at, bool) or not 0 <= at <= 6 * 3600:
            raise BlockValidationError(f"{where}: 'at_seconds' must be whole seconds.")
        prompts.append({"at_seconds": at, "prompt": _text(p, "prompt", where, limit=SHORT_MAX)})
    prompts.sort(key=lambda p: int(p["at_seconds"]))
    return {"url": _url(data, "url", where), "prompts": prompts}


def _decision(data: dict[str, Any], where: str) -> dict[str, Any]:
    _only(data, {"prompt", "choices"}, where)
    raw = data.get("choices", [])
    if not isinstance(raw, list) or not 2 <= len(raw) <= 6:
        raise BlockValidationError(f"{where}: a decision needs 2–6 choices.")
    choices = []
    for c in raw:
        if not isinstance(c, dict):
            raise BlockValidationError(f"{where}: each choice needs an id, label and next step.")
        _only(c, {"id", "label", "goto"}, where)
        goto = c.get("goto")
        if not isinstance(goto, str) or not (goto == "end" or BLOCK_ID.match(goto)):
            raise BlockValidationError(f"{where}: 'goto' must name a block or 'end'.")
        choices.append(
            {
                "id": _option_id(c.get("id"), where),
                "label": _text(c, "label", where, limit=200),
                "goto": goto,
            }
        )
    if len({c["id"] for c in choices}) != len(choices):
        raise BlockValidationError(f"{where}: choice ids must be unique.")
    return {"prompt": _text(data, "prompt", where, limit=1000), "choices": choices}


def _code(data: dict[str, Any], where: str) -> dict[str, Any]:
    _only(data, {"language", "starter", "hints"}, where)
    language = data.get("language")
    if language not in CODE_LANGUAGES:
        raise BlockValidationError(
            f"{where}: 'language' must be one of {', '.join(CODE_LANGUAGES)}."
        )
    starter = data.get("starter", "")
    if not isinstance(starter, str) or len(starter) > CODE_MAX:
        raise BlockValidationError(
            f"{where}: starter code must be text up to {CODE_MAX} characters."
        )
    return {
        "language": language,
        "starter": starter.rstrip(),
        "hints": _text_list(data, "hints", where),
    }


def _project(data: dict[str, Any], where: str) -> dict[str, Any]:
    _only(data, {"brief", "milestones", "group_work", "rubric_family_id"}, where)
    group = data.get("group_work", False)
    if not isinstance(group, bool):
        raise BlockValidationError(f"{where}: 'group_work' must be true or false.")
    out: dict[str, Any] = {
        "brief": _text(data, "brief", where),
        "milestones": _text_list(data, "milestones", where),
        "group_work": group,
    }
    rubric = data.get("rubric_family_id")
    if rubric is not None:
        if not isinstance(rubric, str) or not re.match(r"^[0-9a-f-]{36}$", rubric, re.IGNORECASE):
            raise BlockValidationError(f"{where}: 'rubric_family_id' must be a rubric id.")
        out["rubric_family_id"] = rubric.lower()
    return out


def _reflection(data: dict[str, Any], where: str) -> dict[str, Any]:
    _only(data, {"prompts"}, where)
    return {"prompts": _text_list(data, "prompts", where, min_items=1)}


VALIDATORS: dict[BlockType, Callable[[dict[str, Any], str], dict[str, Any]]] = {
    BlockType.INSTRUCTION: _instruction,
    BlockType.RESOURCE: _resource,
    BlockType.QUESTION: _question,
    BlockType.VIDEO: _video,
    BlockType.DECISION: _decision,
    BlockType.CODE: _code,
    BlockType.PROJECT: _project,
    BlockType.REFLECTION: _reflection,
}


def validate_blocks(raw: Any, *, allow_empty: bool = True) -> tuple[Block, ...]:
    """Validate and normalise a list of blocks; raise BlockValidationError naming the problem."""
    if not isinstance(raw, list):
        raise BlockValidationError("Blocks must be a list.")
    if len(raw) > MAX_BLOCKS:
        raise BlockValidationError(f"An activity can have at most {MAX_BLOCKS} blocks.")
    if not raw and not allow_empty:
        raise BlockValidationError("Add at least one block.")
    blocks: list[Block] = []
    seen: set[str] = set()
    for index, item in enumerate(raw, start=1):
        where = f"Block {index}"
        if not isinstance(item, dict):
            raise BlockValidationError(f"{where}: must be an object.")
        _only(item, {"id", "type", "data"}, where)
        block_id = item.get("id")
        if not isinstance(block_id, str) or not BLOCK_ID.match(block_id):
            raise BlockValidationError(f"{where}: needs a short lowercase id.")
        if block_id in seen:
            raise BlockValidationError(f"{where}: id '{block_id}' is used twice.")
        seen.add(block_id)
        try:
            block_type = BlockType(str(item.get("type")))
        except ValueError as err:
            raise BlockValidationError(
                f"{where}: unknown block type '{item.get('type')}'."
            ) from err
        data = item.get("data", {})
        if not isinstance(data, dict):
            raise BlockValidationError(f"{where}: 'data' must be an object.")
        blocks.append(
            Block(
                block_id, block_type, VALIDATORS[block_type](data, f"{where} ({block_type.value})")
            )
        )
    for index, block in enumerate(blocks, start=1):
        if block.type is BlockType.DECISION:
            for choice in block.data["choices"]:
                target = choice["goto"]
                if target != "end" and (target not in seen or target == block.id):
                    raise BlockValidationError(
                        f"Block {index} (decision): choice '{choice['label']}' points at "
                        f"'{target}', which is not another block in this activity."
                    )
    return tuple(blocks)


def check_answers(blocks: tuple[Block, ...], answers: dict[str, Any]) -> dict[str, Any]:
    """Check objective answers (single-choice questions with a correct option).

    Returns per-question results for feedback; short answers are left for the teacher. This is
    a learning check, not a grade: it is never stored as a score.
    """
    results: dict[str, Any] = {}
    for block in blocks:
        if block.type is not BlockType.QUESTION or block.id not in answers:
            continue
        given = answers[block.id]
        correct = block.data.get("correct_option_id")
        if block.data["kind"] == "single_choice" and correct is not None:
            results[block.id] = {"given": given, "correct": given == correct}
        else:
            results[block.id] = {"given": given, "correct": None}
    return results


def validate_answers(blocks: tuple[Block, ...], answers: Any) -> dict[str, Any]:
    """Answers recorded with a submission: question block id → option id or short text."""
    if answers is None:
        return {}
    if not isinstance(answers, dict):
        raise BlockValidationError("Answers must map question ids to answers.")
    questions = {b.id: b for b in blocks if b.type is BlockType.QUESTION}
    clean: dict[str, Any] = {}
    for key, value in answers.items():
        block = questions.get(key)
        if block is None:
            raise BlockValidationError(f"'{key}' is not a question in this activity version.")
        if block.data["kind"] == "single_choice":
            if value not in {o["id"] for o in block.data["options"]}:
                raise BlockValidationError(f"Answer to '{key}' must be one of its options.")
            clean[key] = value
        else:
            if not isinstance(value, str) or not value.strip() or len(value) > 2000:
                raise BlockValidationError(f"Answer to '{key}' must be text up to 2000 characters.")
            clean[key] = value.strip()
    return clean


def blocks_from_stored(raw: list[dict[str, Any]] | None) -> tuple[Block, ...]:
    """Blocks read back from storage were validated on write; map them without re-validating."""
    return tuple(Block(b["id"], BlockType(b["type"]), dict(b.get("data") or {})) for b in raw or [])


def for_learner(blocks: tuple[Block, ...]) -> list[dict[str, Any]]:
    """Blocks as a learner receives them: answer keys and their explanations stay on the server."""
    out: list[dict[str, Any]] = []
    for b in blocks:
        data = dict(b.data)
        if b.type is BlockType.QUESTION:
            data.pop("correct_option_id", None)
            data.pop("feedback", None)
        out.append({"id": b.id, "type": b.type.value, "data": data})
    return out


def check_for_learner(
    blocks: tuple[Block, ...], answers: dict[str, Any]
) -> dict[str, dict[str, Any]]:
    """Per-question "check my answer" for a learner.

    Only choice questions with a known correct option are checked. The teacher's explanation is
    returned with every checked answer, right or wrong, because explaining helps either way.
    """
    results: dict[str, dict[str, Any]] = {}
    for block in blocks:
        if block.type is not BlockType.QUESTION or block.id not in answers:
            continue
        correct = block.data.get("correct_option_id")
        if block.data.get("kind") != "single_choice" or correct is None:
            continue
        results[block.id] = {
            "correct": answers[block.id] == correct,
            "feedback": block.data.get("feedback"),
        }
    return results
