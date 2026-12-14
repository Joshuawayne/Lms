"""Domain entities for guardian and learner profiles, authority, legal documents, and consent."""

from __future__ import annotations

import math
import uuid
from dataclasses import dataclass
from datetime import date, datetime
from typing import Any

from app.modules.people.domain.values import (
    AuthorityCheckDecision,
    ConsentCategory,
    ConsentDecisionStatus,
    ConsentEventType,
    GuardianAuthorityScope,
    GuardianAuthorityStatus,
    GuardianRelationship,
    LearnerGender,
    LegalDocumentType,
    PreferredContactChannel,
)


@dataclass(frozen=True)
class PaginatedResult[T]:
    """Generic paginated collection of domain entities."""

    items: tuple[T, ...]
    total: int
    page: int
    page_size: int

    @property
    def total_pages(self) -> int:
        if self.total == 0:
            return 0
        return math.ceil(self.total / self.page_size)


@dataclass(frozen=True)
class GuardianProfile:
    """Permanent guardian identity and authoritative contact record."""

    id: uuid.UUID
    account_id: uuid.UUID | None
    first_name: str
    last_name: str
    email: str
    phone: str | None
    alternative_phone: str | None
    preferred_contact_channel: PreferredContactChannel
    identity_verified: bool
    identity_verified_at: datetime | None
    verified_by_account_id: uuid.UUID | None
    notes: str | None
    created_at: datetime
    updated_at: datetime

    @property
    def full_name(self) -> str:
        return f"{self.first_name} {self.last_name}".strip()


@dataclass(frozen=True)
class LearnerProfile:
    """Permanent learner identity record decoupled from login accounts."""

    id: uuid.UUID
    account_id: uuid.UUID | None
    first_name: str
    last_name: str
    preferred_name: str | None
    date_of_birth: date | None
    gender: LearnerGender | None
    emergency_contact_notes: str | None
    support_needs_notes: str | None
    created_at: datetime
    updated_at: datetime

    @property
    def full_name(self) -> str:
        return f"{self.first_name} {self.last_name}".strip()


@dataclass(frozen=True)
class GuardianAuthorityCheck:
    """Immutable administrative verification audit entry for a guardian-learner link."""

    id: uuid.UUID
    link_id: uuid.UUID
    decision: AuthorityCheckDecision
    verification_method: str
    reviewer_account_id: uuid.UUID
    evidence_summary: str
    checked_at: datetime
    metadata: dict[str, Any] | None = None


@dataclass(frozen=True)
class GuardianLearnerLink:
    """Relationship between a guardian and learner with individual authority and verification."""

    id: uuid.UUID
    guardian_profile_id: uuid.UUID
    learner_profile_id: uuid.UUID
    relationship: GuardianRelationship
    authority_scope: GuardianAuthorityScope
    status: GuardianAuthorityStatus
    is_primary_contact: bool
    can_pickup: bool
    can_authorize_medical: bool
    can_access_records: bool
    verified_at: datetime | None
    verified_by_account_id: uuid.UUID | None
    revoked_at: datetime | None
    revoked_by_account_id: uuid.UUID | None
    expires_at: datetime | None
    adult_authorization_recorded_at: datetime | None
    adult_authorization_evidence: str | None
    notes: str | None
    created_at: datetime
    updated_at: datetime
    authority_checks: tuple[GuardianAuthorityCheck, ...] = ()


@dataclass(frozen=True)
class LegalDocument:
    """Institutional legal document definition."""

    id: uuid.UUID
    slug: str
    document_type: LegalDocumentType
    title: str
    description: str | None
    is_required: bool
    created_at: datetime
    updated_at: datetime


@dataclass(frozen=True)
class LegalDocumentVersion:
    """Versioned, immutable legal document wording and SHA-256 content digest."""

    id: uuid.UUID
    document_id: uuid.UUID
    version_number: int
    content_text: str
    content_html: str | None
    content_sha256: str
    published_at: datetime | None
    effective_from: datetime | None
    effective_to: datetime | None
    is_active: bool
    created_at: datetime


@dataclass(frozen=True)
class ConsentPurpose:
    """Defined processing or participation purpose bound to a covering legal document."""

    id: uuid.UUID
    code: str
    category: ConsentCategory
    document_id: uuid.UUID
    title: str
    description: str
    is_mandatory: bool
    default_opt_in: bool
    is_active: bool
    created_at: datetime


@dataclass(frozen=True)
class PublishedLegalDocument:
    """Public or portal view of a legal document with its currently effective published version."""

    document: LegalDocument
    active_version: LegalDocumentVersion
    consent_purposes: tuple[ConsentPurpose, ...]


@dataclass(frozen=True)
class DocumentAcceptance:
    """Immutable record of a legal document version acceptance or acknowledgement."""

    id: uuid.UUID
    document_version_id: uuid.UUID
    document_slug: str | None
    document_type: LegalDocumentType | None
    document_title: str | None
    version_number: int | None
    content_sha256: str | None
    application_id: uuid.UUID | None
    account_id: uuid.UUID | None
    guardian_profile_id: uuid.UUID | None
    accepted_at: datetime
    signer_name: str
    signer_email: str
    acceptance_context: dict[str, Any] | None
    created_at: datetime


