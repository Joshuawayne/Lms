"""PostgreSQL adapter for the parent portal.

Invitation preview and acceptance run as ``lms_api`` (no session exists yet); everything else runs
as ``lms_portal`` inside the caller's RLS scope.
"""

from __future__ import annotations

import uuid
from collections.abc import Generator
from contextlib import contextmanager
from datetime import date, datetime, time
from typing import Any

import psycopg
from psycopg.rows import dict_row

from app.infrastructure.database.connection import AsyncConnectionFactory
from app.infrastructure.database.portal_scope import apply_portal_tx_scope
from app.modules.people.application.parent_portal import (
    ParentPortalConflictError,
    ParentPortalError,
    ParentPortalForbiddenError,
    ParentPortalNotFoundError,
    ParentPortalRepositoryPort,
    ParentPortalUnavailableError,
    ParentPortalValidationError,
)
from app.modules.people.application.ports import PortalTxScope
from app.modules.people.domain.family_view import (
    ApplicationStage,
    ChildEnrolment,
    ChildRecords,
    ChildSummary,
    FamilyApplication,
    HeldSession,
    ReleasedReport,
    ReportSectionView,
    ReviewedWork,
    UpcomingSession,
)
from app.modules.people.domain.invitations import (
    InvitationPreview,
    InvitationState,
    InvitationStatus,
)
from app.modules.people.domain.learner_home import (
    LearnerClass,
    LearnerFeedback,
    LearnerHome,
    LearnerSession,
)
from app.modules.people.domain.learner_logins import ChildLogin, CredentialKind, LoginStatus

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


def _translate(err: psycopg.Error) -> ParentPortalError:
    msg = _message(err)
    if isinstance(err, psycopg.errors.InsufficientPrivilege):
        return ParentPortalForbiddenError()
    if isinstance(err, psycopg.errors.NoDataFound):
        return ParentPortalNotFoundError(msg)
    if "conflict" in msg.lower():
        return ParentPortalConflictError(msg.replace("Invitation conflict: ", ""))
    if isinstance(
        err,
        (
            psycopg.errors.CheckViolation,
            psycopg.errors.RaiseException,
            psycopg.errors.NotNullViolation,
        ),
    ):
        return ParentPortalValidationError(msg)
    raise err


@contextmanager
def _database_errors() -> Generator[None]:
    try:
        yield
    except _CONNECTIVITY_ERRORS as err:
        raise ParentPortalUnavailableError() from err
    except psycopg.Error as err:
        raise _translate(err) from err


def _d(value: Any) -> date | None:
    return date.fromisoformat(value) if isinstance(value, str) and value else None


def _dt(value: Any) -> datetime | None:
    return datetime.fromisoformat(value) if isinstance(value, str) and value else None


def _t(value: Any) -> time | None:
    return time.fromisoformat(value) if isinstance(value, str) and value else None


def _req_date(value: Any) -> date:
    parsed = _d(value)
    if parsed is None:
        raise ValueError("expected a date")
    return parsed


def _child(r: dict[str, Any]) -> ChildSummary:
    return ChildSummary(
        learner_id=str(r["learner_id"]),
        first_name=r["first_name"],
        display_name=r["display_name"],
        relationship=str(r["relationship"]),
        enrolments=tuple(
            ChildEnrolment(
                enrolment_id=str(e["enrolment_id"]),
                class_id=str(e["class_id"]),
                class_name=e["class_name"],
                program_title=e["program_title"],
                enrolled_on=_d(e.get("enrolled_on")),
                teacher_name=e.get("teacher_name"),
            )
            for e in r.get("enrolments") or []
        ),
    )


def _records(r: dict[str, Any]) -> ChildRecords:
    return ChildRecords(
        learner_id=str(r["learner_id"]),
        first_name=r["first_name"],
        display_name=r["display_name"],
        held_sessions=tuple(
            HeldSession(
                session_id=str(s["session_id"]),
                class_name=s["class_name"],
                on=_req_date(s["on"]),
                topic=s.get("topic"),
                status=s.get("status"),
            )
            for s in r.get("held_sessions") or []
        ),
        upcoming_sessions=tuple(
            UpcomingSession(
                session_id=str(s["session_id"]),
                class_name=s["class_name"],
                program_title=s["program_title"],
                on=_req_date(s["on"]),
                starts_at=_t(s.get("starts_at")),
                ends_at=_t(s.get("ends_at")),
                topic=s.get("topic"),
                live_url=s.get("live_url"),
                live_status=s.get("live_status"),
                recording_url=s.get("recording_url"),
            )
            for s in r.get("upcoming_sessions") or []
        ),
        work=tuple(
            ReviewedWork(
                submission_id=str(w["submission_id"]),
                assignment_title=w["assignment_title"],
                class_name=w["class_name"],
                category=w.get("category"),
                attempt=int(w["attempt"]),
                status=str(w["status"]),
                evidence_note=w.get("evidence_note"),
                evidence_url=w.get("evidence_url"),
                feedback=w.get("feedback"),
                next_step=w.get("next_step"),
                submitted_at=_dt(w.get("submitted_at")),
                reviewed_at=_dt(w.get("reviewed_at")),
            )
            for w in r.get("work") or []
        ),
        reports=tuple(
            ReleasedReport(
                report_id=str(rep["report_id"]),
                version=int(rep["version"]),
                class_name=rep["class_name"],
                program_title=rep["program_title"],
                period_start=_req_date(rep["period_start"]),
                period_end=_req_date(rep["period_end"]),
                released_at=_dt(rep.get("released_at")),
                sections=tuple(
                    ReportSectionView(
                        key=str(sec.get("key", "")),
                        title=str(sec.get("title", "")),
                        body=str(sec.get("body", "")),
                    )
                    for sec in rep.get("sections") or []
                ),
            )
            for rep in r.get("reports") or []
        ),
    )


