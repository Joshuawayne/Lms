"""Repository contract and errors for assignments and submissions (``lms_portal``)."""

from __future__ import annotations

import uuid
from typing import Protocol

from app.modules.people.application.ports import PortalTxScope
from app.modules.submissions.domain.entities import (
    AssignmentDraft,
    AssignmentSummary,
    ReviewBoard,
    ReviewDecision,
    SubmissionDraft,
)


class SubmissionError(Exception):
    def __init__(self, message: str) -> None:
        super().__init__(message)
        self.message = message


class SubmissionNotFoundError(SubmissionError):
    pass


class SubmissionValidationError(SubmissionError):
    pass


class SubmissionConflictError(SubmissionError):
    pass


class SubmissionForbiddenError(SubmissionError):
    def __init__(
        self, message: str = "Lead-teacher or administrator authority is required."
    ) -> None:
        super().__init__(message)


class SubmissionUnavailableError(SubmissionError):
    def __init__(self) -> None:
        super().__init__("Assignments are temporarily unavailable. Please try again shortly.")


class SubmissionRepositoryPort(Protocol):
    async def create_assignment(
        self, scope: PortalTxScope, draft: AssignmentDraft
    ) -> uuid.UUID: ...

    async def close_assignment(self, scope: PortalTxScope, assignment_id: uuid.UUID) -> None: ...

    async def class_assignments(
        self, scope: PortalTxScope, class_id: uuid.UUID
    ) -> list[AssignmentSummary]: ...

    async def board(self, scope: PortalTxScope, assignment_id: uuid.UUID) -> ReviewBoard: ...

    async def record_submission(
        self,
        scope: PortalTxScope,
        assignment_id: uuid.UUID,
        enrolment_id: uuid.UUID,
        draft: SubmissionDraft,
    ) -> uuid.UUID: ...

    async def review_submission(
        self, scope: PortalTxScope, submission_id: uuid.UUID, decision: ReviewDecision
    ) -> uuid.UUID:
        """Returns the assignment id."""
