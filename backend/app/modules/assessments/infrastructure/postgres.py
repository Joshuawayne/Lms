"""PostgreSQL adapter for observations and the teacher growth view, running as ``lms_portal``.

Writes and reads call the SECURITY DEFINER functions from 20261218000001_learner_observations.sql,
which allow only an administrator or the class's lead teacher and return names, never contacts.
"""

from __future__ import annotations

import uuid
from collections.abc import Generator
from contextlib import contextmanager
from dataclasses import replace
from datetime import date, datetime
from typing import Any

import psycopg
from psycopg.rows import dict_row
from psycopg.types.json import Jsonb

from app.infrastructure.database.connection import AsyncConnectionFactory
from app.infrastructure.database.portal_scope import apply_portal_tx_scope
from app.modules.assessments.application.ports import (
    ClassGrowthSnapshot,
    ObservationConflictError,
    ObservationError,
    ObservationForbiddenError,
    ObservationNotFoundError,
    ObservationRepositoryPort,
    ObservationUnavailableError,
    ObservationValidationError,
    TeacherNextStep,
)
from app.modules.assessments.domain.framework import ObservationDomain
from app.modules.assessments.domain.observations import (
    AttendanceMark,
    LearnerGrowth,
    NextStepStatus,
    Observation,
    ObservationDraft,
)
from app.modules.assessments.domain.projects import (
    AssessmentDraft,
    AssessmentSummary,
    CriterionResult,
    ProjectAssessment,
    Rubric,
    RubricCriterion,
    RubricDraft,
    RubricLevel,
)
from app.modules.guidance.domain.rules import (
    LearnerEvidence,
    NextStepSource,
    OpenNextStep,
    RecentMark,
)
from app.modules.people.application.ports import PortalTxScope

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


def _translate(err: psycopg.Error) -> ObservationError:
    msg = _message(err)
    if isinstance(err, psycopg.errors.InsufficientPrivilege):
        return ObservationForbiddenError()
    if isinstance(err, psycopg.errors.NoDataFound):
        return ObservationNotFoundError(msg)
    if isinstance(err, psycopg.errors.UniqueViolation) or "conflict" in msg.lower():
        return ObservationConflictError(msg)
    if isinstance(
        err,
        (
            psycopg.errors.CheckViolation,
            psycopg.errors.RaiseException,
            psycopg.errors.ForeignKeyViolation,
            psycopg.errors.NotNullViolation,
            psycopg.errors.InvalidTextRepresentation,
        ),
    ):
        return ObservationValidationError(msg)
    raise err


@contextmanager
def _database_errors() -> Generator[None]:
    try:
        yield
    except _CONNECTIVITY_ERRORS as err:
        raise ObservationUnavailableError() from err
    except psycopg.Error as err:
        raise _translate(err) from err


def _day(value: Any) -> date:
    return value if isinstance(value, date) else date.fromisoformat(str(value))


def _moment(value: Any) -> datetime | None:
    if value is None or isinstance(value, datetime):
        return value
    return datetime.fromisoformat(str(value))


def _uuid(value: Any) -> uuid.UUID:
    return value if isinstance(value, uuid.UUID) else uuid.UUID(str(value))


def _map_observation(item: dict[str, Any]) -> Observation:
    recorded_at = _moment(item["recorded_at"])
    assert recorded_at is not None
    return Observation(
        id=_uuid(item["id"]),
        session_id=_uuid(item["session_id"]) if item.get("session_id") else None,
        observed_on=_day(item["observed_on"]),
        domain=ObservationDomain(item["domain"]),
        focus=item["focus"],
        observation=item["observation"],
        evidence_note=item.get("evidence_note"),
        feedback_given=item.get("feedback_given"),
        next_step=item.get("next_step"),
        next_step_status=(
            NextStepStatus(item["next_step_status"]) if item.get("next_step_status") else None
        ),
        follow_up_note=item.get("follow_up_note"),
        followed_up_at=_moment(item.get("followed_up_at")),
        recorded_at=recorded_at,
        recorded_by=item.get("recorded_by"),
    )


