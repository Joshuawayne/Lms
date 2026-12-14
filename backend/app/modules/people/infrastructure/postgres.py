"""PostgreSQL persistence adapters for the people, guardian authority, and consent module.

Uses:
- ``lms_api`` connection factory for public read-only legal document and consent purpose access.
- ``lms_portal`` connection factory with transaction-local RLS context (`lms.account_id`,
  `lms.supabase_user_id`, `lms.session_token_hash`) for authenticated family and admin operations.
"""

from __future__ import annotations

import hashlib
import json
import uuid
from collections.abc import Callable, Generator
from contextlib import AbstractAsyncContextManager, contextmanager
from datetime import UTC, datetime
from typing import Any, cast

import psycopg
from psycopg.rows import dict_row
from psycopg.types.json import Jsonb

from app.infrastructure.database.portal_scope import apply_portal_tx_scope
from app.modules.people.application.errors import (
    AccountAttachmentTargetNotFoundError,
    ApplicationNotFoundError,
    ConsentNotFoundError,
    DocumentVersionUnavailableError,
    FamilyConflictError,
    FamilyValidationError,
    ForbiddenFamilyOperationError,
    GuardianLearnerLinkNotFoundError,
    GuardianNotFoundError,
    LearnerNotFoundError,
    LegalDocumentNotFoundError,
    PeopleError,
    PeopleServiceUnavailableError,
)
from app.modules.people.application.ports import (
    CreateGuardianProfileInput,
    CreateLearnerProfileInput,
    CreatePendingLinkInput,
    FamilyPortalRepositoryPort,
    PortalTxScope,
    PublicLegalDocumentRepositoryPort,
    RecordAuthorityDecisionInput,
    RecordPortalConsentDecisionInput,
    RecordPortalDocumentAcceptanceInput,
    UpdateGuardianProfileInput,
    UpdateLearnerProfileInput,
)
from app.modules.people.domain.entities import (
    AdminAccountSummary,
    AdminApplicationDetail,
    AdminApplicationSummary,
    AdminOverviewMetrics,
    AdminProgramSummary,
    ApplicationProfileMatch,
    ApplicationReviewDecision,
    ApplicationReviewEvent,
    ConsentEvent,
    ConsentPurpose,
    DocumentAcceptance,
    GuardianAuthorityCheck,
    GuardianConsent,
    GuardianLearnerLink,
    GuardianProfile,
    GuardianProfileDetail,
    LearnerProfile,
    LearnerProfileDetail,
    LegalDocument,
    LegalDocumentVersion,
    PortalConsentHistory,
    PortalFamilyContext,
    PublishedLegalDocument,
)
from app.modules.people.domain.values import (
    ConsentDecisionStatus,
)
from app.modules.people.infrastructure.query_builders import (
    CHECK_COLUMNS as _CHECK_COLUMNS,
)
from app.modules.people.infrastructure.query_builders import (
    DOC_COLUMNS as _DOC_COLUMNS,
)
from app.modules.people.infrastructure.query_builders import (
    DOC_VERSION_COLUMNS as _DOC_VERSION_COLUMNS,
)
from app.modules.people.infrastructure.query_builders import (
    GUARDIAN_COLUMNS as _GUARDIAN_COLUMNS,
)
from app.modules.people.infrastructure.query_builders import (
    LEARNER_COLUMNS as _LEARNER_COLUMNS,
)
from app.modules.people.infrastructure.query_builders import (
    LINK_COLUMNS as _LINK_COLUMNS,
)
from app.modules.people.infrastructure.query_builders import (
    PURPOSE_COLUMNS as _PURPOSE_COLUMNS,
)
from app.modules.people.infrastructure.query_builders import (
    build_application_filter,
    build_metrics_query_and_params,
    build_programs_filter,
)
from app.modules.people.infrastructure.row_mappers import (
    row_to_authority_check as _row_to_authority_check,
)
from app.modules.people.infrastructure.row_mappers import (
    row_to_consent_event as _row_to_consent_event,
)
from app.modules.people.infrastructure.row_mappers import (
    row_to_consent_purpose as _row_to_consent_purpose,
)
from app.modules.people.infrastructure.row_mappers import (
    row_to_document_acceptance as _row_to_document_acceptance,
)
from app.modules.people.infrastructure.row_mappers import (
    row_to_guardian_consent as _row_to_guardian_consent,
)
from app.modules.people.infrastructure.row_mappers import (
    row_to_guardian_learner_link as _row_to_guardian_learner_link,
)
from app.modules.people.infrastructure.row_mappers import (
    row_to_guardian_profile as _row_to_guardian_profile,
)
from app.modules.people.infrastructure.row_mappers import (
    row_to_learner_profile as _row_to_learner_profile,
)
from app.modules.people.infrastructure.row_mappers import (
    row_to_legal_document as _row_to_legal_document,
)
from app.modules.people.infrastructure.row_mappers import (
    row_to_legal_document_version as _row_to_legal_document_version,
)

AsyncConnectionFactory = Callable[[], AbstractAsyncContextManager[psycopg.AsyncConnection[Any]]]


@contextmanager
def _unavailable_as_people_error() -> Generator[None]:
    """Translate connectivity and socket failures into retryable 503 people errors."""
    try:
        yield
    except (
        psycopg.OperationalError,
        psycopg.errors.ConnectionException,
        psycopg.errors.QueryCanceled,
        psycopg.errors.AdminShutdown,
        OSError,
    ) as err:
        raise PeopleServiceUnavailableError() from err


async def _set_tx_scope(cur: psycopg.AsyncCursor[Any], scope: PortalTxScope) -> None:
    """Set transaction-local (is_local = true) RLS variables for lms_portal."""
    await apply_portal_tx_scope(
        cur,
        session_token_hash=scope.session_token_hash,
        account_id=scope.account_id,
        supabase_user_id=scope.supabase_user_id,
    )


def _clean_pg_message(err: Exception) -> str:
    diag = getattr(err, "diag", None)
    if diag is not None and getattr(diag, "message_primary", None):
        return str(diag.message_primary)
    return str(err).splitlines()[0].strip()


def _translate_pg_error(err: Exception, *, not_found_target: str = "record") -> PeopleError:
    if isinstance(
        err,
        (
            psycopg.OperationalError,
            psycopg.errors.ConnectionException,
            psycopg.errors.QueryCanceled,
            psycopg.errors.AdminShutdown,
            OSError,
        ),
    ):
        raise PeopleServiceUnavailableError() from err

    msg = _clean_pg_message(err)
    lower = msg.lower()
    if isinstance(err, psycopg.errors.NoDataFound):
        if "guardian-learner link" in lower or "relationship" in lower:
            return GuardianLearnerLinkNotFoundError(not_found_target)
        if "guardian profile" in lower:
            return GuardianNotFoundError(not_found_target)
        if "learner profile" in lower:
            return LearnerNotFoundError(not_found_target)
        if "application" in lower:
            return ApplicationNotFoundError(not_found_target)
        if "consent record" in lower:
            return ConsentNotFoundError(not_found_target)
        return AccountAttachmentTargetNotFoundError(msg)

    if isinstance(err, psycopg.errors.InsufficientPrivilege):
        return ForbiddenFamilyOperationError(msg)

    if isinstance(err, psycopg.errors.UniqueViolation):
        if "guardian_learner_links_unique" in lower:
            return FamilyConflictError(
                "A relationship between this guardian and learner already exists."
            )
        if "guardian_consents_active_family_purpose_uidx" in lower:
            return FamilyConflictError(
                "An active granted consent already exists for this learner and purpose. "
                "Withdraw the existing consent before recording a new grant."
            )
        if (
            "guardian_profiles_account_unique" in lower
            or "learner_profiles_account_unique" in lower
        ):
            return FamilyConflictError("Account is already attached to another profile.")
        if "portal_mutation_receipts" in lower:
            return FamilyConflictError(
                "Conflicting mutation with this idempotency key already exists."
            )
        return FamilyConflictError(msg)

    if isinstance(
        err,
        (
            psycopg.errors.CheckViolation,
            psycopg.errors.ForeignKeyViolation,
            psycopg.errors.NotNullViolation,
            psycopg.errors.RaiseException,
        ),
    ):
        if (
            "already attached" in lower
            or "already matched" in lower
            or "acceptances or consents already linked" in lower
            or "conflict" in lower
        ):
            return FamilyConflictError(msg)
        if isinstance(err, psycopg.errors.ForeignKeyViolation):
            if "guardian_profile_id" in lower:
                return GuardianNotFoundError(not_found_target)
            if "learner_profile_id" in lower:
                return LearnerNotFoundError(not_found_target)
            if "application_id" in lower:
                return ApplicationNotFoundError(not_found_target)
        return FamilyValidationError(msg)

    # Re-raise unexpected database/programming errors (e.g. syntax, undefined relation)
    # so ExceptionHandlerMiddleware translates them to RFC 9457 500 without leaking raw details.
    raise err


def _fingerprint_mutation(action: str, params: dict[str, Any]) -> str:
    """Deterministic SHA-256 digest of mutation action and canonicalized parameters."""
    canonical = json.dumps({"action": action, **params}, sort_keys=True, default=str)
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


class PostgresPublicLegalDocumentRepository(PublicLegalDocumentRepositoryPort):
    """Public legal document repository running under ``lms_api``."""

    def __init__(self, connection_factory: AsyncConnectionFactory) -> None:
        self._connect = connection_factory

    async def list_published_documents(self) -> list[PublishedLegalDocument]:
        with _unavailable_as_people_error():
            async with self._connect() as conn, conn.cursor(row_factory=dict_row) as cur:
                await cur.execute(
                    f"SELECT {_DOC_COLUMNS} FROM lms.legal_documents "
                    "ORDER BY is_required DESC, slug ASC"
                )
                doc_rows = await cur.fetchall()
                if not doc_rows:
                    return []

                await cur.execute(
                    f"SELECT {_DOC_VERSION_COLUMNS} FROM lms.legal_document_versions "
                    "WHERE is_active = true AND published_at IS NOT NULL "
                    "AND (effective_from IS NULL OR now() >= effective_from) "
                    "AND (effective_to IS NULL OR now() < effective_to) "
                    "ORDER BY version_number DESC"
                )
                ver_rows = await cur.fetchall()
                versions_by_doc: dict[uuid.UUID, LegalDocumentVersion] = {}
                for v_row in ver_rows:
                    doc_id = v_row["document_id"]
                    if doc_id not in versions_by_doc:
                        versions_by_doc[doc_id] = _row_to_legal_document_version(v_row)

                await cur.execute(
                    f"SELECT {_PURPOSE_COLUMNS} FROM lms.consent_purposes "
                    "WHERE is_active = true ORDER BY code ASC"
                )
                purpose_rows = await cur.fetchall()
                purposes_by_doc: dict[uuid.UUID, list[ConsentPurpose]] = {}
                for p_row in purpose_rows:
                    purposes_by_doc.setdefault(p_row["document_id"], []).append(
                        _row_to_consent_purpose(p_row)
                    )

                results: list[PublishedLegalDocument] = []
                for d_row in doc_rows:
                    doc = _row_to_legal_document(d_row)
                    active_ver = versions_by_doc.get(doc.id)
                    if active_ver is None:
                        continue
                    results.append(
                        PublishedLegalDocument(
                            document=doc,
                            active_version=active_ver,
                            consent_purposes=tuple(purposes_by_doc.get(doc.id, [])),
                        )
                    )
                return results

    async def get_published_document_by_slug(self, slug: str) -> PublishedLegalDocument:
        with _unavailable_as_people_error():
            async with self._connect() as conn, conn.cursor(row_factory=dict_row) as cur:
                await cur.execute(
                    f"SELECT {_DOC_COLUMNS} FROM lms.legal_documents WHERE slug = %(slug)s",
                    {"slug": slug},
                )
                doc_row = await cur.fetchone()
                if doc_row is None:
                    raise LegalDocumentNotFoundError(slug)

                doc = _row_to_legal_document(doc_row)

                await cur.execute(
                    f"SELECT {_DOC_VERSION_COLUMNS} FROM lms.legal_document_versions "
                    "WHERE document_id = %(doc_id)s "
                    "AND is_active = true AND published_at IS NOT NULL "
                    "AND (effective_from IS NULL OR now() >= effective_from) "
                    "AND (effective_to IS NULL OR now() < effective_to) "
                    "ORDER BY version_number DESC LIMIT 1",
                    {"doc_id": doc.id},
                )
                ver_row = await cur.fetchone()
                if ver_row is None:
                    raise DocumentVersionUnavailableError(slug, is_required=doc.is_required)

                await cur.execute(
                    f"SELECT {_PURPOSE_COLUMNS} FROM lms.consent_purposes "
                    "WHERE document_id = %(doc_id)s AND is_active = true ORDER BY code ASC",
                    {"doc_id": doc.id},
                )
                purpose_rows = await cur.fetchall()
                return PublishedLegalDocument(
                    document=doc,
                    active_version=_row_to_legal_document_version(ver_row),
                    consent_purposes=tuple(_row_to_consent_purpose(r) for r in purpose_rows),
                )


