"""PostgreSQL repository implementations for programs and applications using psycopg.

Implements ProgramRepository and ApplicationRepository targeting the private
'lms' schema with RLS and the 'lms_api' role.

Receipt isolation: every read or write of an application row happens inside a
transaction that first sets the transaction-local ``lms.request_key`` setting.
The database policy only exposes the row whose idempotency key equals it, and
PostgreSQL clears the setting when the transaction ends, so a reused connection
never carries one request's scope into another.
"""

from __future__ import annotations

import uuid
from collections.abc import Callable, Generator
from contextlib import AbstractAsyncContextManager, contextmanager
from datetime import datetime
from typing import Any

import psycopg
from psycopg import sql
from psycopg.rows import dict_row
from psycopg.types.json import Jsonb

from app.modules.programs.application.errors import (
    ApplicationsClosedError,
    IdempotencyConflictError,
    InvalidApplicationConsentError,
    ProgramServiceUnavailableError,
    RequiredDocumentUnavailableError,
)
from app.modules.programs.application.ports import (
    ApplicationReplayRecord,
    ApplicationRepository,
    ApplicationSubmission,
    ProgramRepository,
    SubmissionResult,
)
from app.modules.programs.domain.entities import Program
from app.modules.programs.domain.values import (
    ApplicationStatus,
    Pathway,
    ProgramDelivery,
    ProgramStatus,
)

AsyncConnectionFactory = Callable[[], AbstractAsyncContextManager[psycopg.AsyncConnection[Any]]]

_PROGRAM_COLUMNS = (
    "id, pathway, title, slug, summary, description, delivery, status, "
    "applications_enabled, applications_open_at, applications_close_at, "
    "starts_on, ends_on, max_enrolments, min_age_years, max_age_years, "
    "display_order, created_at, updated_at"
)
_RECEIPT_COLUMNS = (
    "id, idempotency_key, request_fingerprint, program_id, status, submitted_at, reference"
)

# Transaction-local (is_local = true): PostgreSQL discards it at COMMIT/ROLLBACK.
_SCOPE_RECEIPTS_TO_KEY = "SELECT set_config('lms.request_key', %(key)s, true)"


@contextmanager
def _unavailable_as_service_error() -> Generator[None]:
    """Report connectivity failures as retryable service errors, never as 'not found'."""
    try:
        yield
    except (psycopg.OperationalError, OSError) as error:
        raise ProgramServiceUnavailableError() from error


async def _scope_to_request_key(cur: psycopg.AsyncCursor[Any], key: uuid.UUID) -> None:
    """Limit receipt visibility to one idempotency key for the current transaction only."""
    await cur.execute(_SCOPE_RECEIPTS_TO_KEY, {"key": str(key)})


def _row_to_program(row: dict[str, Any]) -> Program:
    return Program(
        id=row["id"],
        pathway=Pathway(row["pathway"]),
        title=row["title"],
        slug=row["slug"],
        summary=row["summary"],
        description=row["description"],
        delivery=ProgramDelivery(row["delivery"]),
        status=ProgramStatus(row["status"]),
        applications_enabled=row["applications_enabled"],
        applications_open_at=row["applications_open_at"],
        applications_close_at=row["applications_close_at"],
        starts_on=row["starts_on"],
        ends_on=row["ends_on"],
        max_enrolments=row["max_enrolments"],
        min_age_years=row["min_age_years"],
        max_age_years=row["max_age_years"],
        display_order=row["display_order"],
        created_at=row["created_at"],
        updated_at=row["updated_at"],
    )


def _row_to_replay_record(row: dict[str, Any]) -> ApplicationReplayRecord:
    return ApplicationReplayRecord(
        id=row["id"],
        idempotency_key=row["idempotency_key"],
        request_fingerprint=row["request_fingerprint"],
        program_id=row["program_id"],
        status=ApplicationStatus(row["status"]),
        submitted_at=row["submitted_at"],
        reference=row["reference"],
    )


