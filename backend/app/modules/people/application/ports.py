"""Repository contracts (ports) for the people, guardian authority, and consent module."""

from __future__ import annotations

import uuid
from dataclasses import dataclass
from datetime import date, datetime
from typing import Any, Protocol

from app.modules.people.domain.entities import (
    AdminAccountSummary,
    AdminApplicationDetail,
    AdminApplicationSummary,
    AdminOverviewMetrics,
    AdminProgramSummary,
    ApplicationProfileMatch,
    ApplicationReviewDecision,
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
    AuthorityCheckDecision,
    ConsentDecisionStatus,
    GuardianAuthorityScope,
    GuardianAuthorityStatus,
    GuardianRelationship,
    InitialConsentDecisionStatus,
    LearnerGender,
    PreferredContactChannel,
)


@dataclass(frozen=True)
class PortalTxScope:
    """Transaction-local identity and session scope for ``lms_portal`` RLS enforcement."""

    account_id: uuid.UUID
    supabase_user_id: uuid.UUID
    session_token_hash: str
    account_email: str
    account_display_name: str | None = None
    request_id: str | None = None


@dataclass(frozen=True)
class CreateGuardianProfileInput:
    """Input for creating a permanent guardian profile without requiring a login account."""

    first_name: str
    last_name: str
    email: str
    preferred_contact_channel: PreferredContactChannel
    phone: str | None = None
    alternative_phone: str | None = None
    identity_verified: bool = False
    notes: str | None = None
    idempotency_key: uuid.UUID | None = None


@dataclass(frozen=True)
class UpdateGuardianProfileInput:
    """Allowlisted guardian profile fields and audit evidence."""

    guardian_id: uuid.UUID
    audit_notes: str
    expected_updated_at: datetime | None = None
    first_name: str | None = None
    last_name: str | None = None
    email: str | None = None
    phone: str | None = None
    clear_phone: bool = False
    alternative_phone: str | None = None
    clear_alternative_phone: bool = False
    preferred_contact_channel: PreferredContactChannel | None = None
    notes: str | None = None
    clear_notes: bool = False


@dataclass(frozen=True)
class CreateLearnerProfileInput:
    """Input for creating a permanent learner profile without requiring a login account."""

    first_name: str
    last_name: str
    preferred_name: str | None = None
    date_of_birth: date | None = None
    gender: LearnerGender | None = None
    emergency_contact_notes: str | None = None
    support_needs_notes: str | None = None
    idempotency_key: uuid.UUID | None = None


@dataclass(frozen=True)
class UpdateLearnerProfileInput:
    """Allowlisted learner profile fields and audit evidence."""

    learner_id: uuid.UUID
    audit_notes: str
    expected_updated_at: datetime | None = None
    first_name: str | None = None
    last_name: str | None = None
    preferred_name: str | None = None
    clear_preferred_name: bool = False
    gender: LearnerGender | None = None
    clear_gender: bool = False
    emergency_contact_notes: str | None = None
    clear_emergency_contact_notes: bool = False
    support_needs_notes: str | None = None
    clear_support_needs_notes: bool = False


@dataclass(frozen=True)
class CreatePendingLinkInput:
    """Input for creating a guardian-learner relationship in pending_verification status."""

    guardian_profile_id: uuid.UUID
    learner_profile_id: uuid.UUID
    relationship: GuardianRelationship
    authority_scope: GuardianAuthorityScope = GuardianAuthorityScope.FULL_LEGAL_GUARDIAN
    is_primary_contact: bool = False
    notes: str | None = None
    idempotency_key: uuid.UUID | None = None


@dataclass(frozen=True)
class RecordAuthorityDecisionInput:
    """Input for recording an administrative guardian authority decision."""

    link_id: uuid.UUID
    decision: AuthorityCheckDecision
    verification_method: str
    evidence_summary: str
    expected_status: GuardianAuthorityStatus | None = None
    authority_scope: GuardianAuthorityScope | None = None
    can_access_records: bool | None = None
    can_pickup: bool | None = None
    can_authorize_medical: bool | None = None
    expires_at: datetime | None = None
    adult_authorization_evidence: str | None = None
    learner_date_of_birth: date | None = None
    metadata: dict[str, Any] | None = None
    idempotency_key: uuid.UUID | None = None


@dataclass(frozen=True)
class RecordPortalDocumentAcceptanceInput:
    """Input for recording an authenticated portal user's legal document acceptance."""

    document_version_id: uuid.UUID
    document_slug: str | None = None
    signer_name: str | None = None
    signer_ip_hash: str | None = None
    signer_user_agent_summary: str | None = None
    acceptance_context: dict[str, Any] | None = None
    idempotency_key: uuid.UUID | None = None


@dataclass(frozen=True)
class RecordPortalConsentDecisionInput:
    """Input for recording an authenticated guardian's child-specific consent decision."""

    learner_profile_id: uuid.UUID
    purpose_code: str
    document_version_id: uuid.UUID
    status: InitialConsentDecisionStatus
    signer_name: str | None = None
    signer_ip_hash: str | None = None
    signer_user_agent_summary: str | None = None
    audit_metadata: dict[str, Any] | None = None
    idempotency_key: uuid.UUID | None = None


class PublicLegalDocumentRepositoryPort(Protocol):
    """Public read-only access to published legal documents and active consent purposes."""

    async def list_published_documents(self) -> list[PublishedLegalDocument]:
        """Return all legal documents that currently have an eligible published version."""
        ...

    async def get_published_document_by_slug(self, slug: str) -> PublishedLegalDocument:
        """Return the published legal document for ``slug``.

        Raises LegalDocumentNotFoundError if the document slug does not exist, or
        DocumentVersionUnavailableError if the document has no eligible published version.
        """
        ...