class PostgresFamilyPortalRepository(FamilyPortalRepositoryPort):
    """Family, authority, and consent repository running under ``lms_portal``."""

    def __init__(self, portal_connection_factory: AsyncConnectionFactory) -> None:
        self._connect = portal_connection_factory

    async def _check_mutation_receipt(
        self,
        cur: psycopg.AsyncCursor[Any],
        *,
        idempotency_key: uuid.UUID,
        account_id: uuid.UUID,
        action: str,
        fingerprint: str,
    ) -> uuid.UUID | None:
        await cur.execute(
            "SELECT action, request_fingerprint, resource_id, account_id "
            "FROM lms.portal_mutation_receipts "
            "WHERE idempotency_key = %(key)s AND account_id = %(account_id)s "
            "FOR UPDATE",
            {"key": idempotency_key, "account_id": account_id},
        )
        row = await cur.fetchone()
        if row is None:
            return None
        if (
            row["request_fingerprint"] != fingerprint
            or row["action"] != action
            or row["account_id"] != account_id
        ):
            raise FamilyConflictError(
                f"Idempotency key '{idempotency_key}' was previously "
                "used with different parameters."
            )
        return cast(uuid.UUID, row["resource_id"])

    async def _record_mutation_receipt(
        self,
        cur: psycopg.AsyncCursor[Any],
        *,
        idempotency_key: uuid.UUID,
        account_id: uuid.UUID,
        action: str,
        fingerprint: str,
        resource_id: uuid.UUID,
        payload: dict[str, Any],
    ) -> None:
        await cur.execute(
            "INSERT INTO lms.portal_mutation_receipts ("
            "idempotency_key, account_id, action, request_fingerprint, "
            "resource_id, response_payload"
            ") VALUES ("
            "%(key)s, %(account_id)s, %(action)s, %(fingerprint)s, %(resource_id)s, %(payload)s"
            ") ON CONFLICT (account_id, idempotency_key) DO NOTHING",
            {
                "key": idempotency_key,
                "account_id": account_id,
                "action": action,
                "fingerprint": fingerprint,
                "resource_id": resource_id,
                "payload": Jsonb(payload),
            },
        )

    async def _fetch_links_with_checks(
        self,
        cur: psycopg.AsyncCursor[Any],
        where_sql: str,
        params: dict[str, Any],
        *,
        include_checks: bool,
    ) -> tuple[GuardianLearnerLink, ...]:
        await cur.execute(
            f"SELECT {_LINK_COLUMNS} FROM lms.guardian_learner_links "
            f"WHERE {where_sql} ORDER BY is_primary_contact DESC, created_at ASC, id ASC",
            params,
        )
        link_rows = await cur.fetchall()
        if not link_rows:
            return ()

        checks_by_link: dict[uuid.UUID, list[GuardianAuthorityCheck]] = {}
        if include_checks:
            link_ids = [r["id"] for r in link_rows]
            await cur.execute(
                f"SELECT {_CHECK_COLUMNS} FROM lms.guardian_authority_checks "
                "WHERE link_id = ANY(%(link_ids)s) ORDER BY checked_at ASC, id ASC",
                {"link_ids": link_ids},
            )
            for c_row in await cur.fetchall():
                checks_by_link.setdefault(c_row["link_id"], []).append(
                    _row_to_authority_check(c_row)
                )

        return tuple(
            _row_to_guardian_learner_link(r, tuple(checks_by_link.get(r["id"], [])))
            for r in link_rows
        )

    async def _fetch_acceptances(
        self,
        cur: psycopg.AsyncCursor[Any],
        where_sql: str,
        params: dict[str, Any],
        *,
        limit: int | None = None,
    ) -> tuple[DocumentAcceptance, ...]:
        query_params = dict(params)
        limit_sql = ""
        if limit is not None:
            limit_sql = "LIMIT %(fetch_limit)s"
            query_params["fetch_limit"] = limit
        await cur.execute(
            "SELECT a.id, a.document_version_id, d.slug AS document_slug, "
            "d.document_type, d.title AS document_title, v.version_number, v.content_sha256, "
            "a.application_id, a.account_id, a.guardian_profile_id, a.accepted_at, "
            "a.signer_name, a.signer_email, a.acceptance_context, a.created_at "
            "FROM lms.document_acceptances a "
            "LEFT JOIN lms.legal_document_versions v ON v.id = a.document_version_id "
            "LEFT JOIN lms.legal_documents d ON d.id = v.document_id "
            f"WHERE {where_sql} "
            f"ORDER BY a.accepted_at DESC, a.created_at DESC, a.id DESC {limit_sql}",
            query_params,
        )
        return tuple(_row_to_document_acceptance(r) for r in await cur.fetchall())

    async def _fetch_consents_with_events(
        self,
        cur: psycopg.AsyncCursor[Any],
        where_sql: str,
        params: dict[str, Any],
        *,
        limit: int | None = None,
    ) -> tuple[GuardianConsent, ...]:
        query_params = dict(params)
        limit_sql = ""
        if limit is not None:
            limit_sql = "LIMIT %(fetch_limit)s"
            query_params["fetch_limit"] = limit
        await cur.execute(
            "SELECT c.id, c.purpose_id, p.code AS purpose_code, p.category AS purpose_category, "
            "p.title AS purpose_title, p.is_mandatory, c.document_version_id, "
            "d.slug AS document_slug, v.version_number, v.content_sha256, "
            "c.application_id, c.guardian_profile_id, c.learner_profile_id, "
            "c.status, c.decided_at, c.withdrawn_at, c.withdrawal_reason, "
            "c.signer_name, c.signer_email, c.audit_metadata, c.created_at, c.updated_at "
            "FROM lms.guardian_consents c "
            "JOIN lms.consent_purposes p ON p.id = c.purpose_id "
            "JOIN lms.legal_document_versions v ON v.id = c.document_version_id "
            "JOIN lms.legal_documents d ON d.id = v.document_id "
            f"WHERE {where_sql} "
            f"ORDER BY c.decided_at DESC, c.created_at DESC, c.id DESC {limit_sql}",
            query_params,
        )
        consent_rows = await cur.fetchall()
        if not consent_rows:
            return ()

        consent_ids = [r["id"] for r in consent_rows]
        await cur.execute(
            "SELECT id, consent_id, event_type, previous_status, new_status, reason, "
            "actor_account_id, metadata, occurred_at "
            "FROM lms.consent_events "
            "WHERE consent_id = ANY(%(consent_ids)s) "
            "ORDER BY occurred_at ASC, id ASC",
            {"consent_ids": consent_ids},
        )
        events_by_consent: dict[uuid.UUID, list[ConsentEvent]] = {}
        for e_row in await cur.fetchall():
            events_by_consent.setdefault(e_row["consent_id"], []).append(
                _row_to_consent_event(e_row)
            )

        return tuple(
            _row_to_guardian_consent(r, tuple(events_by_consent.get(r["id"], [])))
            for r in consent_rows
        )

    async def list_guardians(
        self,
        scope: PortalTxScope,
        *,
        search: str | None = None,
        identity_verified: bool | None = None,
        has_account: bool | None = None,
        page: int = 1,
        page_size: int = 20,
    ) -> tuple[list[GuardianProfile], int]:
        clauses: list[str] = ["TRUE"]
        params: dict[str, Any] = {
            "limit": page_size,
            "offset": (page - 1) * page_size,
        }
        if search:
            clauses.append(
                "(first_name ILIKE %(search)s OR last_name ILIKE %(search)s "
                "OR email ILIKE %(search)s OR COALESCE(phone, '') ILIKE %(search)s)"
            )
            params["search"] = f"%{search}%"
        if identity_verified is not None:
            clauses.append("identity_verified = %(identity_verified)s")
            params["identity_verified"] = identity_verified
        if has_account is True:
            clauses.append("account_id IS NOT NULL")
        elif has_account is False:
            clauses.append("account_id IS NULL")

        where_sql = " AND ".join(clauses)
        with _unavailable_as_people_error():
            async with (
                self._connect() as conn,
                conn.transaction(),
                conn.cursor(row_factory=dict_row) as cur,
            ):
                await _set_tx_scope(cur, scope)
                await cur.execute(
                    f"SELECT count(*) AS total FROM lms.guardian_profiles WHERE {where_sql}",
                    params,
                )
                total_row = await cur.fetchone()
                total = int(total_row["total"]) if total_row else 0

                await cur.execute(
                    f"SELECT {_GUARDIAN_COLUMNS} FROM lms.guardian_profiles "
                    f"WHERE {where_sql} "
                    "ORDER BY created_at DESC, id ASC "
                    "LIMIT %(limit)s OFFSET %(offset)s",
                    params,
                )
                items = [_row_to_guardian_profile(r) for r in await cur.fetchall()]
                return items, total

    async def get_guardian_detail(
        self,
        scope: PortalTxScope,
        guardian_id: uuid.UUID,
    ) -> GuardianProfileDetail | None:
        with _unavailable_as_people_error():
            async with (
                self._connect() as conn,
                conn.transaction(),
                conn.cursor(row_factory=dict_row) as cur,
            ):
                await _set_tx_scope(cur, scope)
                await cur.execute(
                    f"SELECT {_GUARDIAN_COLUMNS} FROM lms.guardian_profiles WHERE id = %(id)s",
                    {"id": guardian_id},
                )
                row = await cur.fetchone()
                if row is None:
                    return None
                profile = _row_to_guardian_profile(row)
                links = await self._fetch_links_with_checks(
                    cur,
                    "guardian_profile_id = %(gid)s",
                    {"gid": guardian_id},
                    include_checks=True,
                )
                acceptances = await self._fetch_acceptances(
                    cur,
                    "a.guardian_profile_id = %(gid)s",
                    {"gid": guardian_id},
                )
                consents = await self._fetch_consents_with_events(
                    cur,
                    "c.guardian_profile_id = %(gid)s",
                    {"gid": guardian_id},
                )
                return GuardianProfileDetail(
                    profile=profile,
                    relationships=links,
                    document_acceptances=acceptances,
                    consents=consents,
                )

    async def create_guardian_profile(
        self,
        scope: PortalTxScope,
        data: CreateGuardianProfileInput,
    ) -> GuardianProfile:
        now = datetime.now(UTC)
        with _unavailable_as_people_error():
            try:
                async with (
                    self._connect() as conn,
                    conn.transaction(),
                    conn.cursor(row_factory=dict_row) as cur,
                ):
                    await _set_tx_scope(cur, scope)
                    fingerprint: str | None = None
                    if data.idempotency_key is not None:
                        fingerprint = _fingerprint_mutation(
                            "create_guardian_profile",
                            {
                                "first_name": data.first_name.strip(),
                                "last_name": data.last_name.strip(),
                                "email": data.email.strip().lower(),
                                "phone": data.phone.strip() if data.phone else None,
                                "alternative_phone": (
                                    data.alternative_phone.strip()
                                    if data.alternative_phone
                                    else None
                                ),
                                "preferred_contact_channel": data.preferred_contact_channel.value,
                                "identity_verified": data.identity_verified,
                                "notes": data.notes.strip() if data.notes else None,
                            },
                        )
                        existing_id = await self._check_mutation_receipt(
                            cur,
                            idempotency_key=data.idempotency_key,
                            account_id=scope.account_id,
                            action="create_guardian_profile",
                            fingerprint=fingerprint,
                        )
                        if existing_id is not None:
                            await cur.execute(
                                f"SELECT {_GUARDIAN_COLUMNS} "
                                "FROM lms.guardian_profiles WHERE id = %(id)s",
                                {"id": existing_id},
                            )
                            r = await cur.fetchone()
                            if r is not None:
                                return _row_to_guardian_profile(r)

                    await cur.execute(
                        "INSERT INTO lms.guardian_profiles ("
                        "first_name, last_name, email, phone, alternative_phone, "
                        "preferred_contact_channel, identity_verified, identity_verified_at, "
                        "verified_by_account_id, notes"
                        ") VALUES ("
                        "%(first_name)s, %(last_name)s, %(email)s, %(phone)s, "
                        "%(alternative_phone)s, %(preferred_contact_channel)s, "
                        "%(identity_verified)s, %(identity_verified_at)s, "
                        "%(verified_by_account_id)s, %(notes)s"
                        f") RETURNING {_GUARDIAN_COLUMNS}",
                        {
                            "first_name": data.first_name.strip(),
                            "last_name": data.last_name.strip(),
                            "email": data.email.strip().lower(),
                            "phone": data.phone.strip() if data.phone else None,
                            "alternative_phone": (
                                data.alternative_phone.strip() if data.alternative_phone else None
                            ),
                            "preferred_contact_channel": data.preferred_contact_channel.value,
                            "identity_verified": data.identity_verified,
                            "identity_verified_at": now if data.identity_verified else None,
                            "verified_by_account_id": (
                                scope.account_id if data.identity_verified else None
                            ),
                            "notes": data.notes.strip() if data.notes else None,
                        },
                    )
                    row = await cur.fetchone()
                    assert row is not None
                    profile = _row_to_guardian_profile(row)

                    await cur.execute(
                        "INSERT INTO lms.identity_audit_events ("
                        "event_type, actor_account_id, target_account_id, request_id, detail"
                        ") VALUES ("
                        "'account_status_changed'::lms.identity_audit_event_type, "
                        "%(actor_id)s, NULL, %(request_id)s, %(detail)s"
                        ")",
                        {
                            "actor_id": scope.account_id,
                            "request_id": scope.request_id,
                            "detail": Jsonb(
                                {
                                    "action": "guardian_profile_created",
                                    "guardian_profile_id": str(profile.id),
                                    "identity_verified": profile.identity_verified,
                                }
                            ),
                        },
                    )
                    if data.idempotency_key is not None and fingerprint is not None:
                        await self._record_mutation_receipt(
                            cur,
                            idempotency_key=data.idempotency_key,
                            account_id=scope.account_id,
                            action="create_guardian_profile",
                            fingerprint=fingerprint,
                            resource_id=profile.id,
                            payload={"guardian_profile_id": str(profile.id)},
                        )
                    return profile
            except psycopg.Error as err:
                raise _translate_pg_error(err) from err

    async def update_guardian_profile(
        self,
        scope: PortalTxScope,
        data: UpdateGuardianProfileInput,
    ) -> GuardianProfile:
        assignments: list[str] = []
        params: dict[str, Any] = {"id": data.guardian_id}
        changed_fields: list[str] = []

        if data.first_name is not None:
            assignments.append("first_name = %(first_name)s")
            params["first_name"] = data.first_name.strip()
            changed_fields.append("first_name")
        if data.last_name is not None:
            assignments.append("last_name = %(last_name)s")
            params["last_name"] = data.last_name.strip()
            changed_fields.append("last_name")
        if data.email is not None:
            assignments.append("email = %(email)s")
            params["email"] = data.email.strip().lower()
            changed_fields.append("email")
        if data.clear_phone:
            assignments.append("phone = NULL")
            changed_fields.append("phone")
        elif data.phone is not None:
            assignments.append("phone = %(phone)s")
            params["phone"] = data.phone.strip()
            changed_fields.append("phone")
        if data.clear_alternative_phone:
            assignments.append("alternative_phone = NULL")
            changed_fields.append("alternative_phone")
        elif data.alternative_phone is not None:
            assignments.append("alternative_phone = %(alternative_phone)s")
            params["alternative_phone"] = data.alternative_phone.strip()
            changed_fields.append("alternative_phone")
        if data.preferred_contact_channel is not None:
            assignments.append("preferred_contact_channel = %(preferred_contact_channel)s")
            params["preferred_contact_channel"] = data.preferred_contact_channel.value
            changed_fields.append("preferred_contact_channel")
        if data.clear_notes:
            assignments.append("notes = NULL")
            changed_fields.append("notes")
        elif data.notes is not None:
            assignments.append("notes = %(notes)s")
            params["notes"] = data.notes.strip()
            changed_fields.append("notes")

        set_sql = ", ".join(assignments)
        with _unavailable_as_people_error():
            try:
                async with (
                    self._connect() as conn,
                    conn.transaction(),
                    conn.cursor(row_factory=dict_row) as cur,
                ):
                    await _set_tx_scope(cur, scope)
                    if data.expected_updated_at is not None:
                        await cur.execute(
                            "SELECT updated_at FROM lms.guardian_profiles "
                            "WHERE id = %(id)s FOR UPDATE",
                            {"id": data.guardian_id},
                        )
                        existing = await cur.fetchone()
                        if existing is None:
                            raise GuardianNotFoundError(str(data.guardian_id))
                        if existing["updated_at"] != data.expected_updated_at:
                            raise FamilyConflictError(
                                f"Guardian profile was modified concurrently: "
                                f"expected updated_at '{data.expected_updated_at.isoformat()}', "
                                f"found '{existing['updated_at'].isoformat()}'."
                            )

                    await cur.execute(
                        f"UPDATE lms.guardian_profiles SET {set_sql} "
                        f"WHERE id = %(id)s RETURNING {_GUARDIAN_COLUMNS}",
                        params,
                    )
                    row = await cur.fetchone()
                    if row is None:
                        raise GuardianNotFoundError(str(data.guardian_id))
                    profile = _row_to_guardian_profile(row)

                    await cur.execute(
                        "INSERT INTO lms.identity_audit_events ("
                        "event_type, actor_account_id, target_account_id, request_id, detail"
                        ") VALUES ("
                        "'account_status_changed'::lms.identity_audit_event_type, "
                        "%(actor_id)s, %(target_id)s, %(request_id)s, %(detail)s"
                        ")",
                        {
                            "actor_id": scope.account_id,
                            "target_id": profile.account_id,
                            "request_id": scope.request_id,
                            "detail": Jsonb(
                                {
                                    "action": "guardian_profile_updated",
                                    "guardian_profile_id": str(profile.id),
                                    "changed_fields": changed_fields,
                                    "audit_notes": data.audit_notes.strip(),
                                }
                            ),
                        },
                    )
                    return profile
            except psycopg.Error as err:
                raise _translate_pg_error(err, not_found_target=str(data.guardian_id)) from err

    async def attach_account_to_guardian(
        self,
        scope: PortalTxScope,
        *,
        guardian_id: uuid.UUID,
        account_id: uuid.UUID,
        assignment_notes: str,
    ) -> GuardianProfile:
        with _unavailable_as_people_error():
            try:
                async with (
                    self._connect() as conn,
                    conn.transaction(),
                    conn.cursor(row_factory=dict_row) as cur,
                ):
                    await _set_tx_scope(cur, scope)
                    await cur.execute(
                        "SELECT lms.attach_account_to_guardian_profile("
                        "%(guardian_id)s, %(account_id)s, %(notes)s"
                        ")",
                        {
                            "guardian_id": guardian_id,
                            "account_id": account_id,
                            "notes": assignment_notes,
                        },
                    )
                    await cur.execute(
                        f"SELECT {_GUARDIAN_COLUMNS} FROM lms.guardian_profiles WHERE id = %(id)s",
                        {"id": guardian_id},
                    )
                    row = await cur.fetchone()
                    if row is None:
                        raise GuardianNotFoundError(str(guardian_id))
                    return _row_to_guardian_profile(row)
            except psycopg.Error as err:
                raise _translate_pg_error(err, not_found_target=str(guardian_id)) from err

    async def list_learners(
        self,
        scope: PortalTxScope,
        *,
        search: str | None = None,
        has_account: bool | None = None,
        page: int = 1,
        page_size: int = 20,
    ) -> tuple[list[LearnerProfile], int]:
        clauses: list[str] = ["TRUE"]
        params: dict[str, Any] = {
            "limit": page_size,
            "offset": (page - 1) * page_size,
        }
        if search:
            clauses.append(
                "(first_name ILIKE %(search)s OR last_name ILIKE %(search)s "
                "OR COALESCE(preferred_name, '') ILIKE %(search)s)"
            )
            params["search"] = f"%{search}%"
        if has_account is True:
            clauses.append("account_id IS NOT NULL")
        elif has_account is False:
            clauses.append("account_id IS NULL")

        where_sql = " AND ".join(clauses)
        with _unavailable_as_people_error():
            async with (
                self._connect() as conn,
                conn.transaction(),
                conn.cursor(row_factory=dict_row) as cur,
            ):
                await _set_tx_scope(cur, scope)
                await cur.execute(
                    f"SELECT count(*) AS total FROM lms.learner_profiles WHERE {where_sql}",
                    params,
                )
                total_row = await cur.fetchone()
                total = int(total_row["total"]) if total_row else 0

                await cur.execute(
                    f"SELECT {_LEARNER_COLUMNS} FROM lms.learner_profiles "
                    f"WHERE {where_sql} "
                    "ORDER BY created_at DESC, id ASC "
                    "LIMIT %(limit)s OFFSET %(offset)s",
                    params,
                )
                items = [_row_to_learner_profile(r) for r in await cur.fetchall()]
                return items, total

    async def get_learner_detail(
        self,
        scope: PortalTxScope,
        learner_id: uuid.UUID,
    ) -> LearnerProfileDetail | None:
        with _unavailable_as_people_error():
            async with (
                self._connect() as conn,
                conn.transaction(),
                conn.cursor(row_factory=dict_row) as cur,
            ):
                await _set_tx_scope(cur, scope)
                await cur.execute(
                    f"SELECT {_LEARNER_COLUMNS} FROM lms.learner_profiles WHERE id = %(id)s",
                    {"id": learner_id},
                )
                row = await cur.fetchone()
                if row is None:
                    return None
                profile = _row_to_learner_profile(row)
                links = await self._fetch_links_with_checks(
                    cur,
                    "learner_profile_id = %(lid)s",
                    {"lid": learner_id},
                    include_checks=True,
                )
                consents = await self._fetch_consents_with_events(
                    cur,
                    "c.learner_profile_id = %(lid)s",
                    {"lid": learner_id},
                )
                return LearnerProfileDetail(
                    profile=profile,
                    relationships=links,
                    consents=consents,
                )

    async def create_learner_profile(
        self,
        scope: PortalTxScope,
        data: CreateLearnerProfileInput,
    ) -> LearnerProfile:
        with _unavailable_as_people_error():
            try:
                async with (
                    self._connect() as conn,
                    conn.transaction(),
                    conn.cursor(row_factory=dict_row) as cur,
                ):
                    await _set_tx_scope(cur, scope)
                    fingerprint: str | None = None
                    if data.idempotency_key is not None:
                        fingerprint = _fingerprint_mutation(
                            "create_learner_profile",
                            {
                                "first_name": data.first_name.strip(),
                                "last_name": data.last_name.strip(),
                                "preferred_name": (
                                    data.preferred_name.strip() if data.preferred_name else None
                                ),
                                "date_of_birth": data.date_of_birth,
                                "gender": data.gender.value if data.gender is not None else None,
                                "emergency_contact_notes": (
                                    data.emergency_contact_notes.strip()
                                    if data.emergency_contact_notes
                                    else None
                                ),
                                "support_needs_notes": (
                                    data.support_needs_notes.strip()
                                    if data.support_needs_notes
                                    else None
                                ),
                            },
                        )
                        existing_id = await self._check_mutation_receipt(
                            cur,
                            idempotency_key=data.idempotency_key,
                            account_id=scope.account_id,
                            action="create_learner_profile",
                            fingerprint=fingerprint,
                        )
                        if existing_id is not None:
                            await cur.execute(
                                f"SELECT {_LEARNER_COLUMNS} "
                                "FROM lms.learner_profiles WHERE id = %(id)s",
                                {"id": existing_id},
                            )
                            r = await cur.fetchone()
                            if r is not None:
                                return _row_to_learner_profile(r)

                    await cur.execute(
                        "INSERT INTO lms.learner_profiles ("
                        "first_name, last_name, preferred_name, date_of_birth, gender, "
                        "emergency_contact_notes, support_needs_notes"
                        ") VALUES ("
                        "%(first_name)s, %(last_name)s, %(preferred_name)s, %(date_of_birth)s, "
                        "%(gender)s, %(emergency_contact_notes)s, %(support_needs_notes)s"
                        f") RETURNING {_LEARNER_COLUMNS}",
                        {
                            "first_name": data.first_name.strip(),
                            "last_name": data.last_name.strip(),
                            "preferred_name": (
                                data.preferred_name.strip() if data.preferred_name else None
                            ),
                            "date_of_birth": data.date_of_birth,
                            "gender": data.gender.value if data.gender is not None else None,
                            "emergency_contact_notes": (
                                data.emergency_contact_notes.strip()
                                if data.emergency_contact_notes
                                else None
                            ),
                            "support_needs_notes": (
                                data.support_needs_notes.strip()
                                if data.support_needs_notes
                                else None
                            ),
                        },
                    )
                    row = await cur.fetchone()
                    assert row is not None
                    profile = _row_to_learner_profile(row)

                    await cur.execute(
                        "INSERT INTO lms.identity_audit_events ("
                        "event_type, actor_account_id, target_account_id, request_id, detail"
                        ") VALUES ("
                        "'account_status_changed'::lms.identity_audit_event_type, "
                        "%(actor_id)s, NULL, %(request_id)s, %(detail)s"
                        ")",
                        {
                            "actor_id": scope.account_id,
                            "request_id": scope.request_id,
                            "detail": Jsonb(
                                {
                                    "action": "learner_profile_created",
                                    "learner_profile_id": str(profile.id),
                                }
                            ),
                        },
                    )
                    if data.idempotency_key is not None and fingerprint is not None:
                        await self._record_mutation_receipt(
                            cur,
                            idempotency_key=data.idempotency_key,
                            account_id=scope.account_id,
                            action="create_learner_profile",
                            fingerprint=fingerprint,
                            resource_id=profile.id,
                            payload={"learner_profile_id": str(profile.id)},
                        )
                    return profile
            except psycopg.Error as err:
                raise _translate_pg_error(err) from err

    async def update_learner_profile(
        self,
        scope: PortalTxScope,
        data: UpdateLearnerProfileInput,
    ) -> LearnerProfile:
        assignments: list[str] = []
        params: dict[str, Any] = {"id": data.learner_id}
        changed_fields: list[str] = []

        if data.first_name is not None:
            assignments.append("first_name = %(first_name)s")
            params["first_name"] = data.first_name.strip()
            changed_fields.append("first_name")
        if data.last_name is not None:
            assignments.append("last_name = %(last_name)s")
            params["last_name"] = data.last_name.strip()
            changed_fields.append("last_name")
        if data.clear_preferred_name:
            assignments.append("preferred_name = NULL")
            changed_fields.append("preferred_name")
        elif data.preferred_name is not None:
            assignments.append("preferred_name = %(preferred_name)s")
            params["preferred_name"] = data.preferred_name.strip()
            changed_fields.append("preferred_name")
        if data.clear_gender:
            assignments.append("gender = NULL")
            changed_fields.append("gender")
        elif data.gender is not None:
            assignments.append("gender = %(gender)s")
            params["gender"] = data.gender.value
            changed_fields.append("gender")
        if data.clear_emergency_contact_notes:
            assignments.append("emergency_contact_notes = NULL")
            changed_fields.append("emergency_contact_notes")
        elif data.emergency_contact_notes is not None:
            assignments.append("emergency_contact_notes = %(emergency_contact_notes)s")
            params["emergency_contact_notes"] = data.emergency_contact_notes.strip()
            changed_fields.append("emergency_contact_notes")
        if data.clear_support_needs_notes:
            assignments.append("support_needs_notes = NULL")
            changed_fields.append("support_needs_notes")
        elif data.support_needs_notes is not None:
            assignments.append("support_needs_notes = %(support_needs_notes)s")
            params["support_needs_notes"] = data.support_needs_notes.strip()
            changed_fields.append("support_needs_notes")

        set_sql = ", ".join(assignments)
        with _unavailable_as_people_error():
            try:
                async with (
                    self._connect() as conn,
                    conn.transaction(),
                    conn.cursor(row_factory=dict_row) as cur,
                ):
                    await _set_tx_scope(cur, scope)
                    if data.expected_updated_at is not None:
                        await cur.execute(
                            "SELECT updated_at FROM lms.learner_profiles "
                            "WHERE id = %(id)s FOR UPDATE",
                            {"id": data.learner_id},
                        )
                        existing = await cur.fetchone()
                        if existing is None:
                            raise LearnerNotFoundError(str(data.learner_id))
                        if existing["updated_at"] != data.expected_updated_at:
                            raise FamilyConflictError(
                                f"Learner profile was modified concurrently: "
                                f"expected updated_at '{data.expected_updated_at.isoformat()}', "
                                f"found '{existing['updated_at'].isoformat()}'."
                            )

                    await cur.execute(
                        f"UPDATE lms.learner_profiles SET {set_sql} "
                        f"WHERE id = %(id)s RETURNING {_LEARNER_COLUMNS}",
                        params,
                    )
                    row = await cur.fetchone()
                    if row is None:
                        raise LearnerNotFoundError(str(data.learner_id))
                    profile = _row_to_learner_profile(row)

                    await cur.execute(
                        "INSERT INTO lms.identity_audit_events ("
                        "event_type, actor_account_id, target_account_id, request_id, detail"
                        ") VALUES ("
                        "'account_status_changed'::lms.identity_audit_event_type, "
                        "%(actor_id)s, %(target_id)s, %(request_id)s, %(detail)s"
                        ")",
                        {
                            "actor_id": scope.account_id,
                            "target_id": profile.account_id,
                            "request_id": scope.request_id,
                            "detail": Jsonb(
                                {
                                    "action": "learner_profile_updated",
                                    "learner_profile_id": str(profile.id),
                                    "changed_fields": changed_fields,
                                    "audit_notes": data.audit_notes.strip(),
                                }
                            ),
                        },
                    )
                    return profile
            except psycopg.Error as err:
                raise _translate_pg_error(err, not_found_target=str(data.learner_id)) from err

    async def attach_account_to_learner(
        self,
        scope: PortalTxScope,
        *,
        learner_id: uuid.UUID,
        account_id: uuid.UUID,
        assignment_notes: str,
    ) -> LearnerProfile:
        with _unavailable_as_people_error():
            try:
                async with (
                    self._connect() as conn,
                    conn.transaction(),
                    conn.cursor(row_factory=dict_row) as cur,
                ):
                    await _set_tx_scope(cur, scope)
                    await cur.execute(
                        "SELECT lms.attach_account_to_learner_profile("
                        "%(learner_id)s, %(account_id)s, %(notes)s"
                        ")",
                        {
                            "learner_id": learner_id,
                            "account_id": account_id,
                            "notes": assignment_notes,
                        },
                    )
                    await cur.execute(
                        f"SELECT {_LEARNER_COLUMNS} FROM lms.learner_profiles WHERE id = %(id)s",
                        {"id": learner_id},
                    )
                    row = await cur.fetchone()
                    if row is None:
                        raise LearnerNotFoundError(str(learner_id))
                    return _row_to_learner_profile(row)
            except psycopg.Error as err:
                raise _translate_pg_error(err, not_found_target=str(learner_id)) from err

    async def create_pending_guardian_learner_link(
        self,
        scope: PortalTxScope,
        data: CreatePendingLinkInput,
    ) -> GuardianLearnerLink:
        with _unavailable_as_people_error():
            try:
                async with (
                    self._connect() as conn,
                    conn.transaction(),
                    conn.cursor(row_factory=dict_row) as cur,
                ):
                    await _set_tx_scope(cur, scope)
                    fingerprint: str | None = None
                    if data.idempotency_key is not None:
                        fingerprint = _fingerprint_mutation(
                            "create_pending_guardian_learner_link",
                            {
                                "guardian_profile_id": str(data.guardian_profile_id),
                                "learner_profile_id": str(data.learner_profile_id),
                                "relationship": data.relationship.value,
                                "authority_scope": data.authority_scope.value,
                                "is_primary_contact": data.is_primary_contact,
                                "notes": data.notes.strip() if data.notes else None,
                            },
                        )
                        existing_id = await self._check_mutation_receipt(
                            cur,
                            idempotency_key=data.idempotency_key,
                            account_id=scope.account_id,
                            action="create_pending_guardian_learner_link",
                            fingerprint=fingerprint,
                        )
                        if existing_id is not None:
                            links = await self._fetch_links_with_checks(
                                cur,
                                "id = %(id)s",
                                {"id": existing_id},
                                include_checks=True,
                            )
                            if links:
                                return links[0]

                    await cur.execute(
                        "SELECT id FROM lms.guardian_profiles WHERE id = %(gid)s",
                        {"gid": data.guardian_profile_id},
                    )
                    if await cur.fetchone() is None:
                        raise GuardianNotFoundError(str(data.guardian_profile_id))

                    await cur.execute(
                        "SELECT id FROM lms.learner_profiles WHERE id = %(lid)s",
                        {"lid": data.learner_profile_id},
                    )
                    if await cur.fetchone() is None:
                        raise LearnerNotFoundError(str(data.learner_profile_id))

                    await cur.execute(
                        "INSERT INTO lms.guardian_learner_links ("
                        "guardian_profile_id, learner_profile_id, relationship, authority_scope, "
                        "status, is_primary_contact, can_pickup, can_authorize_medical, "
                        "can_access_records, notes"
                        ") VALUES ("
                        "%(guardian_profile_id)s, %(learner_profile_id)s, "
                        "%(relationship)s::lms.guardian_relationship, "
                        "%(authority_scope)s::lms.guardian_authority_scope, "
                        "'pending_verification'::lms.guardian_authority_status, "
                        "%(is_primary_contact)s, false, false, false, %(notes)s"
                        f") RETURNING {_LINK_COLUMNS}",
                        {
                            "guardian_profile_id": data.guardian_profile_id,
                            "learner_profile_id": data.learner_profile_id,
                            "relationship": data.relationship.value,
                            "authority_scope": data.authority_scope.value,
                            "is_primary_contact": data.is_primary_contact,
                            "notes": data.notes.strip() if data.notes else None,
                        },
                    )
                    row = await cur.fetchone()
                    assert row is not None
                    link = _row_to_guardian_learner_link(row)
                    if data.idempotency_key is not None and fingerprint is not None:
                        await self._record_mutation_receipt(
                            cur,
                            idempotency_key=data.idempotency_key,
                            account_id=scope.account_id,
                            action="create_pending_guardian_learner_link",
                            fingerprint=fingerprint,
                            resource_id=link.id,
                            payload={"link_id": str(link.id)},
                        )
                    return link
            except psycopg.Error as err:
                raise _translate_pg_error(err) from err

    async def record_guardian_authority_decision(
        self,
        scope: PortalTxScope,
        data: RecordAuthorityDecisionInput,
    ) -> tuple[GuardianLearnerLink, GuardianAuthorityCheck]:
        with _unavailable_as_people_error():
            try:
                async with (
                    self._connect() as conn,
                    conn.transaction(),
                    conn.cursor(row_factory=dict_row) as cur,
                ):
                    await _set_tx_scope(cur, scope)
                    fingerprint: str | None = None
                    if data.idempotency_key is not None:
                        fingerprint = _fingerprint_mutation(
                            "record_guardian_authority_decision",
                            {
                                "link_id": str(data.link_id),
                                "decision": data.decision.value,
                                "verification_method": data.verification_method.strip(),
                                "evidence_summary": data.evidence_summary.strip(),
                                "expected_status": (
                                    data.expected_status.value if data.expected_status else None
                                ),
                                "authority_scope": (
                                    data.authority_scope.value if data.authority_scope else None
                                ),
                                "can_access_records": data.can_access_records,
                                "can_pickup": data.can_pickup,
                                "can_authorize_medical": data.can_authorize_medical,
                                "expires_at": data.expires_at,
                                "adult_authorization_evidence": (
                                    data.adult_authorization_evidence.strip()
                                    if data.adult_authorization_evidence
                                    else None
                                ),
                                "metadata": data.metadata,
                                "learner_date_of_birth": data.learner_date_of_birth,
                            },
                        )
                        existing_id = await self._check_mutation_receipt(
                            cur,
                            idempotency_key=data.idempotency_key,
                            account_id=scope.account_id,
                            action="record_guardian_authority_decision",
                            fingerprint=fingerprint,
                        )
                        if existing_id is not None:
                            links = await self._fetch_links_with_checks(
                                cur,
                                "id = %(id)s",
                                {"id": data.link_id},
                                include_checks=True,
                            )
                            if links and links[0].authority_checks:
                                return links[0], links[0].authority_checks[-1]

                    await cur.execute(
                        "SELECT status FROM lms.guardian_learner_links "
                        "WHERE id = %(id)s FOR UPDATE",
                        {"id": data.link_id},
                    )
                    existing_link = await cur.fetchone()
                    if existing_link is None:
                        raise GuardianLearnerLinkNotFoundError(str(data.link_id))
                    if (
                        data.expected_status is not None
                        and existing_link["status"] != data.expected_status.value
                    ):
                        raise FamilyConflictError(
                            "Guardian authority status changed concurrently: "
                            f"expected '{data.expected_status.value}', "
                            f"found '{existing_link['status']}'."
                        )

                    await cur.execute(
                        "SELECT lms.record_guardian_authority_decision("
                        "p_link_id := %(link_id)s, "
                        "p_decision := %(decision)s::lms.authority_check_decision, "
                        "p_verification_method := %(verification_method)s, "
                        "p_evidence_summary := %(evidence_summary)s, "
                        "p_authority_scope := %(authority_scope)s::lms.guardian_authority_scope, "
                        "p_can_access_records := %(can_access_records)s, "
                        "p_can_pickup := %(can_pickup)s, "
                        "p_can_authorize_medical := %(can_authorize_medical)s, "
                        "p_expires_at := %(expires_at)s, "
                        "p_adult_authorization_evidence := %(adult_authorization_evidence)s, "
                        "p_metadata := %(metadata)s, "
                        "p_learner_date_of_birth := %(learner_date_of_birth)s"
                        ") AS check_id",
                        {
                            "link_id": data.link_id,
                            "decision": data.decision.value,
                            "verification_method": data.verification_method.strip(),
                            "evidence_summary": data.evidence_summary.strip(),
                            "authority_scope": (
                                data.authority_scope.value
                                if data.authority_scope is not None
                                else None
                            ),
                            "can_access_records": data.can_access_records,
                            "can_pickup": data.can_pickup,
                            "can_authorize_medical": data.can_authorize_medical,
                            "expires_at": data.expires_at,
                            "adult_authorization_evidence": (
                                data.adult_authorization_evidence.strip()
                                if data.adult_authorization_evidence
                                else None
                            ),
                            "metadata": (
                                Jsonb(data.metadata) if data.metadata is not None else None
                            ),
                            "learner_date_of_birth": data.learner_date_of_birth,
                        },
                    )
                    res = await cur.fetchone()
                    assert res is not None
                    check_id = res["check_id"]

                    await cur.execute(
                        f"SELECT {_CHECK_COLUMNS} FROM lms.guardian_authority_checks "
                        "WHERE id = %(id)s",
                        {"id": check_id},
                    )
                    check_row = await cur.fetchone()
                    assert check_row is not None
                    latest_check = _row_to_authority_check(check_row)

                    links = await self._fetch_links_with_checks(
                        cur,
                        "id = %(link_id)s",
                        {"link_id": data.link_id},
                        include_checks=True,
                    )
                    if not links:
                        raise GuardianLearnerLinkNotFoundError(str(data.link_id))

                    if data.idempotency_key is not None and fingerprint is not None:
                        await self._record_mutation_receipt(
                            cur,
                            idempotency_key=data.idempotency_key,
                            account_id=scope.account_id,
                            action="record_guardian_authority_decision",
                            fingerprint=fingerprint,
                            resource_id=data.link_id,
                            payload={"link_id": str(data.link_id), "decision": data.decision.value},
                        )
                    return links[0], latest_check
            except psycopg.Error as err:
                raise _translate_pg_error(err, not_found_target=str(data.link_id)) from err

    async def match_application_to_profiles(
        self,
        scope: PortalTxScope,
        *,
        application_id: uuid.UUID,
        guardian_profile_id: uuid.UUID,
        learner_profile_id: uuid.UUID,
        matching_notes: str,
    ) -> ApplicationProfileMatch:
        with _unavailable_as_people_error():
            try:
                async with (
                    self._connect() as conn,
                    conn.transaction(),
                    conn.cursor(row_factory=dict_row) as cur,
                ):
                    await _set_tx_scope(cur, scope)
                    await cur.execute(
                        "SELECT application_id, guardian_profile_id, "
                        "learner_profile_id, admitted_at "
                        "FROM lms.link_application_to_profiles("
                        "%(app_id)s, %(guardian_id)s, %(learner_id)s, %(notes)s"
                        ")",
                        {
                            "app_id": application_id,
                            "guardian_id": guardian_profile_id,
                            "learner_id": learner_profile_id,
                            "notes": matching_notes,
                        },
                    )
                    row = await cur.fetchone()
                    if row is None:
                        raise ApplicationNotFoundError(str(application_id))
                    return ApplicationProfileMatch(
                        application_id=row["application_id"],
                        guardian_profile_id=row["guardian_profile_id"],
                        learner_profile_id=row["learner_profile_id"],
                        admitted_at=row["admitted_at"],
                    )
            except psycopg.Error as err:
                raise _translate_pg_error(err, not_found_target=str(application_id)) from err

    async def record_application_review_decision(
        self,
        scope: PortalTxScope,
        *,
        application_id: uuid.UUID,
        decision: str,
        expected_status: str,
        decision_notes: str,
    ) -> ApplicationReviewDecision:
        with _unavailable_as_people_error():
            try:
                async with (
                    self._connect() as conn,
                    conn.transaction(),
                    conn.cursor(row_factory=dict_row) as cur,
                ):
                    await _set_tx_scope(cur, scope)
                    await cur.execute(
                        "SELECT application_id, status::text AS status, admitted_at "
                        "FROM lms.record_application_review_decision("
                        "%(app_id)s, %(decision)s::lms.application_status, "
                        "%(expected)s::lms.application_status, %(notes)s"
                        ")",
                        {
                            "app_id": application_id,
                            "decision": decision,
                            "expected": expected_status,
                            "notes": decision_notes,
                        },
                    )
                    row = await cur.fetchone()
                    if row is None:
                        raise ApplicationNotFoundError(str(application_id))
                    return ApplicationReviewDecision(
                        application_id=row["application_id"],
                        status=row["status"],
                        admitted_at=row["admitted_at"],
                    )
            except psycopg.Error as err:
                raise _translate_pg_error(err, not_found_target=str(application_id)) from err

    async def list_admin_consents(
        self,
        scope: PortalTxScope,
        *,
        guardian_profile_id: uuid.UUID | None = None,
        learner_profile_id: uuid.UUID | None = None,
        application_id: uuid.UUID | None = None,
        purpose_code: str | None = None,
        status: ConsentDecisionStatus | None = None,
        page: int = 1,
        page_size: int = 20,
    ) -> tuple[list[GuardianConsent], int]:
        clauses: list[str] = ["TRUE"]
        params: dict[str, Any] = {
            "limit": page_size,
            "offset": (page - 1) * page_size,
        }
        if guardian_profile_id is not None:
            clauses.append("c.guardian_profile_id = %(guardian_profile_id)s")
            params["guardian_profile_id"] = guardian_profile_id
        if learner_profile_id is not None:
            clauses.append("c.learner_profile_id = %(learner_profile_id)s")
            params["learner_profile_id"] = learner_profile_id
        if application_id is not None:
            clauses.append("c.application_id = %(application_id)s")
            params["application_id"] = application_id
        if purpose_code is not None:
            clauses.append("p.code = %(purpose_code)s")
            params["purpose_code"] = purpose_code
        if status is not None:
            clauses.append("c.status = %(status)s::lms.consent_decision_status")
            params["status"] = status.value

        where_sql = " AND ".join(clauses)
        with _unavailable_as_people_error():
            async with (
                self._connect() as conn,
                conn.transaction(),
                conn.cursor(row_factory=dict_row) as cur,
            ):
                await _set_tx_scope(cur, scope)
                await cur.execute(
                    "SELECT count(*) AS total "
                    "FROM lms.guardian_consents c "
                    "JOIN lms.consent_purposes p ON p.id = c.purpose_id "
                    f"WHERE {where_sql}",
                    params,
                )
                total_row = await cur.fetchone()
                total = int(total_row["total"]) if total_row else 0

                await cur.execute(
                    "SELECT c.id "
                    "FROM lms.guardian_consents c "
                    "JOIN lms.consent_purposes p ON p.id = c.purpose_id "
                    f"WHERE {where_sql} "
                    "ORDER BY c.decided_at DESC, c.created_at DESC, c.id DESC "
                    "LIMIT %(limit)s OFFSET %(offset)s",
                    params,
                )
                id_rows = await cur.fetchall()
                if not id_rows:
                    return [], total

                page_ids = [r["id"] for r in id_rows]
                consents = await self._fetch_consents_with_events(
                    cur,
                    "c.id = ANY(%(page_ids)s)",
                    {"page_ids": page_ids},
                )
                return list(consents), total

    async def list_admin_document_acceptances(
        self,
        scope: PortalTxScope,
        *,
        guardian_profile_id: uuid.UUID | None = None,
        account_id: uuid.UUID | None = None,
        application_id: uuid.UUID | None = None,
        document_version_id: uuid.UUID | None = None,
        page: int = 1,
        page_size: int = 20,
    ) -> tuple[list[DocumentAcceptance], int]:
        clauses: list[str] = ["TRUE"]
        params: dict[str, Any] = {
            "limit": page_size,
            "offset": (page - 1) * page_size,
        }
        if guardian_profile_id is not None:
            clauses.append("a.guardian_profile_id = %(guardian_profile_id)s")
            params["guardian_profile_id"] = guardian_profile_id
        if account_id is not None:
            clauses.append("a.account_id = %(account_id)s")
            params["account_id"] = account_id
        if application_id is not None:
            clauses.append("a.application_id = %(application_id)s")
            params["application_id"] = application_id
        if document_version_id is not None:
            clauses.append("a.document_version_id = %(document_version_id)s")
            params["document_version_id"] = document_version_id

        where_sql = " AND ".join(clauses)
        with _unavailable_as_people_error():
            async with (
                self._connect() as conn,
                conn.transaction(),
                conn.cursor(row_factory=dict_row) as cur,
            ):
                await _set_tx_scope(cur, scope)
                await cur.execute(
                    f"SELECT count(*) AS total FROM lms.document_acceptances a WHERE {where_sql}",
                    params,
                )
                total_row = await cur.fetchone()
                total = int(total_row["total"]) if total_row else 0

                await cur.execute(
                    "SELECT a.id, a.document_version_id, d.slug AS document_slug, "
                    "d.document_type, d.title AS document_title, v.version_number, "
                    "v.content_sha256, a.application_id, a.account_id, a.guardian_profile_id, "
                    "a.accepted_at, a.signer_name, a.signer_email, a.acceptance_context, "
                    "a.created_at "
                    "FROM lms.document_acceptances a "
                    "LEFT JOIN lms.legal_document_versions v ON v.id = a.document_version_id "
                    "LEFT JOIN lms.legal_documents d ON d.id = v.document_id "
                    f"WHERE {where_sql} "
                    "ORDER BY a.accepted_at DESC, a.created_at DESC, a.id DESC "
                    "LIMIT %(limit)s OFFSET %(offset)s",
                    params,
                )
                items = [_row_to_document_acceptance(r) for r in await cur.fetchall()]
                return items, total

    async def get_portal_family_context(
        self,
        scope: PortalTxScope,
    ) -> PortalFamilyContext:
        with _unavailable_as_people_error():
            async with (
                self._connect() as conn,
                conn.transaction(),
                conn.cursor(row_factory=dict_row) as cur,
            ):
                await _set_tx_scope(cur, scope)
                await cur.execute(
                    f"SELECT {_GUARDIAN_COLUMNS} FROM lms.guardian_profiles "
                    "WHERE account_id = %(account_id)s LIMIT 1",
                    {"account_id": scope.account_id},
                )
                g_row = await cur.fetchone()
                guardian_profile = _row_to_guardian_profile(g_row) if g_row is not None else None

                await cur.execute(
                    f"SELECT {_LEARNER_COLUMNS} FROM lms.learner_profiles "
                    "WHERE account_id = %(account_id)s LIMIT 1",
                    {"account_id": scope.account_id},
                )
                l_row = await cur.fetchone()
                own_learner_profile = _row_to_learner_profile(l_row) if l_row is not None else None

                link_clauses: list[str] = []
                link_params: dict[str, Any] = {}
                if guardian_profile is not None:
                    link_clauses.append("guardian_profile_id = %(gid)s")
                    link_params["gid"] = guardian_profile.id
                if own_learner_profile is not None:
                    link_clauses.append("learner_profile_id = %(lid)s")
                    link_params["lid"] = own_learner_profile.id

                relationships: tuple[GuardianLearnerLink, ...] = ()
                if link_clauses:
                    relationships = await self._fetch_links_with_checks(
                        cur,
                        "(" + " OR ".join(link_clauses) + ")",
                        link_params,
                        include_checks=False,
                    )

                await cur.execute(
                    f"SELECT {_LEARNER_COLUMNS} FROM lms.learner_profiles "
                    "WHERE account_id = %(account_id)s "
                    "OR lms.has_verified_guardian_authority(id) "
                    "ORDER BY created_at ASC",
                    {"account_id": scope.account_id},
                )
                authorized_learners = tuple(
                    _row_to_learner_profile(r) for r in await cur.fetchall()
                )

                return PortalFamilyContext(
                    guardian_profile=guardian_profile,
                    own_learner_profile=own_learner_profile,
                    relationships=relationships,
                    authorized_learners=authorized_learners,
                )

    async def get_authorized_learner_detail(
        self,
        scope: PortalTxScope,
        learner_id: uuid.UUID,
    ) -> LearnerProfileDetail | None:
        with _unavailable_as_people_error():
            async with (
                self._connect() as conn,
                conn.transaction(),
                conn.cursor(row_factory=dict_row) as cur,
            ):
                await _set_tx_scope(cur, scope)
                await cur.execute(
                    f"SELECT {_LEARNER_COLUMNS} FROM lms.learner_profiles "
                    "WHERE id = %(id)s "
                    "AND (account_id = %(account_id)s OR lms.has_verified_guardian_authority(id))",
                    {"id": learner_id, "account_id": scope.account_id},
                )
                row = await cur.fetchone()
                if row is None:
                    return None
                profile = _row_to_learner_profile(row)
                links = await self._fetch_links_with_checks(
                    cur,
                    "learner_profile_id = %(lid)s",
                    {"lid": learner_id},
                    include_checks=False,
                )
                consents = await self._fetch_consents_with_events(
                    cur,
                    "c.learner_profile_id = %(lid)s",
                    {"lid": learner_id},
                )
                return LearnerProfileDetail(
                    profile=profile,
                    relationships=links,
                    consents=consents,
                )

    async def get_portal_consent_history(
        self,
        scope: PortalTxScope,
    ) -> PortalConsentHistory:
        with _unavailable_as_people_error():
            async with (
                self._connect() as conn,
                conn.transaction(),
                conn.cursor(row_factory=dict_row) as cur,
            ):
                await _set_tx_scope(cur, scope)
                acceptances = await self._fetch_acceptances(
                    cur,
                    "(a.account_id = lms.current_active_account_id() "
                    "OR a.guardian_profile_id = lms.current_guardian_profile_id())",
                    {},
                    limit=100,
                )
                consents = await self._fetch_consents_with_events(
                    cur,
                    "(c.guardian_profile_id = lms.current_guardian_profile_id() "
                    "OR (c.learner_profile_id IS NOT NULL "
                    "AND c.learner_profile_id = lms.current_learner_profile_id()))",
                    {},
                    limit=100,
                )
                return PortalConsentHistory(
                    document_acceptances=acceptances,
                    consents=consents,
                )

    async def get_authorized_document_version(
        self,
        scope: PortalTxScope,
        version_id: uuid.UUID,
    ) -> tuple[LegalDocument, LegalDocumentVersion] | None:
        with _unavailable_as_people_error():
            async with (
                self._connect() as conn,
                conn.transaction(),
                conn.cursor(row_factory=dict_row) as cur,
            ):
                await _set_tx_scope(cur, scope)
                await cur.execute(
                    f"SELECT {_DOC_VERSION_COLUMNS} FROM lms.legal_document_versions v "
                    "WHERE v.id = %(id)s "
                    "AND v.published_at IS NOT NULL "
                    "AND ("
                    "  (v.is_active = true "
                    "   AND (v.effective_from IS NULL OR now() >= v.effective_from) "
                    "   AND (v.effective_to IS NULL OR now() < v.effective_to)) "
                    "  OR EXISTS ("
                    "    SELECT 1 FROM lms.document_acceptances a "
                    "    WHERE a.document_version_id = v.id "
                    "      AND (a.account_id = lms.current_active_account_id() "
                    "           OR a.guardian_profile_id = lms.current_guardian_profile_id())"
                    "  ) "
                    "  OR EXISTS ("
                    "    SELECT 1 FROM lms.guardian_consents c "
                    "    WHERE c.document_version_id = v.id "
                    "      AND (c.guardian_profile_id = lms.current_guardian_profile_id() "
                    "           OR (c.learner_profile_id IS NOT NULL "
                    "               AND c.learner_profile_id = lms.current_learner_profile_id()))"
                    "  )"
                    ")",
                    {"id": version_id},
                )
                v_row = await cur.fetchone()
                if v_row is None:
                    return None
                version = _row_to_legal_document_version(v_row)

                await cur.execute(
                    f"SELECT {_DOC_COLUMNS} FROM lms.legal_documents WHERE id = %(id)s",
                    {"id": version.document_id},
                )
                d_row = await cur.fetchone()
                if d_row is None:
                    return None
                return _row_to_legal_document(d_row), version

    async def record_portal_document_acceptance(
        self,
        scope: PortalTxScope,
        data: RecordPortalDocumentAcceptanceInput,
    ) -> DocumentAcceptance:
        with _unavailable_as_people_error():
            try:
                async with (
                    self._connect() as conn,
                    conn.transaction(),
                    conn.cursor(row_factory=dict_row) as cur,
                ):
                    await _set_tx_scope(cur, scope)
                    fingerprint: str | None = None
                    if data.idempotency_key is not None:
                        fingerprint = _fingerprint_mutation(
                            "record_portal_document_acceptance",
                            {
                                "document_version_id": str(data.document_version_id),
                                "document_slug": (
                                    data.document_slug.strip().lower()
                                    if data.document_slug
                                    else None
                                ),
                                "signer_name": data.signer_name.strip()
                                if data.signer_name
                                else None,
                                "acceptance_context": data.acceptance_context,
                            },
                        )
                        existing_id = await self._check_mutation_receipt(
                            cur,
                            idempotency_key=data.idempotency_key,
                            account_id=scope.account_id,
                            action="record_portal_document_acceptance",
                            fingerprint=fingerprint,
                        )
                        if existing_id is not None:
                            acceptances = await self._fetch_acceptances(
                                cur,
                                "a.id = %(id)s",
                                {"id": existing_id},
                            )
                            if acceptances:
                                return acceptances[0]

                    if data.document_slug:
                        slug = data.document_slug.strip().lower()
                        await cur.execute(
                            "SELECT id, slug, is_required FROM lms.legal_documents "
                            "WHERE slug = %(slug)s",
                            {"slug": slug},
                        )
                        doc_row = await cur.fetchone()
                        if doc_row is None:
                            raise LegalDocumentNotFoundError(slug)

                        await cur.execute(
                            "SELECT id FROM lms.legal_document_versions "
                            "WHERE document_id = %(doc_id)s "
                            "AND is_active = true AND published_at IS NOT NULL "
                            "AND (effective_from IS NULL OR now() >= effective_from) "
                            "AND (effective_to IS NULL OR now() < effective_to) "
                            "LIMIT 1",
                            {"doc_id": doc_row["id"]},
                        )
                        if await cur.fetchone() is None:
                            raise DocumentVersionUnavailableError(
                                slug, is_required=bool(doc_row["is_required"])
                            )

                    await cur.execute(
                        "SELECT v.id, v.document_id, d.slug, d.is_required, "
                        "v.is_active, v.published_at, v.effective_from, v.effective_to "
                        "FROM lms.legal_document_versions v "
                        "JOIN lms.legal_documents d ON d.id = v.document_id "
                        "WHERE v.id = %(version_id)s "
                        "AND v.is_active = true AND v.published_at IS NOT NULL "
                        "AND (v.effective_from IS NULL OR now() >= v.effective_from) "
                        "AND (v.effective_to IS NULL OR now() < v.effective_to)",
                        {"version_id": data.document_version_id},
                    )
                    ver_row = await cur.fetchone()
                    if ver_row is None:
                        raise FamilyValidationError(
                            f"Document version '{data.document_version_id}' is not an eligible "
                            "active published version."
                        )

                    if data.document_slug and ver_row["slug"] != data.document_slug.strip().lower():
                        raise FamilyValidationError(
                            f"Document version '{data.document_version_id}' does not belong to "
                            f"document '{data.document_slug}'."
                        )

                    await cur.execute("SELECT lms.current_guardian_profile_id() AS gid")
                    gid_row = await cur.fetchone()
                    guardian_profile_id = gid_row["gid"] if gid_row else None

                    signer_name = (
                        data.signer_name.strip()
                        if data.signer_name and data.signer_name.strip()
                        else (scope.account_display_name or scope.account_email)
                    )

                    await cur.execute(
                        "INSERT INTO lms.document_acceptances ("
                        "document_version_id, account_id, guardian_profile_id, "
                        "signer_name, signer_email, signer_ip_hash, signer_user_agent_summary, "
                        "acceptance_context"
                        ") VALUES ("
                        "%(document_version_id)s, %(account_id)s, %(guardian_profile_id)s, "
                        "%(signer_name)s, %(signer_email)s, %(signer_ip_hash)s, "
                        "%(signer_user_agent_summary)s, %(acceptance_context)s"
                        ") RETURNING id",
                        {
                            "document_version_id": data.document_version_id,
                            "account_id": scope.account_id,
                            "guardian_profile_id": guardian_profile_id,
                            "signer_name": signer_name,
                            "signer_email": scope.account_email,
                            "signer_ip_hash": data.signer_ip_hash,
                            "signer_user_agent_summary": data.signer_user_agent_summary,
                            "acceptance_context": (
                                Jsonb(data.acceptance_context)
                                if data.acceptance_context is not None
                                else None
                            ),
                        },
                    )
                    ins_row = await cur.fetchone()
                    assert ins_row is not None
                    acceptances = await self._fetch_acceptances(
                        cur,
                        "a.id = %(id)s",
                        {"id": ins_row["id"]},
                    )
                    assert acceptances
                    if data.idempotency_key is not None and fingerprint is not None:
                        await self._record_mutation_receipt(
                            cur,
                            idempotency_key=data.idempotency_key,
                            account_id=scope.account_id,
                            action="record_portal_document_acceptance",
                            fingerprint=fingerprint,
                            resource_id=acceptances[0].id,
                            payload={"acceptance_id": str(acceptances[0].id)},
                        )
                    return acceptances[0]
            except psycopg.Error as err:
                raise _translate_pg_error(err) from err

    async def record_portal_consent_decision(
        self,
        scope: PortalTxScope,
        data: RecordPortalConsentDecisionInput,
    ) -> GuardianConsent:
        with _unavailable_as_people_error():
            try:
                async with (
                    self._connect() as conn,
                    conn.transaction(),
                    conn.cursor(row_factory=dict_row) as cur,
                ):
                    await _set_tx_scope(cur, scope)
                    fingerprint: str | None = None
                    if data.idempotency_key is not None:
                        fingerprint = _fingerprint_mutation(
                            "record_portal_consent_decision",
                            {
                                "learner_profile_id": str(data.learner_profile_id),
                                "purpose_code": data.purpose_code.strip(),
                                "document_version_id": str(data.document_version_id),
                                "status": data.status.value,
                                "signer_name": data.signer_name.strip()
                                if data.signer_name
                                else None,
                                "audit_metadata": data.audit_metadata,
                            },
                        )
                        existing_id = await self._check_mutation_receipt(
                            cur,
                            idempotency_key=data.idempotency_key,
                            account_id=scope.account_id,
                            action="record_portal_consent_decision",
                            fingerprint=fingerprint,
                        )
                        if existing_id is not None:
                            consents = await self._fetch_consents_with_events(
                                cur,
                                "c.id = %(id)s",
                                {"id": existing_id},
                            )
                            if consents:
                                return consents[0]

                    await cur.execute(
                        "SELECT lms.current_guardian_profile_id() AS gid, "
                        "lms.has_verified_guardian_authority(%(learner_id)s) AS has_auth",
                        {"learner_id": data.learner_profile_id},
                    )
                    auth_row = await cur.fetchone()
                    guardian_profile_id = auth_row["gid"] if auth_row else None
                    has_auth = bool(auth_row["has_auth"]) if auth_row else False
                    if guardian_profile_id is None or not has_auth:
                        raise ForbiddenFamilyOperationError(
                            "You do not have verified guardian authority over this learner."
                        )

                    await cur.execute(
                        "SELECT p.id, p.code, p.document_id, p.is_active, "
                        "d.slug AS document_slug, d.is_required AS document_is_required "
                        "FROM lms.consent_purposes p "
                        "JOIN lms.legal_documents d ON d.id = p.document_id "
                        "WHERE p.code = %(code)s",
                        {"code": data.purpose_code.strip()},
                    )
                    purpose_row = await cur.fetchone()
                    if purpose_row is None:
                        raise FamilyValidationError(
                            f"Consent purpose '{data.purpose_code}' does not exist."
                        )
                    if not purpose_row["is_active"]:
                        raise FamilyValidationError(
                            f"Consent purpose '{data.purpose_code}' is not active."
                        )

                    await cur.execute(
                        "SELECT id FROM lms.legal_document_versions "
                        "WHERE document_id = %(doc_id)s "
                        "AND is_active = true AND published_at IS NOT NULL "
                        "AND (effective_from IS NULL OR now() >= effective_from) "
                        "AND (effective_to IS NULL OR now() < effective_to) "
                        "LIMIT 1",
                        {"doc_id": purpose_row["document_id"]},
                    )
                    if await cur.fetchone() is None:
                        raise DocumentVersionUnavailableError(
                            str(purpose_row["document_slug"]),
                            is_required=bool(purpose_row["document_is_required"]),
                        )

                    await cur.execute(
                        "SELECT id, document_id FROM lms.legal_document_versions "
                        "WHERE id = %(version_id)s "
                        "AND is_active = true AND published_at IS NOT NULL "
                        "AND (effective_from IS NULL OR now() >= effective_from) "
                        "AND (effective_to IS NULL OR now() < effective_to)",
                        {"version_id": data.document_version_id},
                    )
                    ver_row = await cur.fetchone()
                    if ver_row is None:
                        raise FamilyValidationError(
                            f"Document version '{data.document_version_id}' is not an eligible "
                            "active published version."
                        )
                    if ver_row["document_id"] != purpose_row["document_id"]:
                        raise FamilyValidationError(
                            f"Document version '{data.document_version_id}' does not match the "
                            f"legal document covering purpose '{data.purpose_code}'."
                        )

                    signer_name = (
                        data.signer_name.strip()
                        if data.signer_name and data.signer_name.strip()
                        else (scope.account_display_name or scope.account_email)
                    )

                    await cur.execute(
                        "INSERT INTO lms.guardian_consents ("
                        "purpose_id, document_version_id, guardian_profile_id, learner_profile_id, "
                        "status, signer_name, signer_email, signer_ip_hash, "
                        "signer_user_agent_summary, audit_metadata"
                        ") VALUES ("
                        "%(purpose_id)s, %(document_version_id)s, %(guardian_profile_id)s, "
                        "%(learner_profile_id)s, %(status)s::lms.consent_decision_status, "
                        "%(signer_name)s, %(signer_email)s, %(signer_ip_hash)s, "
                        "%(signer_user_agent_summary)s, %(audit_metadata)s"
                        ") RETURNING id",
                        {
                            "purpose_id": purpose_row["id"],
                            "document_version_id": data.document_version_id,
                            "guardian_profile_id": guardian_profile_id,
                            "learner_profile_id": data.learner_profile_id,
                            "status": data.status.value,
                            "signer_name": signer_name,
                            "signer_email": scope.account_email,
                            "signer_ip_hash": data.signer_ip_hash,
                            "signer_user_agent_summary": data.signer_user_agent_summary,
                            "audit_metadata": (
                                Jsonb(data.audit_metadata)
                                if data.audit_metadata is not None
                                else None
                            ),
                        },
                    )
                    ins_row = await cur.fetchone()
                    assert ins_row is not None
                    consents = await self._fetch_consents_with_events(
                        cur,
                        "c.id = %(id)s",
                        {"id": ins_row["id"]},
                    )
                    assert consents
                    if data.idempotency_key is not None and fingerprint is not None:
                        await self._record_mutation_receipt(
                            cur,
                            idempotency_key=data.idempotency_key,
                            account_id=scope.account_id,
                            action="record_portal_consent_decision",
                            fingerprint=fingerprint,
                            resource_id=consents[0].id,
                            payload={
                                "consent_id": str(consents[0].id),
                                "status": consents[0].status.value,
                            },
                        )
                    return consents[0]
            except psycopg.Error as err:
                raise _translate_pg_error(err) from err

    async def withdraw_portal_consent(
        self,
        scope: PortalTxScope,
        *,
        consent_id: uuid.UUID,
        withdrawal_reason: str | None = None,
    ) -> GuardianConsent:
        with _unavailable_as_people_error():
            try:
                async with (
                    self._connect() as conn,
                    conn.transaction(),
                    conn.cursor(row_factory=dict_row) as cur,
                ):
                    await _set_tx_scope(cur, scope)
                    await cur.execute(
                        "SELECT lms.withdraw_guardian_consent(%(consent_id)s, %(reason)s)",
                        {
                            "consent_id": consent_id,
                            "reason": withdrawal_reason,
                        },
                    )
                    consents = await self._fetch_consents_with_events(
                        cur,
                        "c.id = %(id)s",
                        {"id": consent_id},
                    )
                    if not consents:
                        raise ConsentNotFoundError(str(consent_id))
                    return consents[0]
            except psycopg.Error as err:
                raise _translate_pg_error(err, not_found_target=str(consent_id)) from err

    async def list_admin_applications(
        self,
        scope: PortalTxScope,
        *,
        status: str | None = None,
        program_id: uuid.UUID | None = None,
        search: str | None = None,
        page: int = 1,
        page_size: int = 20,
    ) -> tuple[list[AdminApplicationSummary], int]:
        """Query enrolment applications for the admin inbox with pagination and filters."""
        with _unavailable_as_people_error():
            try:
                async with (
                    self._connect() as conn,
                    conn.transaction(),
                    conn.cursor(row_factory=dict_row) as cur,
                ):
                    await _set_tx_scope(cur, scope)
                    where_sql, params = build_application_filter(
                        status=status, program_id=program_id, search=search
                    )
                    count_query = (
                        "SELECT count(*) AS total "
                        f"FROM lms.enrolment_applications a WHERE {where_sql}"
                    )
                    await cur.execute(count_query, params)
                    total_row = await cur.fetchone()
                    total = int(total_row["total"]) if total_row else 0

                    offset = (page - 1) * page_size
                    params["limit"] = page_size
                    params["offset"] = offset

                    query = (
                        "SELECT a.id, a.reference, a.program_id, p.title AS program_title, "
                        "a.guardian_name, a.guardian_email, a.guardian_phone, "
                        "a.guardian_relationship, a.learner_name, a.learner_age_years, "
                        "a.status, a.submitted_at, a.matched_guardian_profile_id, "
                        "a.matched_learner_profile_id "
                        "FROM lms.enrolment_applications a "
                        "JOIN lms.programs p ON p.id = a.program_id "
                        f"WHERE {where_sql} "
                        "ORDER BY a.submitted_at DESC, a.id DESC "
                        "LIMIT %(limit)s OFFSET %(offset)s"
                    )
                    await cur.execute(query, params)
                    rows = await cur.fetchall()
                    items = [
                        AdminApplicationSummary(
                            id=r["id"],
                            reference=r["reference"],
                            program_id=r["program_id"],
                            program_title=r["program_title"],
                            guardian_name=r["guardian_name"],
                            guardian_email=r["guardian_email"],
                            guardian_phone=r["guardian_phone"],
                            guardian_relationship=r["guardian_relationship"],
                            learner_name=r["learner_name"],
                            learner_age_years=r["learner_age_years"],
                            status=r["status"],
                            submitted_at=r["submitted_at"],
                            matched_guardian_profile_id=r["matched_guardian_profile_id"],
                            matched_learner_profile_id=r["matched_learner_profile_id"],
                        )
                        for r in rows
                    ]
                    return items, total
            except psycopg.Error as err:
                raise _translate_pg_error(err) from err

    async def get_admin_application_detail(
        self,
        scope: PortalTxScope,
        application_id: uuid.UUID,
    ) -> AdminApplicationDetail | None:
        """Fetch complete application record with matched profiles, acceptances and consents."""
        with _unavailable_as_people_error():
            try:
                async with (
                    self._connect() as conn,
                    conn.transaction(),
                    conn.cursor(row_factory=dict_row) as cur,
                ):
                    await _set_tx_scope(cur, scope)
                    await cur.execute(
                        "SELECT a.id, a.reference, a.program_id, p.title AS program_title, "
                        "a.guardian_name, a.guardian_email, a.guardian_phone, "
                        "a.guardian_relationship, a.learner_name, a.learner_age_years, "
                        "a.status, a.submitted_at, a.notes, a.declaration_version, "
                        "a.declaration_accepted_at, a.matched_guardian_profile_id, "
                        "a.matched_learner_profile_id, a.reviewed_at, a.admitted_at "
                        "FROM lms.enrolment_applications a "
                        "JOIN lms.programs p ON p.id = a.program_id "
                        "WHERE a.id = %(id)s",
                        {"id": application_id},
                    )
                    row = await cur.fetchone()
                    if not row:
                        return None

                    summary = AdminApplicationSummary(
                        id=row["id"],
                        reference=row["reference"],
                        program_id=row["program_id"],
                        program_title=row["program_title"],
                        guardian_name=row["guardian_name"],
                        guardian_email=row["guardian_email"],
                        guardian_phone=row["guardian_phone"],
                        guardian_relationship=row["guardian_relationship"],
                        learner_name=row["learner_name"],
                        learner_age_years=row["learner_age_years"],
                        status=row["status"],
                        submitted_at=row["submitted_at"],
                        matched_guardian_profile_id=row["matched_guardian_profile_id"],
                        matched_learner_profile_id=row["matched_learner_profile_id"],
                    )

                    matched_g = None
                    if row["matched_guardian_profile_id"]:
                        g_detail = await self.get_guardian_detail(
                            scope, row["matched_guardian_profile_id"]
                        )
                        matched_g = g_detail.profile if g_detail else None

                    matched_l = None
                    if row["matched_learner_profile_id"]:
                        l_detail = await self.get_learner_detail(
                            scope, row["matched_learner_profile_id"]
                        )
                        matched_l = l_detail.profile if l_detail else None

                    acceptances = await self._fetch_acceptances(
                        cur,
                        "a.application_id = %(app_id)s",
                        {"app_id": application_id},
                    )

                    consents = await self._fetch_consents_with_events(
                        cur,
                        "c.application_id = %(app_id)s",
                        {"app_id": application_id},
                    )

                    await cur.execute(
                        "SELECT detail->>'from_status' AS from_status, "
                        "detail->>'to_status' AS to_status, "
                        "detail->>'notes' AS notes, actor_id, occurred_at "
                        "FROM lms.application_audit_events "
                        "WHERE application_id = %(app_id)s "
                        "AND detail->>'action' = 'review_decision' "
                        "ORDER BY occurred_at DESC, id DESC",
                        {"app_id": application_id},
                    )
                    review_history = tuple(
                        ApplicationReviewEvent(
                            from_status=r["from_status"] or "",
                            to_status=r["to_status"] or "",
                            notes=r["notes"] or "",
                            actor_account_id=r["actor_id"],
                            occurred_at=r["occurred_at"],
                        )
                        for r in await cur.fetchall()
                    )

                    return AdminApplicationDetail(
                        summary=summary,
                        notes=row["notes"],
                        declaration_version=row["declaration_version"],
                        declaration_accepted_at=row["declaration_accepted_at"],
                        matched_guardian=matched_g,
                        matched_learner=matched_l,
                        document_acceptances=tuple(acceptances),
                        consents=tuple(consents),
                        reviewed_at=row["reviewed_at"],
                        admitted_at=row["admitted_at"],
                        review_history=review_history,
                    )
            except psycopg.Error as err:
                raise _translate_pg_error(err, not_found_target=str(application_id)) from err

    async def list_admin_programs(
        self,
        scope: PortalTxScope,
        *,
        program_ids: tuple[uuid.UUID, ...] | None = None,
    ) -> list[AdminProgramSummary]:
        """Fetch all programs for admin catalogue, scoped if user has program-specific role."""
        with _unavailable_as_people_error():
            try:
                async with (
                    self._connect() as conn,
                    conn.transaction(),
                    conn.cursor(row_factory=dict_row) as cur,
                ):
                    await _set_tx_scope(cur, scope)
                    where_sql, params = build_programs_filter(program_ids=program_ids)
                    query = (
                        "SELECT p.id, p.title, p.slug, p.pathway, p.status, "
                        "p.min_age_years, p.max_age_years, p.max_enrolments AS capacity, "
                        "p.applications_enabled, p.applications_open_at, p.applications_close_at, "
                        "p.created_at, "
                        "(SELECT count(*) FROM lms.enrolment_applications ea "
                        " WHERE ea.program_id = p.id) AS applications_count, "
                        "(SELECT count(*) FROM lms.enrolment_applications ea "
                        " WHERE ea.program_id = p.id AND ea.status = 'approved')"
                        " AS enrolments_count "
                        "FROM lms.programs p "
                        f"WHERE {where_sql} "
                        "ORDER BY p.display_order ASC, p.created_at DESC"
                    )
                    await cur.execute(query, params)
                    rows = await cur.fetchall()
                    return [
                        AdminProgramSummary(
                            id=r["id"],
                            title=r["title"],
                            slug=r["slug"],
                            pathway=r["pathway"],
                            status=r["status"],
                            min_age_years=r["min_age_years"],
                            max_age_years=r["max_age_years"],
                            capacity=r["capacity"],
                            applications_enabled=r["applications_enabled"],
                            applications_open_at=r["applications_open_at"],
                            applications_close_at=r["applications_close_at"],
                            applications_count=int(r["applications_count"]),
                            enrolments_count=int(r["enrolments_count"]),
                            created_at=r["created_at"],
                        )
                        for r in rows
                    ]
            except psycopg.Error as err:
                raise _translate_pg_error(err) from err

    async def get_admin_metrics(
        self,
        scope: PortalTxScope,
        *,
        program_ids: tuple[uuid.UUID, ...] | None = None,
    ) -> AdminOverviewMetrics:
        """Fetch distinct dashboard metrics for the administrator portal."""
        with _unavailable_as_people_error():
            try:
                async with (
                    self._connect() as conn,
                    conn.transaction(),
                    conn.cursor(row_factory=dict_row) as cur,
                ):
                    await _set_tx_scope(cur, scope)
                    query, app_params = build_metrics_query_and_params(program_ids=program_ids)
                    await cur.execute(query, app_params)
                    counts = await cur.fetchone()
                    recent, _ = await self.list_admin_applications(scope, page=1, page_size=5)
                    return AdminOverviewMetrics(
                        applications_count=int(counts["app_total"]) if counts else 0,
                        submitted_applications_count=int(counts["app_submitted"]) if counts else 0,
                        learner_profiles_count=int(counts["learner_total"]) if counts else 0,
                        guardian_profiles_count=int(counts["guardian_total"]) if counts else 0,
                        enrolments_count=int(counts["enrolments_total"]) if counts else 0,
                        pending_verifications_count=int(counts["pending_links"]) if counts else 0,
                        recent_applications=tuple(recent),
                    )
            except psycopg.Error as err:
                raise _translate_pg_error(err) from err

    async def list_attachable_accounts(
        self,
        scope: PortalTxScope,
        *,
        search: str | None = None,
        page: int = 1,
        page_size: int = 20,
    ) -> tuple[list[AdminAccountSummary], int]:
        """List active LMS accounts eligible for guardian or learner profile attachment."""
        with _unavailable_as_people_error():
            try:
                async with (
                    self._connect() as conn,
                    conn.transaction(),
                    conn.cursor(row_factory=dict_row) as cur,
                ):
                    await _set_tx_scope(cur, scope)
                    conditions = ["a.status = 'active'"]
                    params: dict[str, Any] = {}
                    if search and search.strip():
                        conditions.append("lower(a.email) LIKE %(search)s")
                        params["search"] = f"%{search.strip().lower()}%"

                    where_sql = " AND ".join(conditions)
                    await cur.execute(
                        f"SELECT count(*) AS total FROM lms.accounts a WHERE {where_sql}",
                        params,
                    )
                    c_row = await cur.fetchone()
                    total = int(c_row["total"]) if c_row else 0

                    offset = (page - 1) * page_size
                    params["limit"] = page_size
                    params["offset"] = offset

                    query = (
                        f"SELECT a.id, a.email, a.status, a.created_at "
                        f"FROM lms.accounts a "
                        f"WHERE {where_sql} "
                        f"ORDER BY a.created_at DESC "
                        f"LIMIT %(limit)s OFFSET %(offset)s"
                    )
                    await cur.execute(query, params)
                    rows = await cur.fetchall()
                    items = [
                        AdminAccountSummary(
                            id=r["id"],
                            email=r["email"],
                            status=r["status"],
                            created_at=r["created_at"],
                        )
                        for r in rows
                    ]
                    return items, total
            except psycopg.Error as err:
                raise _translate_pg_error(err) from err
