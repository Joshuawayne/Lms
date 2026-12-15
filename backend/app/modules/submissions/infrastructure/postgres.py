"""PostgreSQL adapter for assignments and submissions, running as ``lms_portal``."""

from __future__ import annotations

import uuid
from collections.abc import Generator
from contextlib import contextmanager
from datetime import date, datetime
from typing import Any

import psycopg
from psycopg.rows import dict_row
from psycopg.types.json import Jsonb

from app.infrastructure.database.connection import AsyncConnectionFactory
from app.infrastructure.database.portal_scope import apply_portal_tx_scope
from app.modules.activities.domain.blocks import ActivityCategory, blocks_from_stored
from app.modules.people.application.ports import PortalTxScope
from app.modules.submissions.application.ports import (
    SubmissionConflictError,
    SubmissionError,
    SubmissionForbiddenError,
    SubmissionNotFoundError,
    SubmissionRepositoryPort,
    SubmissionUnavailableError,
    SubmissionValidationError,
)
from app.modules.submissions.domain.entities import (
    AssignmentDraft,
    AssignmentStatus,
    AssignmentSummary,
    LearnerAttempts,
    ReviewBoard,
    ReviewDecision,
    SubmissionAttempt,
    SubmissionDraft,
    SubmissionStatus,
)

_CONNECTIVITY_ERRORS = (
    psycopg.OperationalError,
    psycopg.errors.ConnectionException,
    psycopg.errors.QueryCanceled,
    psycopg.errors.AdminShutdown,
    OSError,
)


def _message(err: Exception) -> str:
    diag = getattr(err, "diag", None)
    if diag is not None and getattr(diag, "message_primary", None):
        return str(diag.message_primary)
    return str(err).splitlines()[0].strip()


def _translate(err: psycopg.Error) -> SubmissionError:
    msg = _message(err)
    if isinstance(err, psycopg.errors.InsufficientPrivilege):
        return SubmissionForbiddenError()
    if isinstance(err, psycopg.errors.NoDataFound):
        return SubmissionNotFoundError(msg)
    if isinstance(err, psycopg.errors.UniqueViolation) or "conflict" in msg.lower():
        return SubmissionConflictError(msg)
    if isinstance(
        err,
        (
            psycopg.errors.CheckViolation,
            psycopg.errors.RaiseException,
            psycopg.errors.ForeignKeyViolation,
            psycopg.errors.NotNullViolation,
        ),
    ):
        return SubmissionValidationError(msg)
    raise err


@contextmanager
def _database_errors() -> Generator[None]:
    try:
        yield
    except _CONNECTIVITY_ERRORS as err:
        raise SubmissionUnavailableError() from err
    except psycopg.Error as err:
        raise _translate(err) from err


def _uuid(value: Any) -> uuid.UUID:
    return value if isinstance(value, uuid.UUID) else uuid.UUID(str(value))


def _day(value: Any) -> date | None:
    if value is None or isinstance(value, date):
        return value
    return date.fromisoformat(str(value))


def _moment(value: Any) -> datetime | None:
    if value is None or isinstance(value, datetime):
        return value
    return datetime.fromisoformat(str(value))


def map_board(doc: dict[str, Any]) -> ReviewBoard:
    activity = doc["activity"]
    created_at = _moment(doc["created_at"])
    assert created_at is not None
    learners = []
    for learner in doc.get("learners") or []:
        attempts = []
        for a in learner.get("attempts") or []:
            submitted_at = _moment(a["submitted_at"])
            assert submitted_at is not None
            attempts.append(
                SubmissionAttempt(
                    id=_uuid(a["id"]),
                    attempt=int(a["attempt"]),
                    status=SubmissionStatus(a["status"]),
                    evidence_note=a.get("evidence_note"),
                    evidence_url=a.get("evidence_url"),
                    answers=dict(a.get("answers") or {}),
                    submitted_at=submitted_at,
                    feedback=a.get("feedback"),
                    next_step=a.get("next_step"),
                    reviewed_at=_moment(a.get("reviewed_at")),
                    reviewed_by=a.get("reviewed_by"),
                )
            )
        learners.append(
            LearnerAttempts(
                enrolment_id=_uuid(learner["enrolment_id"]),
                learner_name=learner["learner_name"],
                attempts=tuple(attempts),
            )
        )
    return ReviewBoard(
        id=_uuid(doc["id"]),
        class_id=_uuid(doc["class_id"]),
        class_name=doc["class_name"],
        title=doc["title"],
        instructions=doc.get("instructions"),
        due_on=_day(doc.get("due_on")),
        status=AssignmentStatus(doc["status"]),
        created_at=created_at,
        activity_id=_uuid(activity["activity_id"]),
        activity_version_id=_uuid(activity["version_id"]),
        activity_version=int(activity["version"]),
        activity_title=activity["title"],
        category=ActivityCategory(activity["category"]),
        blocks=blocks_from_stored(activity.get("blocks")),
        learners=tuple(learners),
    )