class PostgresProgramRepository(ProgramRepository):
    """PostgreSQL implementation of ProgramRepository."""

    def __init__(self, connection_factory: AsyncConnectionFactory) -> None:
        self._connection_factory = connection_factory

    async def list_published(
        self,
        *,
        pathway: Pathway | None = None,
        page: int = 1,
        page_size: int = 12,
    ) -> tuple[list[Program], int]:
        offset = (page - 1) * page_size
        params: dict[str, Any] = {"limit": page_size, "offset": offset}
        if pathway is not None:
            params["pathway"] = pathway.value
            pathway_filter = sql.SQL("AND pathway = %(pathway)s ")
        else:
            pathway_filter = sql.SQL("")

        count_query = sql.SQL(
            "SELECT count(*) AS total FROM lms.programs WHERE status = 'published' {}"
        ).format(pathway_filter)
        # display_order and created_at are not unique; the id tie-breaker keeps pages stable
        # so a program can never repeat on, or vanish between, adjacent pages.
        list_query = sql.SQL(
            f"SELECT {_PROGRAM_COLUMNS} FROM lms.programs "
            "WHERE status = 'published' {}"
            "ORDER BY display_order ASC, created_at ASC, id ASC "
            "LIMIT %(limit)s OFFSET %(offset)s"
        ).format(pathway_filter)
        with _unavailable_as_service_error():
            async with (
                self._connection_factory() as conn,
                conn.cursor(row_factory=dict_row) as cur,
            ):
                await cur.execute(count_query, params)
                count_row = await cur.fetchone()
                total = count_row["total"] if count_row else 0
                await cur.execute(list_query, params)
                rows = await cur.fetchall()
                return [_row_to_program(row) for row in rows], total

    async def get_published_by_id(self, program_id: uuid.UUID) -> Program | None:
        return await self._get_one(sql.SQL("id = %(value)s"), program_id)

    async def get_by_slug(self, slug: str) -> Program | None:
        return await self._get_one(sql.SQL("slug = %(value)s"), slug)

    async def _get_one(self, predicate: sql.SQL, value: object) -> Program | None:
        with _unavailable_as_service_error():
            async with (
                self._connection_factory() as conn,
                conn.cursor(row_factory=dict_row) as cur,
            ):
                query = sql.SQL(
                    f"SELECT {_PROGRAM_COLUMNS} FROM lms.programs "
                    "WHERE {} AND status = 'published'"
                ).format(predicate)
                await cur.execute(query, {"value": value})
                row = await cur.fetchone()
                return _row_to_program(row) if row else None


