"""In-memory repository adapters for the programs module.

Useful for unit and integration testing without database dependencies.
"""

from __future__ import annotations

import uuid
from datetime import UTC, datetime
from typing import Any

from app.modules.programs.application.errors import (
    ApplicationsClosedError,
    IdempotencyConflictError,
    InvalidApplicationConsentError,
    RequiredDocumentUnavailableError,
)
from app.modules.programs.application.ports import (
    ApplicationReplayRecord,
    ApplicationRepository,
    ApplicationSubmission,
    ProgramRepository,
    SubmissionConsentDecision,
    SubmissionDocumentAcceptance,
    SubmissionResult,
)
from app.modules.programs.domain.entities import Program
from app.modules.programs.domain.values import (
    ApplicationStatus,
    Pathway,
    ProgramStatus,
)

DEFAULT_DECLARATION_VERSION_ID = uuid.UUID("00000000-0000-4000-8000-00000000d101")


class InMemoryProgramRepository(ProgramRepository):
    """In-memory program repository for fast deterministic testing."""

    def __init__(self, programs: list[Program] | None = None) -> None:
        self._programs: dict[uuid.UUID, Program] = {p.id: p for p in (programs or [])}

    def add(self, program: Program) -> None:
        self._programs[program.id] = program

    async def list_published(
        self,
        *,
        pathway: Pathway | None = None,
        page: int = 1,
        page_size: int = 12,
    ) -> tuple[list[Program], int]:
        matches = [
            p
            for p in self._programs.values()
            if p.status == ProgramStatus.PUBLISHED and (pathway is None or p.pathway == pathway)
        ]
        # Same ordering contract as PostgreSQL: display_order, created_at, then unique id.
        matches.sort(key=lambda p: (p.display_order, p.created_at, p.id))

        total = len(matches)
        start = (page - 1) * page_size
        end = start + page_size
        return matches[start:end], total

    async def get_published_by_id(self, program_id: uuid.UUID) -> Program | None:
        prog = self._programs.get(program_id)
        if prog is not None and prog.status == ProgramStatus.PUBLISHED:
            return prog
        return None

    async def get_by_slug(self, slug: str) -> Program | None:
        for p in self._programs.values():
            if p.slug == slug and p.status == ProgramStatus.PUBLISHED:
                return p
        return None