def _application(r: dict[str, Any]) -> FamilyApplication:
    return FamilyApplication(
        application_id=str(r["application_id"]),
        reference=r.get("reference"),
        program_title=r["program_title"],
        program_slug=r["program_slug"],
        learner_name=r["learner_name"],
        status=str(r["status"]),
        stage=ApplicationStage(r["stage"]),
        submitted_at=_dt(r.get("submitted_at")),
        learner_id=str(r["learner_id"]) if r.get("learner_id") else None,
    )


class PostgresParentPortalRepository(ParentPortalRepositoryPort):
    def __init__(
        self,
        portal_connection_factory: AsyncConnectionFactory,
        api_connection_factory: AsyncConnectionFactory | None,
    ) -> None:
        self._portal = portal_connection_factory
        self._api = api_connection_factory

    async def _portal_run(
        self, scope: PortalTxScope, sql: str, params: dict[str, Any], *, many: bool = False
    ) -> Any:
        with _database_errors():
            async with (
                self._portal() as conn,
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

    async def _api_run(self, sql: str, params: dict[str, Any]) -> Any:
        if self._api is None:
            raise ParentPortalUnavailableError("Invitations are not configured.")
        with _database_errors():
            async with (
                self._api() as conn,
                conn.transaction(),
                conn.cursor(row_factory=dict_row) as cur,
            ):
                await cur.execute(sql, params)
                return await cur.fetchone()

    async def create_invitation(
        self,
        scope: PortalTxScope,
        guardian_id: uuid.UUID,
        token_hash: bytes,
        valid_days: int,
        identity_note: str | None,
        encrypted_link: bytes | None = None,
    ) -> tuple[str, str, datetime]:
        with _database_errors():
            async with (
                self._portal() as conn,
                conn.transaction(),
                conn.cursor(row_factory=dict_row) as cur,
            ):
                await apply_portal_tx_scope(
                    cur,
                    session_token_hash=scope.session_token_hash,
                    account_id=scope.account_id,
                    supabase_user_id=scope.supabase_user_id,
                )
                await cur.execute(
                    "SELECT * FROM lms.create_guardian_invitation(%(g)s, %(h)s, %(d)s, %(n)s)",
                    {"g": guardian_id, "h": token_hash, "d": valid_days, "n": identity_note},
                )
                row = await cur.fetchone()
                assert row is not None
                if encrypted_link is not None:
                    # Same transaction: the email exists only if the invitation does.
                    await cur.execute(
                        "SELECT lms.queue_guardian_invitation_email(%(i)s, %(l)s)",
                        {"i": row["invitation_id"], "l": encrypted_link},
                    )
        return str(row["invitation_id"]), row["email"], row["expires_at"]

    async def invitation_status(
        self, scope: PortalTxScope, guardian_id: uuid.UUID
    ) -> InvitationStatus:
        row = await self._portal_run(
            scope, "SELECT * FROM lms.guardian_invitation_status(%(g)s)", {"g": guardian_id}
        )
        if row is None:
            raise ParentPortalNotFoundError("Guardian profile not found.")
        return InvitationStatus(
            invitation_id=str(row["invitation_id"]) if row["invitation_id"] else None,
            email=row["email"],
            created_at=row["created_at"],
            expires_at=row["expires_at"],
            accepted_at=row["accepted_at"],
            revoked_at=row["revoked_at"],
            has_account=bool(row["has_account"]),
            can_invite=bool(row["can_invite"]),
            identity_verified=bool(row["identity_verified"]),
        )

    async def preview_invitation(self, token_hash: bytes) -> InvitationPreview:
        row = await self._api_run(
            "SELECT * FROM lms.preview_guardian_invitation(%(h)s)", {"h": token_hash}
        )
        return InvitationPreview(
            state=InvitationState(row["state"]),
            guardian_first_name=row["guardian_first_name"],
            masked_email=row["masked_email"],
            children_first_names=tuple(row["children_first_names"] or ()),
            expires_at=row["expires_at"],
        )

    async def accept_invitation(
        self, token_hash: bytes, supabase_user_id: uuid.UUID, email: str, display_name: str
    ) -> uuid.UUID:
        row = await self._api_run(
            "SELECT lms.accept_guardian_invitation(%(h)s, %(u)s, %(e)s, %(n)s) AS id",
            {"h": token_hash, "u": supabase_user_id, "e": email, "n": display_name},
        )
        return uuid.UUID(str(row["id"]))

    async def children(self, scope: PortalTxScope) -> list[ChildSummary]:
        row = await self._portal_run(scope, "SELECT lms.parent_children() AS doc", {})
        return [_child(r) for r in row["doc"] or []]

    async def child_records(self, scope: PortalTxScope, learner_id: uuid.UUID) -> ChildRecords:
        row = await self._portal_run(
            scope, "SELECT lms.parent_child_view(%(id)s) AS doc", {"id": learner_id}
        )
        if row is None or row["doc"] is None:
            raise ParentPortalNotFoundError("Child not found.")
        return _records(row["doc"])

    async def applications(self, scope: PortalTxScope) -> list[FamilyApplication]:
        row = await self._portal_run(scope, "SELECT lms.parent_applications() AS doc", {})
        return [_application(r) for r in row["doc"] or []]

    # ── child sign-in ──
    async def learner_logins(self, scope: PortalTxScope) -> list[ChildLogin]:
        rows = await self._portal_run(
            scope, "SELECT * FROM lms.parent_learner_logins()", {}, many=True
        )
        return [
            ChildLogin(
                learner_id=str(r["learner_id"]),
                first_name=r["first_name"],
                age_years=r["age_years"],
                eligible=bool(r["eligible"]),
                reason=r["reason"],
                username=r["username"],
                credential_kind=CredentialKind(r["credential_kind"])
                if r["credential_kind"]
                else None,
                status=LoginStatus(r["status"]) if r["status"] else None,
                created_at=r["created_at"],
                secret_changed_at=r["secret_changed_at"],
            )
            for r in rows
        ]

    async def username_available(self, scope: PortalTxScope, username: str) -> bool:
        row = await self._portal_run(
            scope, "SELECT lms.username_available(%(u)s) AS ok", {"u": username}
        )
        return bool(row["ok"])

    async def create_learner_login(
        self,
        scope: PortalTxScope,
        learner_id: uuid.UUID,
        username: str,
        kind: CredentialKind,
        supabase_user_id: uuid.UUID,
        login_email: str,
    ) -> uuid.UUID:
        row = await self._portal_run(
            scope,
            "SELECT lms.create_learner_login(%(l)s, %(u)s, %(k)s, %(s)s, %(e)s) AS id",
            {
                "l": learner_id,
                "u": username,
                "k": kind.value,
                "s": supabase_user_id,
                "e": login_email,
            },
        )
        return uuid.UUID(str(row["id"]))

    async def set_learner_login_status(
        self, scope: PortalTxScope, learner_id: uuid.UUID, status: LoginStatus
    ) -> None:
        await self._portal_run(
            scope,
            "SELECT lms.set_learner_login_status(%(l)s, %(s)s)",
            {"l": learner_id, "s": status.value},
        )

    async def begin_secret_reset(
        self, scope: PortalTxScope, learner_id: uuid.UUID, kind: CredentialKind
    ) -> uuid.UUID:
        row = await self._portal_run(
            scope,
            "SELECT lms.begin_learner_secret_reset(%(l)s, %(k)s) AS id",
            {"l": learner_id, "k": kind.value},
        )
        return uuid.UUID(str(row["id"]))

    async def learner_home(self, scope: PortalTxScope) -> LearnerHome:
        row = await self._portal_run(scope, "SELECT lms.learner_home() AS doc", {})
        d = row["doc"]
        return LearnerHome(
            learner_id=str(d["learner_id"]),
            first_name=d["first_name"],
            age_years=d.get("age_years"),
            classes=tuple(
                LearnerClass(
                    class_id=str(c["class_id"]),
                    class_name=c["class_name"],
                    program_title=c["program_title"],
                    teacher_name=c.get("teacher_name"),
                )
                for c in d.get("classes") or []
            ),
            upcoming_sessions=tuple(
                LearnerSession(
                    session_id=str(x["session_id"]),
                    class_name=x["class_name"],
                    on=_req_date(x["on"]),
                    starts_at=_t(x.get("starts_at")),
                    ends_at=_t(x.get("ends_at")),
                    topic=x.get("topic"),
                    live_url=x.get("live_url"),
                    live_status=x.get("live_status"),
                )
                for x in d.get("upcoming_sessions") or []
            ),
            recent_feedback=tuple(
                LearnerFeedback(
                    submission_id=str(f["submission_id"]),
                    assignment_title=f["assignment_title"],
                    status=str(f["status"]),
                    feedback=f.get("feedback"),
                    next_step=f.get("next_step"),
                    reviewed_at=_dt(f.get("reviewed_at")),
                )
                for f in d.get("recent_feedback") or []
            ),
        )