class PostgresApplicationRepository(ApplicationRepository):
    """PostgreSQL implementation of ApplicationRepository."""

    def __init__(self, connection_factory: AsyncConnectionFactory) -> None:
        self._connection_factory = connection_factory

    async def get_current_time(self) -> datetime:
        with _unavailable_as_service_error():
            async with (
                self._connection_factory() as conn,
                conn.cursor() as cur,
            ):
                await cur.execute("SELECT now()")
                row = await cur.fetchone()
                if row is None or not isinstance(row[0], datetime):
                    msg = "Unable to fetch current timestamp from database"
                    raise RuntimeError(msg)
                return row[0]

    async def find_by_idempotency_key(self, key: uuid.UUID) -> ApplicationReplayRecord | None:
        with _unavailable_as_service_error():
            async with (
                self._connection_factory() as conn,
                conn.transaction(),
                conn.cursor(row_factory=dict_row) as cur,
            ):
                await _scope_to_request_key(cur, key)
                return await self._select_receipt(cur, key)

    async def insert_application(self, submission: ApplicationSubmission) -> SubmissionResult:
        with _unavailable_as_service_error():
            # The transaction block commits (or rolls back) on exit, BEFORE the
            # outcome below is handed to the caller, so a confirmation is never
            # returned for rows that were not durably committed.
            async with (
                self._connection_factory() as conn,
                conn.transaction(),
                conn.cursor(row_factory=dict_row) as cur,
            ):
                outcome = await self._insert_in_transaction(cur, submission)
        return outcome

    async def _insert_in_transaction(
        self, cur: psycopg.AsyncCursor[dict[str, Any]], submission: ApplicationSubmission
    ) -> SubmissionResult:
        await _scope_to_request_key(cur, submission.idempotency_key)

        # Availability is enforced atomically in the conditional INSERT ... SELECT and
        # again by the insert RLS policy.  ON CONFLICT lets a concurrent replay fall
        # through to the receipt lookup below instead of raising.
        insert_query = (
            "INSERT INTO lms.enrolment_applications ("
            "idempotency_key, request_fingerprint, program_id, "
            "guardian_name, guardian_email, guardian_phone, guardian_relationship, "
            "learner_name, learner_age_years, notes, declaration_version, reference"
            ") "
            "SELECT "
            "%(idempotency_key)s, %(request_fingerprint)s, p.id, "
            "%(guardian_name)s, %(guardian_email)s, %(guardian_phone)s, "
            "%(guardian_relationship)s, %(learner_name)s, %(learner_age_years)s, "
            "%(notes)s, %(declaration_version)s, %(reference)s "
            "FROM lms.programs p "
            "WHERE p.id = %(program_id)s "
            "  AND p.status = 'published' "
            "  AND p.applications_enabled = true "
            "  AND (p.applications_open_at IS NULL OR now() >= p.applications_open_at) "
            "  AND (p.applications_close_at IS NULL OR now() < p.applications_close_at) "
            "ON CONFLICT DO NOTHING "
            f"RETURNING {_RECEIPT_COLUMNS}"
        )
        params = {
            "idempotency_key": submission.idempotency_key,
            "request_fingerprint": submission.request_fingerprint,
            "program_id": submission.program_id,
            "guardian_name": submission.guardian_name,
            "guardian_email": submission.guardian_email,
            "guardian_phone": submission.guardian_phone,
            "guardian_relationship": submission.guardian_relationship.value,
            "learner_name": submission.learner_name,
            "learner_age_years": submission.learner_age_years,
            "notes": submission.notes,
            "declaration_version": submission.declaration_version,
            "reference": submission.reference,
        }
        await cur.execute(insert_query, params)
        row = await cur.fetchone()

        if row is not None:
            record = _row_to_replay_record(row)
            await self._record_submitted_event(cur, record.id)
            await self._record_submission_evidence(cur, record.id, submission)
            return SubmissionResult(record=record, is_new=True)

        # Concurrency race or program not accepting applications: look for an existing row
        # with this idempotency key (visible because the transaction is scoped to it).
        existing_row = await self._select_receipt(cur, submission.idempotency_key)
        if existing_row is not None:
            if existing_row.request_fingerprint == submission.request_fingerprint:
                return SubmissionResult(record=existing_row, is_new=False)
            raise IdempotencyConflictError()

        raise ApplicationsClosedError(
            "this program", "it is not currently published or open for applications."
        )

    async def _record_submitted_event(
        self, cur: psycopg.AsyncCursor[dict[str, Any]], application_id: uuid.UUID
    ) -> None:
        """Write the 'submitted' audit event in the same transaction as the application row.

        Kept as its own method so a test can inject a controlled audit failure and
        prove that the application insert is rolled back with it.
        """
        await cur.execute(
            "INSERT INTO lms.application_audit_events ("
            "application_id, event_type, actor_id, detail"
            ") VALUES (%(application_id)s, 'submitted', NULL, NULL)",
            {"application_id": application_id},
        )

    async def _record_submission_evidence(
        self,
        cur: psycopg.AsyncCursor[dict[str, Any]],
        application_id: uuid.UUID,
        submission: ApplicationSubmission,
    ) -> None:
        """Persist explicitly supplied document acceptances and consent decisions atomically."""
        if not submission.document_acceptances and not submission.consent_decisions:
            return

        for acc in submission.document_acceptances:
            if acc.document_slug:
                await cur.execute(
                    "SELECT id, slug, is_required FROM lms.legal_documents WHERE slug = %(slug)s",
                    {"slug": acc.document_slug.strip()},
                )
                doc_row = await cur.fetchone()
                if doc_row is None:
                    raise InvalidApplicationConsentError(
                        f"Legal document '{acc.document_slug}' does not exist."
                    )
                await cur.execute(
                    "SELECT count(*) AS cnt FROM lms.legal_document_versions "
                    "WHERE document_id = %(doc_id)s",
                    {"doc_id": doc_row["id"]},
                )
                cnt_row = await cur.fetchone()
                if (cnt_row["cnt"] if cnt_row else 0) == 0:
                    if doc_row["is_required"]:
                        raise RequiredDocumentUnavailableError(str(doc_row["slug"]))
                    raise InvalidApplicationConsentError(
                        f"Legal document '{doc_row['slug']}' does not have an eligible "
                        "published version."
                    )

            if acc.document_version_id is None:
                raise InvalidApplicationConsentError(
                    "Explicit document_version_id is required to record document acceptance."
                )

            await cur.execute(
                "SELECT v.id, d.slug, d.is_required "
                "FROM lms.legal_document_versions v "
                "JOIN lms.legal_documents d ON d.id = v.document_id "
                "WHERE v.id = %(version_id)s",
                {"version_id": acc.document_version_id},
            )
            ver_row = await cur.fetchone()
            if ver_row is None:
                raise InvalidApplicationConsentError(
                    f"Document version '{acc.document_version_id}' is not an eligible "
                    "published version."
                )
            if acc.document_slug and ver_row["slug"] != acc.document_slug.strip():
                raise InvalidApplicationConsentError(
                    f"Document version '{acc.document_version_id}' does not belong to "
                    f"document '{acc.document_slug}'."
                )

            try:
                await cur.execute(
                    "INSERT INTO lms.document_acceptances ("
                    "document_version_id, application_id, signer_name, signer_email, "
                    "signer_ip_hash, signer_user_agent_summary, acceptance_context"
                    ") VALUES ("
                    "%(document_version_id)s, %(application_id)s, %(signer_name)s, "
                    "%(signer_email)s, %(signer_ip_hash)s, %(signer_user_agent_summary)s, "
                    "%(acceptance_context)s"
                    ")",
                    {
                        "document_version_id": acc.document_version_id,
                        "application_id": application_id,
                        "signer_name": submission.guardian_name,
                        "signer_email": submission.guardian_email,
                        "signer_ip_hash": submission.signer_ip_hash,
                        "signer_user_agent_summary": submission.signer_user_agent_summary,
                        "acceptance_context": (
                            Jsonb(acc.acceptance_context)
                            if acc.acceptance_context is not None
                            else None
                        ),
                    },
                )
            except (
                psycopg.errors.CheckViolation,
                psycopg.errors.ForeignKeyViolation,
                psycopg.errors.InsufficientPrivilege,
                psycopg.errors.UniqueViolation,
            ) as err:
                raise InvalidApplicationConsentError(
                    f"Document acceptance for version '{acc.document_version_id}' was rejected."
                ) from err

        for dec in submission.consent_decisions:
            await cur.execute(
                "SELECT p.id, p.code, p.document_id, d.slug AS document_slug, "
                "d.is_required AS document_is_required "
                "FROM lms.consent_purposes p "
                "JOIN lms.legal_documents d ON d.id = p.document_id "
                "WHERE p.code = %(code)s",
                {"code": dec.purpose_code.strip()},
            )
            purpose_row = await cur.fetchone()
            if purpose_row is None:
                raise InvalidApplicationConsentError(
                    f"Consent purpose '{dec.purpose_code}' is not active or does not exist."
                )

            await cur.execute(
                "SELECT count(*) AS cnt FROM lms.legal_document_versions "
                "WHERE document_id = %(doc_id)s",
                {"doc_id": purpose_row["document_id"]},
            )
            pub_cnt_row = await cur.fetchone()
            if (pub_cnt_row["cnt"] if pub_cnt_row else 0) == 0:
                if purpose_row["document_is_required"]:
                    raise RequiredDocumentUnavailableError(str(purpose_row["document_slug"]))
                raise InvalidApplicationConsentError(
                    f"Legal document '{purpose_row['document_slug']}' covering purpose "
                    f"'{dec.purpose_code}' has no eligible published version."
                )

            await cur.execute(
                "SELECT id, document_id FROM lms.legal_document_versions WHERE id = %(version_id)s",
                {"version_id": dec.document_version_id},
            )
            ver_row = await cur.fetchone()
            if ver_row is None:
                raise InvalidApplicationConsentError(
                    f"Document version '{dec.document_version_id}' is not an eligible "
                    "published version."
                )
            if ver_row["document_id"] != purpose_row["document_id"]:
                raise InvalidApplicationConsentError(
                    f"Document version '{dec.document_version_id}' does not match the legal "
                    f"document covering purpose '{dec.purpose_code}'."
                )

            try:
                await cur.execute(
                    "INSERT INTO lms.guardian_consents ("
                    "purpose_id, document_version_id, application_id, status, "
                    "signer_name, signer_email, signer_ip_hash, signer_user_agent_summary, "
                    "audit_metadata"
                    ") VALUES ("
                    "%(purpose_id)s, %(document_version_id)s, %(application_id)s, "
                    "%(status)s::lms.consent_decision_status, %(signer_name)s, "
                    "%(signer_email)s, %(signer_ip_hash)s, %(signer_user_agent_summary)s, "
                    "%(audit_metadata)s"
                    ")",
                    {
                        "purpose_id": purpose_row["id"],
                        "document_version_id": dec.document_version_id,
                        "application_id": application_id,
                        "status": dec.status.value,
                        "signer_name": submission.guardian_name,
                        "signer_email": submission.guardian_email,
                        "signer_ip_hash": submission.signer_ip_hash,
                        "signer_user_agent_summary": submission.signer_user_agent_summary,
                        "audit_metadata": (
                            Jsonb(dec.audit_metadata) if dec.audit_metadata is not None else None
                        ),
                    },
                )
            except (
                psycopg.errors.CheckViolation,
                psycopg.errors.ForeignKeyViolation,
                psycopg.errors.InsufficientPrivilege,
                psycopg.errors.UniqueViolation,
            ) as err:
                raise InvalidApplicationConsentError(
                    f"Consent decision for purpose '{dec.purpose_code}' was rejected."
                ) from err

    @staticmethod
    async def _select_receipt(
        cur: psycopg.AsyncCursor[dict[str, Any]], key: uuid.UUID
    ) -> ApplicationReplayRecord | None:
        await cur.execute(
            f"SELECT {_RECEIPT_COLUMNS} FROM lms.enrolment_applications "
            "WHERE idempotency_key = %(key)s",
            {"key": key},
        )
        row = await cur.fetchone()
        return _row_to_replay_record(row) if row else None