class InMemoryApplicationRepository(ApplicationRepository):
    """In-memory application repository with audit event tracking."""

    def __init__(
        self,
        fixed_now: datetime | None = None,
        program_repo: InMemoryProgramRepository | None = None,
    ) -> None:
        self._records_by_key: dict[uuid.UUID, ApplicationReplayRecord] = {}
        self._records_by_id: dict[uuid.UUID, ApplicationReplayRecord] = {}
        self._audit_events: list[dict[str, Any]] = []
        self._document_acceptances: list[dict[str, Any]] = []
        self._consent_decisions: list[dict[str, Any]] = []
        self._consent_events: list[dict[str, Any]] = []
        self._published_versions: dict[uuid.UUID, tuple[str, bool]] = {
            DEFAULT_DECLARATION_VERSION_ID: ("learner-enrolment-declaration", True),
        }
        self._required_documents: dict[str, bool] = {
            "learner-enrolment-declaration": True,
            "terms-of-service": True,
            "privacy-notice": True,
            "promotional-photography-consent": False,
            "medical-authorization": False,
        }
        self._purposes: dict[str, tuple[str, bool]] = {
            "app_processing": ("learner-enrolment-declaration", True),
            "learning_feedback": ("learner-enrolment-declaration", True),
            "terms_compliance": ("terms-of-service", True),
            "privacy_acknowledgement": ("privacy-notice", True),
            "photo_publication": ("promotional-photography-consent", False),
            "medical_treatment": ("medical-authorization", False),
        }
        self._fixed_now = fixed_now
        self._program_repo = program_repo

    @property
    def _guardian_consents(self) -> list[dict[str, Any]]:
        return self._consent_decisions

    @property
    def _by_id(self) -> dict[uuid.UUID, ApplicationReplayRecord]:
        return self._records_by_id

    def register_published_document_version(
        self,
        *,
        version_id: uuid.UUID,
        document_slug: str,
        is_required: bool = True,
    ) -> None:
        self._published_versions[version_id] = (document_slug, is_required)

    def register_purpose(
        self,
        *,
        purpose_code: str,
        document_slug: str,
        is_required: bool = False,
    ) -> None:
        self._purposes[purpose_code] = (document_slug, is_required)

    def set_current_time(self, now: datetime) -> None:
        self._fixed_now = now

    async def get_current_time(self) -> datetime:
        return self._fixed_now or datetime.now(UTC)

    async def find_by_idempotency_key(self, key: uuid.UUID) -> ApplicationReplayRecord | None:
        return self._records_by_key.get(key)

    async def insert_application(self, submission: ApplicationSubmission) -> SubmissionResult:
        if submission.idempotency_key in self._records_by_key:
            existing = self._records_by_key[submission.idempotency_key]
            if existing.request_fingerprint == submission.request_fingerprint:
                return SubmissionResult(record=existing, is_new=False)
            raise IdempotencyConflictError()

        now = await self.get_current_time()

        if self._program_repo is not None:
            prog = await self._program_repo.get_published_by_id(submission.program_id)
            if prog is None or not prog.accepts_applications(now):
                raise ApplicationsClosedError(prog.title if prog else "Program")

        self._validate_in_memory_evidence(
            submission.document_acceptances,
            submission.consent_decisions,
        )

        app_id = uuid.uuid4()
        record = ApplicationReplayRecord(
            id=app_id,
            idempotency_key=submission.idempotency_key,
            request_fingerprint=submission.request_fingerprint,
            program_id=submission.program_id,
            status=ApplicationStatus.SUBMITTED,
            submitted_at=now,
            reference=submission.reference,
        )
        self._records_by_key[submission.idempotency_key] = record
        self._records_by_id[app_id] = record
        self._audit_events.append(
            {
                "id": uuid.uuid4(),
                "application_id": app_id,
                "event_type": "submitted",
                "actor_id": None,
                "detail": None,
                "occurred_at": now,
            }
        )
        for acc in submission.document_acceptances:
            self._document_acceptances.append(
                {
                    "id": uuid.uuid4(),
                    "application_id": app_id,
                    "document_version_id": acc.document_version_id,
                    "document_slug": acc.document_slug,
                    "signer_name": submission.guardian_name,
                    "signer_email": submission.guardian_email,
                    "accepted_at": now,
                }
            )
        for dec in submission.consent_decisions:
            cid = uuid.uuid4()
            self._consent_decisions.append(
                {
                    "id": cid,
                    "application_id": app_id,
                    "purpose_code": dec.purpose_code,
                    "document_version_id": dec.document_version_id,
                    "status": dec.status.value,
                    "signer_name": submission.guardian_name,
                    "signer_email": submission.guardian_email,
                    "decided_at": now,
                }
            )
            self._consent_events.append(
                {
                    "id": uuid.uuid4(),
                    "consent_id": cid,
                    "event_type": (
                        "consent_granted" if dec.status.value == "granted" else "consent_denied"
                    ),
                    "new_status": dec.status.value,
                    "occurred_at": now,
                }
            )
        return SubmissionResult(record=record, is_new=True)

    def _validate_in_memory_evidence(
        self,
        acceptances: tuple[SubmissionDocumentAcceptance, ...],
        decisions: tuple[SubmissionConsentDecision, ...],
    ) -> None:
        if not self._published_versions and not self._purposes:
            return
        for acc in acceptances:
            if acc.document_slug:
                if acc.document_slug not in self._required_documents and not any(
                    slug == acc.document_slug for slug, _ in self._published_versions.values()
                ):
                    raise InvalidApplicationConsentError(
                        f"Legal document '{acc.document_slug}' does not exist."
                    )
                has_pub = any(
                    slug == acc.document_slug for slug, _ in self._published_versions.values()
                )
                if not has_pub:
                    if self._required_documents.get(acc.document_slug, True):
                        raise RequiredDocumentUnavailableError(acc.document_slug)
                    raise InvalidApplicationConsentError(
                        f"Legal document '{acc.document_slug}' does not have an eligible "
                        "published version."
                    )
            if acc.document_version_id is None:
                raise InvalidApplicationConsentError(
                    "Explicit document_version_id is required to record document acceptance."
                )
            ver = self._published_versions.get(acc.document_version_id)
            if ver is None:
                raise InvalidApplicationConsentError(
                    f"Document version '{acc.document_version_id}' is not an eligible "
                    "published version."
                )
            if acc.document_slug and ver[0] != acc.document_slug:
                raise InvalidApplicationConsentError(
                    f"Document version '{acc.document_version_id}' does not belong to "
                    f"document '{acc.document_slug}'."
                )
        for dec in decisions:
            purpose = self._purposes.get(dec.purpose_code)
            if purpose is None:
                raise InvalidApplicationConsentError(
                    f"Consent purpose '{dec.purpose_code}' is not active or does not exist."
                )
            doc_slug, is_req = purpose
            has_pub = any(slug == doc_slug for slug, _ in self._published_versions.values())
            if not has_pub:
                if is_req:
                    raise RequiredDocumentUnavailableError(doc_slug)
                raise InvalidApplicationConsentError(
                    f"Legal document '{doc_slug}' covering purpose '{dec.purpose_code}' "
                    "has no eligible published version."
                )
            ver = self._published_versions.get(dec.document_version_id)
            if ver is None or ver[0] != doc_slug:
                raise InvalidApplicationConsentError(
                    f"Document version '{dec.document_version_id}' does not match the legal "
                    f"document covering purpose '{dec.purpose_code}'."
                )
