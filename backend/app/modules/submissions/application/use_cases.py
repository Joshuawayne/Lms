"""Use cases for assignments and submissions."""

from __future__ import annotations

import uuid
from datetime import date

from app.modules.people.application.ports import PortalTxScope
from app.modules.submissions.application.ports import (
    SubmissionRepositoryPort,
    SubmissionValidationError,
)
from app.modules.submissions.domain.entities import (
    AssignmentDraft,
    AssignmentSummary,
    ReviewBoard,
    ReviewDecision,
    SubmissionDraft,
    SubmissionInputError,
)


def _validation(err: SubmissionInputError) -> SubmissionValidationError:
    return SubmissionValidationError(str(err))


class CreateAssignmentUseCase:
    def __init__(self, repo: SubmissionRepositoryPort) -> None:
        self._repo = repo

    async def execute(
        self, scope: PortalTxScope, draft: AssignmentDraft, today: date
    ) -> ReviewBoard:
        try:
            clean = draft.validated(today)
        except SubmissionInputError as err:
            raise _validation(err) from err
        assignment_id = await self._repo.create_assignment(scope, clean)
        return await self._repo.board(scope, assignment_id)


class CloseAssignmentUseCase:
    def __init__(self, repo: SubmissionRepositoryPort) -> None:
        self._repo = repo

    async def execute(self, scope: PortalTxScope, assignment_id: uuid.UUID) -> ReviewBoard:
        await self._repo.close_assignment(scope, assignment_id)
        return await self._repo.board(scope, assignment_id)


class ClassAssignmentsUseCase:
    def __init__(self, repo: SubmissionRepositoryPort) -> None:
        self._repo = repo

    async def execute(self, scope: PortalTxScope, class_id: uuid.UUID) -> list[AssignmentSummary]:
        return await self._repo.class_assignments(scope, class_id)


class ReviewBoardUseCase:
    def __init__(self, repo: SubmissionRepositoryPort) -> None:
        self._repo = repo

    async def execute(self, scope: PortalTxScope, assignment_id: uuid.UUID) -> ReviewBoard:
        return await self._repo.board(scope, assignment_id)


class RecordSubmissionUseCase:
    """Record an attempt on the learner's behalf; answers must fit the assigned version."""

    def __init__(self, repo: SubmissionRepositoryPort) -> None:
        self._repo = repo

    async def execute(
        self,
        scope: PortalTxScope,
        assignment_id: uuid.UUID,
        enrolment_id: uuid.UUID,
        draft: SubmissionDraft,
    ) -> ReviewBoard:
        board = await self._repo.board(scope, assignment_id)
        try:
            clean = draft.validated(board.blocks)
        except SubmissionInputError as err:
            raise _validation(err) from err
        await self._repo.record_submission(scope, assignment_id, enrolment_id, clean)
        return await self._repo.board(scope, assignment_id)


class ReviewSubmissionUseCase:
    def __init__(self, repo: SubmissionRepositoryPort) -> None:
        self._repo = repo

    async def execute(
        self, scope: PortalTxScope, submission_id: uuid.UUID, decision: ReviewDecision
    ) -> ReviewBoard:
        try:
            clean = decision.validated()
        except SubmissionInputError as err:
            raise _validation(err) from err
        assignment_id = await self._repo.review_submission(scope, submission_id, clean)
        return await self._repo.board(scope, assignment_id)