def map_assessment(doc: dict[str, Any]) -> ProjectAssessment:
    """Map the JSON document from ``lms.project_assessment_document``."""
    recorded_at = _moment(doc["recorded_at"])
    assert recorded_at is not None
    rubric = doc["rubric"]
    return ProjectAssessment(
        id=_uuid(doc["id"]),
        enrolment_id=_uuid(doc["enrolment_id"]),
        learner_name=doc["learner_name"],
        class_id=_uuid(doc["class_id"]),
        class_name=doc["class_name"],
        session_id=_uuid(doc["session_id"]) if doc.get("session_id") else None,
        assessed_on=_day(doc["assessed_on"]),
        project_title=doc["project_title"],
        group_project=bool(doc["group_project"]),
        contribution=doc.get("contribution"),
        overall_feedback=doc.get("overall_feedback"),
        evidence_note=doc.get("evidence_note"),
        next_step=doc.get("next_step"),
        next_step_status=(
            NextStepStatus(doc["next_step_status"]) if doc.get("next_step_status") else None
        ),
        follow_up_note=doc.get("follow_up_note"),
        followed_up_at=_moment(doc.get("followed_up_at")),
        recorded_at=recorded_at,
        recorded_by=doc.get("recorded_by"),
        rubric_id=_uuid(rubric["id"]),
        rubric_family_id=_uuid(rubric["family_id"]),
        rubric_version=int(rubric["version"]),
        rubric_title=rubric["title"],
        criteria=tuple(
            CriterionResult(
                criterion_id=_uuid(c["criterion_id"]),
                position=int(c["position"]),
                label=c["label"],
                look_for=c["look_for"],
                level=RubricLevel(c["level"]) if c.get("level") else None,
                comment=c.get("comment"),
            )
            for c in doc.get("criteria") or []
        ),
    )


def map_learner_growth(
    doc: dict[str, Any], assessments: list[dict[str, Any]] | None = None
) -> LearnerGrowth:
    """Map the JSON document from ``lms.teacher_learner_growth`` (plus its assessments)."""
    return LearnerGrowth(
        enrolment_id=_uuid(doc["enrolment_id"]),
        enrolment_status=doc["enrolment_status"],
        enrolled_on=_day(doc["enrolled_on"]),
        learner_name=doc["learner_name"],
        class_id=_uuid(doc["class_id"]),
        class_name=doc["class_name"],
        program_title=doc["program_title"],
        attendance=tuple(
            AttendanceMark(
                session_id=_uuid(a["session_id"]),
                on=_day(a["on"]),
                topic=a.get("topic"),
                status=a.get("status"),
                note=a.get("note"),
            )
            for a in doc.get("attendance") or []
        ),
        observations=tuple(_map_observation(o) for o in doc.get("observations") or []),
        assessments=tuple(map_assessment(a) for a in assessments or []),
    )


def _map_evidence(row: dict[str, Any]) -> LearnerEvidence:
    return LearnerEvidence(
        enrolment_id=row["enrolment_id"],
        learner_name=row["learner_name"],
        held_sessions=row["held_sessions"],
        present=row["present"],
        late=row["late"],
        absent=row["absent"],
        excused=row["excused"],
        recent=tuple(
            RecentMark(on=_day(m["on"]), status=m.get("status")) for m in row["recent"] or []
        ),
        observations_total=row["observations_total"],
        last_observed_on=row["last_observed_on"],
        attended_since_last_observation=row["attended_since_last_observation"],
        observed_focuses=frozenset(row["observed_focuses"] or ()),
        open_next_steps=tuple(
            OpenNextStep(
                item_id=_uuid(s["id"]),
                next_step=s["next_step"],
                agreed_on=_day(s["agreed_on"]),
            )
            for s in row["open_next_steps"] or []
        ),
    )


def _map_rubric(row: dict[str, Any], criteria: list[dict[str, Any]]) -> Rubric:
    return Rubric(
        id=row["id"],
        family_id=row["family_id"],
        version=row["version"],
        title=row["title"],
        description=row["description"],
        created_at=row["created_at"],
        created_by=None,
        is_latest=bool(row["is_latest"]),
        criteria=tuple(
            RubricCriterion(
                id=c["id"], position=c["position"], label=c["label"], look_for=c["look_for"]
            )
            for c in criteria
            if c["rubric_id"] == row["id"]
        ),
    )


_RUBRIC_SELECT = (
    "SELECT r.id, r.family_id, r.version, r.title, r.description, r.created_at, "
    "r.version = max(r.version) OVER (PARTITION BY r.family_id) AS is_latest "
    "FROM lms.rubrics r"
)


