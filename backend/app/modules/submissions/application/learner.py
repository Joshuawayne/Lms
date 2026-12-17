"""The learner's own work: assignments, drafts, handing in, checking answers, goals, portfolio."""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import Any, Protocol

from app.modules.activities.domain.blocks import (
    BlockValidationError,
    blocks_from_stored,
    check_for_learner,
    for_learner,
    validate_answers,
)
from app.modules.people.application.ports import PortalTxScope
from app.modules.submissions.application.ports import (
    SubmissionNotFoundError,
    SubmissionValidationError,
)
from app.modules.submissions.domain.learner_work import (
    LearnerAssignmentSummary,
    LearnerWorkError,
    LearningEvent,
    validate_client_events,
    validate_evidence_url,
)


class LearnerWorkRepositoryPort(Protocol):
    async def learner_assignments(self, scope: PortalTxScope) -> list[LearnerAssignmentSummary]: ...
    async def learner_assignment(
        self, scope: PortalTxScope, assignment_id: uuid.UUID
    ) -> dict[str, Any]: ...
    async def save_learner_draft(
        self,
        scope: PortalTxScope,
        assignment_id: uuid.UUID,
        answers: dict[str, Any],
        note: str | None,
        url: str | None,
    ) -> datetime: ...
    async def learner_submit(
        self,
        scope: PortalTxScope,
        assignment_id: uuid.UUID,
        answers: dict[str, Any],
        note: str | None,
        url: str | None,
        shared_device: bool,
    ) -> uuid.UUID: ...
    async def log_learning_events(
        self, scope: PortalTxScope, events: list[LearningEvent], shared_device: bool
    ) -> int: ...
    async def learner_feedback(self, scope: PortalTxScope) -> list[dict[str, Any]]: ...
    async def learner_goals(self, scope: PortalTxScope) -> dict[str, Any]: ...
    async def add_learner_goal(self, scope: PortalTxScope, text: str) -> uuid.UUID: ...
    async def set_learner_goal_status(
        self, scope: PortalTxScope, goal_id: uuid.UUID, status: str
    ) -> None: ...
    async def learner_portfolio(self, scope: PortalTxScope) -> list[dict[str, Any]]: ...
    async def save_portfolio_story(
        self, scope: PortalTxScope, submission_id: uuid.UUID, story: dict[str, Any]
    ) -> None: ...


def _invalid(err: Exception) -> SubmissionValidationError:
    return SubmissionValidationError(str(err))


class LearnerAssignmentUseCase:
    """One assignment for the learner: content without answer keys, their draft and attempts."""

    def __init__(self, repo: LearnerWorkRepositoryPort) -> None:
        self._repo = repo

    async def execute(self, scope: PortalTxScope, assignment_id: uuid.UUID) -> dict[str, Any]:
        doc = await self._repo.learner_assignment(scope, assignment_id)
        if not doc:
            raise SubmissionNotFoundError("Assignment not found.")
        blocks = blocks_from_stored(doc.get("blocks"))
        latest = (doc.get("attempts") or [None])[0]
        can_submit = doc.get("status") == "open" and (
            latest is None or latest.get("status") == "revision_requested"
        )
        return {**doc, "blocks": for_learner(blocks), "can_submit": can_submit}


class _WithBlocks:
    def __init__(self, repo: LearnerWorkRepositoryPort) -> None:
        self._repo = repo

    async def _answers(
        self, scope: PortalTxScope, assignment_id: uuid.UUID, answers: dict[str, Any] | None
    ) -> tuple[Any, dict[str, Any]]:
        doc = await self._repo.learner_assignment(scope, assignment_id)
        if not doc:
            raise SubmissionNotFoundError("Assignment not found.")
        blocks = blocks_from_stored(doc.get("blocks"))
        cleaned_input = {k: v for k, v in (answers or {}).items() if v not in (None, "")}
        try:
            return blocks, validate_answers(blocks, cleaned_input)
        except BlockValidationError as err:
            raise _invalid(err) from err


class SaveDraftUseCase(_WithBlocks):
    async def execute(
        self,
        scope: PortalTxScope,
        assignment_id: uuid.UUID,
        answers: dict[str, Any] | None,
        note: str | None,
        url: str | None,
    ) -> datetime:
        _, clean = await self._answers(scope, assignment_id, answers)
        try:
            link = validate_evidence_url(url)
        except LearnerWorkError as err:
            raise _invalid(err) from err
        return await self._repo.save_learner_draft(scope, assignment_id, clean, note, link)


class SubmitWorkUseCase(_WithBlocks):
    async def execute(
        self,
        scope: PortalTxScope,
        assignment_id: uuid.UUID,
        answers: dict[str, Any] | None,
        note: str | None,
        url: str | None,
        shared_device: bool,
    ) -> uuid.UUID:
        _, clean = await self._answers(scope, assignment_id, answers)
        try:
            link = validate_evidence_url(url)
        except LearnerWorkError as err:
            raise _invalid(err) from err
        return await self._repo.learner_submit(
            scope, assignment_id, clean, note, link, shared_device
        )


class CheckAnswersUseCase(_WithBlocks):
    """Check choice answers for learning, log each check as an event; nothing is scored."""

    async def execute(
        self,
        scope: PortalTxScope,
        assignment_id: uuid.UUID,
        answers: dict[str, Any] | None,
        elapsed_ms: dict[str, int] | None,
        shared_device: bool,
    ) -> dict[str, dict[str, Any]]:
        blocks, clean = await self._answers(scope, assignment_id, answers)
        results = check_for_learner(blocks, clean)
        events = [
            LearningEvent(
                "answer_checked",
                assignment_id,
                block_id,
                bool(result["correct"]),
                (elapsed_ms or {}).get(block_id),
            )
            for block_id, result in results.items()
        ]
        if events:
            await self._repo.log_learning_events(scope, events, shared_device)
        return results


class LogEventsUseCase:
    def __init__(self, repo: LearnerWorkRepositoryPort) -> None:
        self._repo = repo

    async def execute(
        self, scope: PortalTxScope, raw: list[dict[str, Any]], shared_device: bool
    ) -> int:
        try:
            events = validate_client_events(raw)
        except LearnerWorkError as err:
            raise _invalid(err) from err
        if not events:
            return 0
        return await self._repo.log_learning_events(scope, events, shared_device)