@dataclass(frozen=True)
class ConsentEvent:
    """Immutable audit trail event for a guardian consent record."""

    id: uuid.UUID
    consent_id: uuid.UUID
    event_type: ConsentEventType
    previous_status: ConsentDecisionStatus | None
    new_status: ConsentDecisionStatus
    reason: str | None
    actor_account_id: uuid.UUID | None
    metadata: dict[str, Any] | None
    occurred_at: datetime


@dataclass(frozen=True)
class GuardianConsent:
    """Child-specific, purpose-bound consent decision and its event trail."""

    id: uuid.UUID
    purpose_id: uuid.UUID
    purpose_code: str
    purpose_category: ConsentCategory
    purpose_title: str
    is_mandatory: bool
    document_version_id: uuid.UUID
    document_slug: str
    version_number: int
    content_sha256: str
    application_id: uuid.UUID | None
    guardian_profile_id: uuid.UUID | None
    learner_profile_id: uuid.UUID | None
    status: ConsentDecisionStatus
    decided_at: datetime
    withdrawn_at: datetime | None
    withdrawal_reason: str | None
    signer_name: str
    signer_email: str
    audit_metadata: dict[str, Any] | None
    created_at: datetime
    updated_at: datetime
    events: tuple[ConsentEvent, ...] = ()


@dataclass(frozen=True)
class GuardianProfileDetail:
    """Authorized detail view of a guardian profile including relationships and evidence."""

    profile: GuardianProfile
    relationships: tuple[GuardianLearnerLink, ...]
    document_acceptances: tuple[DocumentAcceptance, ...]
    consents: tuple[GuardianConsent, ...]


@dataclass(frozen=True)
class LearnerProfileDetail:
    """Authorized detail view of a learner profile including guardian links and consents."""

    profile: LearnerProfile
    relationships: tuple[GuardianLearnerLink, ...]
    consents: tuple[GuardianConsent, ...]


@dataclass(frozen=True)
class PortalFamilyContext:
    """Self-service family context for an authenticated guardian or learner."""

    guardian_profile: GuardianProfile | None
    own_learner_profile: LearnerProfile | None
    relationships: tuple[GuardianLearnerLink, ...]
    authorized_learners: tuple[LearnerProfile, ...]


@dataclass(frozen=True)
class PortalConsentHistory:
    """Authorized acceptance and consent history for the current portal user."""

    document_acceptances: tuple[DocumentAcceptance, ...]
    consents: tuple[GuardianConsent, ...]


@dataclass(frozen=True)
class ApplicationProfileMatch:
    """Outcome of matching an enrolment application to permanent guardian and learner profiles."""

    application_id: uuid.UUID
    guardian_profile_id: uuid.UUID
    learner_profile_id: uuid.UUID
    admitted_at: datetime | None = None


@dataclass(frozen=True)
class ApplicationReviewDecision:
    """Human admissions decision.

    Approval records placement intent and does not create an enrolment.
    """

    application_id: uuid.UUID
    status: str
    admitted_at: datetime | None = None


@dataclass(frozen=True)
class ApplicationReviewEvent:
    """One recorded admissions review decision, read from the application audit trail."""

    from_status: str
    to_status: str
    notes: str
    actor_account_id: uuid.UUID | None
    occurred_at: datetime


@dataclass(frozen=True)
class AdminApplicationSummary:
    """Summary record of an enrolment application for the administrator inbox."""

    id: uuid.UUID
    reference: str
    program_id: uuid.UUID
    program_title: str
    guardian_name: str
    guardian_email: str
    guardian_phone: str | None
    guardian_relationship: str
    learner_name: str
    learner_age_years: int
    status: str
    submitted_at: datetime
    matched_guardian_profile_id: uuid.UUID | None
    matched_learner_profile_id: uuid.UUID | None


@dataclass(frozen=True)
class AdminApplicationDetail:
    """Complete detail of an application including matched profiles and legal records."""

    summary: AdminApplicationSummary
    notes: str | None
    declaration_version: int
    declaration_accepted_at: datetime
    matched_guardian: GuardianProfile | None
    matched_learner: LearnerProfile | None
    document_acceptances: tuple[DocumentAcceptance, ...]
    consents: tuple[GuardianConsent, ...]
    reviewed_at: datetime | None = None
    admitted_at: datetime | None = None
    review_history: tuple[ApplicationReviewEvent, ...] = ()


@dataclass(frozen=True)
class AdminProgramSummary:
    """Summary of a learning program for the administrator catalogue."""

    id: uuid.UUID
    title: str
    slug: str
    pathway: str
    status: str
    min_age_years: int | None
    max_age_years: int | None
    capacity: int | None
    applications_enabled: bool
    applications_open_at: datetime | None
    applications_close_at: datetime | None
    applications_count: int
    enrolments_count: int
    created_at: datetime


@dataclass(frozen=True)
class AdminOverviewMetrics:
    """Authoritative top-level metrics for the administrator overview dashboard."""

    applications_count: int
    submitted_applications_count: int
    learner_profiles_count: int
    guardian_profiles_count: int
    enrolments_count: int
    pending_verifications_count: int
    recent_applications: tuple[AdminApplicationSummary, ...]


@dataclass(frozen=True)
class AdminAccountSummary:
    """Active LMS account eligible for guardian or learner profile attachment."""

    id: uuid.UUID
    email: str
    status: str
    created_at: datetime