class PostgresObservationRepository(ObservationRepositoryPort):
    def __init__(self, portal_connection_factory: AsyncConnectionFactory) -> None:
        self._connect = portal_connection_factory

    async def _scope(self, cur: psycopg.AsyncCursor[dict[str, Any]], scope: PortalTxScope) -> None:
        await apply_portal_tx_scope(
            cur,
            session_token_hash=scope.session_token_hash,
            account_id=scope.account_id,
            supabase_user_id=scope.supabase_user_id,
        )

    async def record_observation(self, scope: PortalTxScope, draft: ObservationDraft) -> uuid.UUID:
        with _database_errors():
            async with (
                self._connect() as conn,
                conn.transaction(),
                conn.cursor(row_factory=dict_row) as cur,
            ):
                await self._scope(cur, scope)
                await cur.execute(
                    "SELECT lms.record_learner_observation("
                    "%(enrolment)s, %(session)s, %(domain)s::lms.observation_domain, %(focus)s, "
                    "%(observation)s, %(evidence)s, %(feedback)s, %(next_step)s) AS id",
                    {
                        "enrolment": draft.enrolment_id,
                        "session": draft.session_id,
                        "domain": draft.domain.value,
                        "focus": draft.focus,
                        "observation": draft.observation,
                        "evidence": draft.evidence_note,
                        "feedback": draft.feedback_given,
                        "next_step": draft.next_step,
                    },
                )
                row = await cur.fetchone()
                assert row is not None
                return _uuid(row["id"])

    async def close_next_step(
        self,
        scope: PortalTxScope,
        observation_id: uuid.UUID,
        status: NextStepStatus,
        note: str | None,
    ) -> uuid.UUID:
        with _database_errors():
            async with (
                self._connect() as conn,
                conn.transaction(),
                conn.cursor(row_factory=dict_row) as cur,
            ):
                await self._scope(cur, scope)
                await cur.execute(
                    "SELECT lms.close_observation_next_step("
                    "%(id)s, %(status)s::lms.next_step_status, %(note)s) AS enrolment_id",
                    {"id": observation_id, "status": status.value, "note": note},
                )
                row = await cur.fetchone()
                assert row is not None
                return _uuid(row["enrolment_id"])

    async def class_growth(self, scope: PortalTxScope, class_id: uuid.UUID) -> ClassGrowthSnapshot:
        with _database_errors():
            async with (
                self._connect() as conn,
                conn.transaction(),
                conn.cursor(row_factory=dict_row) as cur,
            ):
                await self._scope(cur, scope)
                # Raises 42501 unless the caller may teach this class.
                await cur.execute(
                    "SELECT * FROM lms.teacher_class_growth(%(id)s)", {"id": class_id}
                )
                rows = await cur.fetchall()
                await cur.execute(
                    "SELECT class_name, program_title FROM lms.teacher_classes() "
                    "WHERE class_id = %(id)s",
                    {"id": class_id},
                )
                led = await cur.fetchone()
                if led is None:
                    raise ObservationNotFoundError(f"Class '{class_id}' was not found.")
                await cur.execute(
                    "SELECT * FROM lms.teacher_open_assessment_next_steps(%(id)s)", {"id": class_id}
                )
                extra: dict[uuid.UUID, list[OpenNextStep]] = {}
                for s in await cur.fetchall():
                    extra.setdefault(s["enrolment_id"], []).append(
                        OpenNextStep(
                            item_id=s["assessment_id"],
                            next_step=s["next_step"],
                            agreed_on=s["agreed_on"],
                            source=NextStepSource.ASSESSMENT,
                        )
                    )
                learners = []
                for r in rows:
                    evidence = _map_evidence(r)
                    if evidence.enrolment_id in extra:
                        steps = sorted(
                            [*evidence.open_next_steps, *extra[evidence.enrolment_id]],
                            key=lambda step: step.agreed_on,
                        )
                        evidence = replace(evidence, open_next_steps=tuple(steps))
                    learners.append(evidence)
                return ClassGrowthSnapshot(
                    class_id=class_id,
                    class_name=led["class_name"],
                    program_title=led["program_title"],
                    learners=tuple(learners),
                )

    async def learner_growth(self, scope: PortalTxScope, enrolment_id: uuid.UUID) -> LearnerGrowth:
        with _database_errors():
            async with (
                self._connect() as conn,
                conn.transaction(),
                conn.cursor(row_factory=dict_row) as cur,
            ):
                await self._scope(cur, scope)
                await cur.execute(
                    "SELECT lms.teacher_learner_growth(%(id)s) AS doc", {"id": enrolment_id}
                )
                row = await cur.fetchone()
                if row is None or row["doc"] is None:
                    raise ObservationNotFoundError(f"Enrolment '{enrolment_id}' was not found.")
                await cur.execute(
                    "SELECT lms.teacher_learner_assessments(%(id)s) AS docs", {"id": enrolment_id}
                )
                assessed = await cur.fetchone()
                return map_learner_growth(row["doc"], assessed["docs"] if assessed else [])

    async def open_next_steps(self, scope: PortalTxScope) -> list[TeacherNextStep]:
        with _database_errors():
            async with (
                self._connect() as conn,
                conn.transaction(),
                conn.cursor(row_factory=dict_row) as cur,
            ):
                await self._scope(cur, scope)
                await cur.execute("SELECT * FROM lms.teacher_open_next_steps()")
                steps = [
                    TeacherNextStep(
                        item_id=r["observation_id"],
                        source=NextStepSource.OBSERVATION,
                        enrolment_id=r["enrolment_id"],
                        learner_name=r["learner_name"],
                        class_id=r["class_id"],
                        class_name=r["class_name"],
                        next_step=r["next_step"],
                        agreed_on=r["agreed_on"],
                    )
                    for r in await cur.fetchall()
                ]
                # Assessment next steps, limited to classes the caller leads (a teacher's list).
                await cur.execute(
                    "SELECT s.* FROM lms.teacher_open_assessment_next_steps(NULL) s "
                    "WHERE lms.is_class_lead_teacher(s.class_id)"
                )
                steps.extend(
                    TeacherNextStep(
                        item_id=r["assessment_id"],
                        source=NextStepSource.ASSESSMENT,
                        enrolment_id=r["enrolment_id"],
                        learner_name=r["learner_name"],
                        class_id=r["class_id"],
                        class_name=r["class_name"],
                        next_step=r["next_step"],
                        agreed_on=r["agreed_on"],
                    )
                    for r in await cur.fetchall()
                )
                return sorted(steps, key=lambda s: (s.agreed_on, s.class_name, s.learner_name))

    # ─── rubrics and project assessment ─────────────────────────────────────

    async def _rubrics(
        self, cur: psycopg.AsyncCursor[dict[str, Any]], where: str, params: dict[str, Any]
    ) -> list[Rubric]:
        await cur.execute(
            f"SELECT * FROM ({_RUBRIC_SELECT}) x WHERE {where} ORDER BY x.title, x.version DESC",
            params,
        )
        rows = await cur.fetchall()
        if not rows:
            return []
        await cur.execute(
            "SELECT id, rubric_id, position, label, look_for FROM lms.rubric_criteria "
            "WHERE rubric_id = ANY(%(ids)s) ORDER BY position",
            {"ids": [r["id"] for r in rows]},
        )
        criteria = await cur.fetchall()
        return [_map_rubric(r, criteria) for r in rows]

    async def list_rubrics(self, scope: PortalTxScope, include_history: bool) -> list[Rubric]:
        with _database_errors():
            async with (
                self._connect() as conn,
                conn.transaction(),
                conn.cursor(row_factory=dict_row) as cur,
            ):
                await self._scope(cur, scope)
                where = "true" if include_history else "x.is_latest"
                return await self._rubrics(cur, where, {})

    async def get_rubric(self, scope: PortalTxScope, rubric_id: uuid.UUID) -> Rubric:
        with _database_errors():
            async with (
                self._connect() as conn,
                conn.transaction(),
                conn.cursor(row_factory=dict_row) as cur,
            ):
                await self._scope(cur, scope)
                found = await self._rubrics(cur, "x.id = %(id)s", {"id": rubric_id})
                if not found:
                    raise ObservationNotFoundError(f"Rubric '{rubric_id}' was not found.")
                return found[0]

    async def publish_rubric(self, scope: PortalTxScope, draft: RubricDraft) -> uuid.UUID:
        with _database_errors():
            async with (
                self._connect() as conn,
                conn.transaction(),
                conn.cursor(row_factory=dict_row) as cur,
            ):
                await self._scope(cur, scope)
                await cur.execute(
                    "SELECT lms.publish_rubric(%(title)s, %(description)s, %(criteria)s, "
                    "%(based_on)s) AS id",
                    {
                        "title": draft.title,
                        "description": draft.description,
                        "criteria": Jsonb(
                            [{"label": c.label, "look_for": c.look_for} for c in draft.criteria]
                        ),
                        "based_on": draft.based_on,
                    },
                )
                row = await cur.fetchone()
                assert row is not None
                return _uuid(row["id"])

    async def record_assessment(self, scope: PortalTxScope, draft: AssessmentDraft) -> uuid.UUID:
        with _database_errors():
            async with (
                self._connect() as conn,
                conn.transaction(),
                conn.cursor(row_factory=dict_row) as cur,
            ):
                await self._scope(cur, scope)
                await cur.execute(
                    "SELECT lms.record_project_assessment(%(enrolment)s, %(rubric)s, %(session)s, "
                    "%(title)s, %(group)s, %(contribution)s, %(ratings)s, %(feedback)s, "
                    "%(evidence)s, %(next_step)s) AS id",
                    {
                        "enrolment": draft.enrolment_id,
                        "rubric": draft.rubric_id,
                        "session": draft.session_id,
                        "title": draft.project_title,
                        "group": draft.group_project,
                        "contribution": draft.contribution,
                        "ratings": Jsonb(
                            [
                                {
                                    "criterion_id": str(r.criterion_id),
                                    "level": r.level.value,
                                    "comment": r.comment,
                                }
                                for r in draft.ratings
                            ]
                        ),
                        "feedback": draft.overall_feedback,
                        "evidence": draft.evidence_note,
                        "next_step": draft.next_step,
                    },
                )
                row = await cur.fetchone()
                assert row is not None
                return _uuid(row["id"])

    async def get_assessment(
        self, scope: PortalTxScope, assessment_id: uuid.UUID
    ) -> ProjectAssessment:
        with _database_errors():
            async with (
                self._connect() as conn,
                conn.transaction(),
                conn.cursor(row_factory=dict_row) as cur,
            ):
                await self._scope(cur, scope)
                await cur.execute(
                    "SELECT lms.teacher_project_assessment(%(id)s) AS doc", {"id": assessment_id}
                )
                row = await cur.fetchone()
                if row is None or row["doc"] is None:
                    raise ObservationNotFoundError(f"Assessment '{assessment_id}' was not found.")
                return map_assessment(row["doc"])

    async def close_assessment_next_step(
        self,
        scope: PortalTxScope,
        assessment_id: uuid.UUID,
        status: NextStepStatus,
        note: str | None,
    ) -> uuid.UUID:
        with _database_errors():
            async with (
                self._connect() as conn,
                conn.transaction(),
                conn.cursor(row_factory=dict_row) as cur,
            ):
                await self._scope(cur, scope)
                await cur.execute(
                    "SELECT lms.close_assessment_next_step("
                    "%(id)s, %(status)s::lms.next_step_status, %(note)s) AS enrolment_id",
                    {"id": assessment_id, "status": status.value, "note": note},
                )
                row = await cur.fetchone()
                assert row is not None
                return _uuid(row["enrolment_id"])

    async def recent_assessments(self, scope: PortalTxScope) -> list[AssessmentSummary]:
        with _database_errors():
            async with (
                self._connect() as conn,
                conn.transaction(),
                conn.cursor(row_factory=dict_row) as cur,
            ):
                await self._scope(cur, scope)
                await cur.execute("SELECT * FROM lms.teacher_recent_assessments()")
                return [
                    AssessmentSummary(
                        id=r["assessment_id"],
                        enrolment_id=r["enrolment_id"],
                        learner_name=r["learner_name"],
                        class_id=r["class_id"],
                        class_name=r["class_name"],
                        project_title=r["project_title"],
                        assessed_on=r["assessed_on"],
                        rubric_title=r["rubric_title"],
                        rubric_version=r["rubric_version"],
                        rated=r["rated"],
                        criteria=r["criteria"],
                        next_step_status=(
                            NextStepStatus(r["next_step_status"]) if r["next_step_status"] else None
                        ),
                    )
                    for r in await cur.fetchall()
                ]