class FamilyPortalRepositoryPort(Protocol):
    """Portal repository operating under ``lms_portal`` and transaction-local RLS."""

    async def list_guardians(
        self,
        scope: PortalTxScope,
        *,
        search: str | None = None,
        identity_verified: bool | None = None,
        has_account: bool | None = None,
        page: int = 1,
        page_size: int = 20,
    ) -> tuple[list[GuardianProfile], int]: ...

    async def get_guardian_detail(
        self,
        scope: PortalTxScope,
        guardian_id: uuid.UUID,
    ) -> GuardianProfileDetail | None: ...

    async def create_guardian_profile(
        self,
        scope: PortalTxScope,
        data: CreateGuardianProfileInput,
    ) -> GuardianProfile: ...

    async def update_guardian_profile(
        self,
        scope: PortalTxScope,
        data: UpdateGuardianProfileInput,
    ) -> GuardianProfile: ...

    async def attach_account_to_guardian(
        self,
        scope: PortalTxScope,
        *,
        guardian_id: uuid.UUID,
        account_id: uuid.UUID,
        assignment_notes: str,
    ) -> GuardianProfile: ...

    async def list_learners(
        self,
        scope: PortalTxScope,
        *,
        search: str | None = None,
        has_account: bool | None = None,
        page: int = 1,
        page_size: int = 20,
    ) -> tuple[list[LearnerProfile], int]: ...

    async def get_learner_detail(
        self,
        scope: PortalTxScope,
        learner_id: uuid.UUID,
    ) -> LearnerProfileDetail | None: ...

    async def create_learner_profile(
        self,
        scope: PortalTxScope,
        data: CreateLearnerProfileInput,
    ) -> LearnerProfile: ...

    async def update_learner_profile(
        self,
        scope: PortalTxScope,
        data: UpdateLearnerProfileInput,
    ) -> LearnerProfile: ...

    async def attach_account_to_learner(
        self,
        scope: PortalTxScope,
        *,
        learner_id: uuid.UUID,
        account_id: uuid.UUID,
        assignment_notes: str,
    ) -> LearnerProfile: ...

    async def create_pending_guardian_learner_link(
        self,
        scope: PortalTxScope,
        data: CreatePendingLinkInput,
    ) -> GuardianLearnerLink: ...

    async def record_guardian_authority_decision(
        self,
        scope: PortalTxScope,
        data: RecordAuthorityDecisionInput,
    ) -> tuple[GuardianLearnerLink, GuardianAuthorityCheck]: ...

    async def match_application_to_profiles(
        self,
        scope: PortalTxScope,
        *,
        application_id: uuid.UUID,
        guardian_profile_id: uuid.UUID,
        learner_profile_id: uuid.UUID,
        matching_notes: str,
    ) -> ApplicationProfileMatch: ...

    async def record_application_review_decision(
        self,
        scope: PortalTxScope,
        *,
        application_id: uuid.UUID,
        decision: str,
        expected_status: str,
        decision_notes: str,
    ) -> ApplicationReviewDecision: ...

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
    ) -> tuple[list[GuardianConsent], int]: ...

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
    ) -> tuple[list[DocumentAcceptance], int]: ...

    async def get_portal_family_context(
        self,
        scope: PortalTxScope,
    ) -> PortalFamilyContext: ...

    async def get_authorized_learner_detail(
        self,
        scope: PortalTxScope,
        learner_id: uuid.UUID,
    ) -> LearnerProfileDetail | None: ...

    async def get_portal_consent_history(
        self,
        scope: PortalTxScope,
    ) -> PortalConsentHistory: ...

    async def get_authorized_document_version(
        self,
        scope: PortalTxScope,
        version_id: uuid.UUID,
    ) -> tuple[LegalDocument, LegalDocumentVersion] | None: ...

    async def record_portal_document_acceptance(
        self,
        scope: PortalTxScope,
        data: RecordPortalDocumentAcceptanceInput,
    ) -> DocumentAcceptance: ...

    async def record_portal_consent_decision(
        self,
        scope: PortalTxScope,
        data: RecordPortalConsentDecisionInput,
    ) -> GuardianConsent: ...

    async def withdraw_portal_consent(
        self,
        scope: PortalTxScope,
        *,
        consent_id: uuid.UUID,
        withdrawal_reason: str | None = None,
    ) -> GuardianConsent: ...

    async def list_admin_applications(
        self,
        scope: PortalTxScope,
        *,
        status: str | None = None,
        program_id: uuid.UUID | None = None,
        search: str | None = None,
        page: int = 1,
        page_size: int = 20,
    ) -> tuple[list[AdminApplicationSummary], int]: ...

    async def get_admin_application_detail(
        self,
        scope: PortalTxScope,
        application_id: uuid.UUID,
    ) -> AdminApplicationDetail | None: ...

    async def list_admin_programs(
        self,
        scope: PortalTxScope,
        *,
        program_ids: tuple[uuid.UUID, ...] | None = None,
    ) -> list[AdminProgramSummary]: ...

    async def get_admin_metrics(
        self,
        scope: PortalTxScope,
        *,
        program_ids: tuple[uuid.UUID, ...] | None = None,
    ) -> AdminOverviewMetrics: ...

    async def list_attachable_accounts(
        self,
        scope: PortalTxScope,
        *,
        search: str | None = None,
        page: int = 1,
        page_size: int = 20,
    ) -> tuple[list[AdminAccountSummary], int]: ...