class PostgresSubmissionRepository(SubmissionRepositoryPort):
    def __init__(self, portal_connection_factory: AsyncConnectionFactory) -> None:
        self._connect = portal_connection_factory

    async def _run(
        self, scope: PortalTxScope, sql: str, params: dict[str, Any], *, many: bool = False
    ) -> Any:
        with _database_errors():
            async with (
                self._connect() as conn,
                conn.transaction(),
                conn.cursor(row_factory=dict_row) as cur,
            ):
                await apply_portal_tx_scope(
                    cur,
                    session_token_hash=scope.session_token_hash,
                    account_id=scope.account_id,
                    supabase_user_id=scope.supabase_user_id,
                )
                await cur.execute(sql, params)
                return await cur.fetchall() if many else await cur.fetchone()

    async def create_assignment(self, scope: PortalTxScope, draft: AssignmentDraft) -> uuid.UUID:
        row = await self._run(
            scope,
            "SELECT lms.create_assignment(%(class)s, %(version)s, %(title)s, %(instructions)s, "
            "%(due)s) AS id",
            {
                "class": draft.class_id,
                "version": draft.activity_version_id,
                "title": draft.title,
                "instructions": draft.instructions,
                "due": draft.due_on,
            },
        )
        return _uuid(row["id"])

    async def close_assignment(self, scope: PortalTxScope, assignment_id: uuid.UUID) -> None:
        await self._run(scope, "SELECT lms.close_assignment(%(id)s)", {"id": assignment_id})

    async def class_assignments(
        self, scope: PortalTxScope, class_id: uuid.UUID
    ) -> list[AssignmentSummary]:
        rows = await self._run(
            scope, "SELECT * FROM lms.class_assignments(%(id)s)", {"id": class_id}, many=True
        )
        return [
            AssignmentSummary(
                id=r["assignment_id"],
                title=r["title"],
                instructions=r["instructions"],
                due_on=r["due_on"],
                status=AssignmentStatus(r["status"]),
                created_at=r["created_at"],
                activity_id=r["activity_id"],
                activity_version_id=r["activity_version_id"],
                activity_version=r["activity_version"],
                category=ActivityCategory(r["category"]),
                active_learners=r["active_learners"],
                submitted=r["submitted"],
                reviewed=r["reviewed"],
                revision_requested=r["revision_requested"],
            )
            for r in rows
        ]

    async def board(self, scope: PortalTxScope, assignment_id: uuid.UUID) -> ReviewBoard:
        row = await self._run(
            scope, "SELECT lms.assignment_review_board(%(id)s) AS doc", {"id": assignment_id}
        )
        if row is None or row["doc"] is None:
            raise SubmissionNotFoundError("Assignment not found.")
        return map_board(row["doc"])

    async def record_submission(
        self,
        scope: PortalTxScope,
        assignment_id: uuid.UUID,
        enrolment_id: uuid.UUID,
        draft: SubmissionDraft,
    ) -> uuid.UUID:
        row = await self._run(
            scope,
            "SELECT lms.record_submission(%(assignment)s, %(enrolment)s, %(note)s, %(url)s, "
            "%(answers)s) AS id",
            {
                "assignment": assignment_id,
                "enrolment": enrolment_id,
                "note": draft.evidence_note,
                "url": draft.evidence_url,
                "answers": Jsonb(draft.answers),
            },
        )
        return _uuid(row["id"])

    async def review_submission(
        self, scope: PortalTxScope, submission_id: uuid.UUID, decision: ReviewDecision
    ) -> uuid.UUID:
        row = await self._run(
            scope,
            "SELECT lms.review_submission(%(id)s, %(decision)s::lms.submission_status, "
            "%(feedback)s, %(next_step)s) AS assignment_id",
            {
                "id": submission_id,
                "decision": decision.decision.value,
                "feedback": decision.feedback,
                "next_step": decision.next_step,
            },
        )
        return _uuid(row["assignment_id"])
