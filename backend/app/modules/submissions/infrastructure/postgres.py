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
from app.modules.submissions.domain.learner_work import LearnerAssignmentSummary, LearningEvent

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

    # ── the learner's own work ──
    async def _learner(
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

    async def learner_assignments(self, scope: PortalTxScope) -> list[LearnerAssignmentSummary]:
        row = await self._learner(scope, "SELECT lms.learner_assignments() AS doc", {})
        return [
            LearnerAssignmentSummary(
                assignment_id=str(a["assignment_id"]),
                title=a["title"],
                class_name=a["class_name"],
                category=str(a["category"]),
                due_on=_day(a.get("due_on")),
                status=str(a["status"]),
                created_at=_moment(a.get("created_at")),
                latest_attempt=a.get("latest_attempt"),
                latest_status=a.get("latest_status"),
                has_draft=bool(a.get("has_draft")),
            )
            for a in row["doc"] or []
        ]

    async def learner_assignment(
        self, scope: PortalTxScope, assignment_id: uuid.UUID
    ) -> dict[str, Any]:
        row = await self._learner(
            scope, "SELECT lms.learner_assignment(%(a)s) AS doc", {"a": assignment_id}
        )
        return dict(row["doc"] or {})

    async def save_learner_draft(
        self,
        scope: PortalTxScope,
        assignment_id: uuid.UUID,
        answers: dict[str, Any],
        note: str | None,
        url: str | None,
    ) -> datetime:
        row = await self._learner(
            scope,
            "SELECT lms.save_learner_draft(%(a)s, %(ans)s, %(n)s, %(u)s) AS at",
            {"a": assignment_id, "ans": Jsonb(answers), "n": note, "u": url},
        )
        at: datetime = row["at"]
        return at

    async def learner_submit(
        self,
        scope: PortalTxScope,
        assignment_id: uuid.UUID,
        answers: dict[str, Any],
        note: str | None,
        url: str | None,
        shared_device: bool,
    ) -> uuid.UUID:
        row = await self._learner(
            scope,
            "SELECT lms.learner_submit(%(a)s, %(ans)s, %(n)s, %(u)s, %(s)s) AS id",
            {"a": assignment_id, "ans": Jsonb(answers), "n": note, "u": url, "s": shared_device},
        )
        return _uuid(row["id"])

    async def log_learning_events(
        self, scope: PortalTxScope, events: list[LearningEvent], shared_device: bool
    ) -> int:
        row = await self._learner(
            scope,
            "SELECT lms.log_learning_events(%(e)s, %(s)s) AS n",
            {"e": Jsonb([e.as_json() for e in events]), "s": shared_device},
        )
        return int(row["n"])

    async def learner_feedback(self, scope: PortalTxScope) -> list[dict[str, Any]]:
        row = await self._learner(scope, "SELECT lms.learner_feedback() AS doc", {})
        return list(row["doc"] or [])

    async def learner_goals(self, scope: PortalTxScope) -> dict[str, Any]:
        row = await self._learner(scope, "SELECT lms.learner_goals_view() AS doc", {})
        return dict(row["doc"] or {})

    async def add_learner_goal(self, scope: PortalTxScope, text: str) -> uuid.UUID:
        row = await self._learner(scope, "SELECT lms.add_learner_goal(%(t)s) AS id", {"t": text})
        return _uuid(row["id"])

    async def set_learner_goal_status(
        self, scope: PortalTxScope, goal_id: uuid.UUID, status: str
    ) -> None:
        await self._learner(
            scope,
            "SELECT lms.set_learner_goal_status(%(g)s, %(s)s)",
            {"g": goal_id, "s": status},
        )

    async def learner_portfolio(self, scope: PortalTxScope) -> list[dict[str, Any]]:
        row = await self._learner(scope, "SELECT lms.learner_portfolio() AS doc", {})
        return list(row["doc"] or [])

    async def save_portfolio_story(
        self, scope: PortalTxScope, submission_id: uuid.UUID, story: dict[str, Any]
    ) -> None:
        await self._learner(
            scope,
            "SELECT lms.save_portfolio_story(%(s)s, %(p)s, %(w)s, %(b)s, %(c)s, %(f)s)",
            {
                "s": submission_id,
                "p": story.get("problem"),
                "w": story.get("for_whom"),
                "b": story.get("what_i_built"),
                "c": story.get("what_i_changed"),
                "f": story.get("featured", True),
            },
        )
