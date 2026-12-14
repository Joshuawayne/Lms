"""Pydantic request and response schemas for the people, authority, and consent API.

All request models enforce ``extra="forbid"`` and strict field constraints.
"""

from __future__ import annotations

import uuid
from datetime import date, datetime
from typing import Any, Literal, Self

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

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
    PaginatedResult,
    PortalConsentHistory,
    PortalFamilyContext,
    PublishedLegalDocument,
)
from app.modules.people.domain.values import (
    AuthorityCheckDecision,
    ConsentCategory,
    ConsentDecisionStatus,
    ConsentEventType,
    GuardianAuthorityScope,
    GuardianAuthorityStatus,
    GuardianRelationship,
    InitialConsentDecisionStatus,
    LearnerGender,
    LegalDocumentType,
    PreferredContactChannel,
)


def _strip_optional(value: str | None) -> str | None:
    if value is None:
        return None
    stripped = value.strip()
    return stripped or None


# ─── Legal Document & Consent Purpose Schemas ───────────────────────────────


class ConsentPurposeResponse(BaseModel):
    """Defined processing or participation purpose bound to a legal document."""

    id: uuid.UUID
    code: str
    category: ConsentCategory
    document_id: uuid.UUID
    title: str
    description: str
    is_mandatory: bool
    default_opt_in: bool
    is_active: bool

    @classmethod
    def from_domain(cls, entity: ConsentPurpose) -> ConsentPurposeResponse:
        return cls(
            id=entity.id,
            code=entity.code,
            category=entity.category,
            document_id=entity.document_id,
            title=entity.title,
            description=entity.description,
            is_mandatory=entity.is_mandatory,
            default_opt_in=entity.default_opt_in,
            is_active=entity.is_active,
        )


class LegalDocumentVersionResponse(BaseModel):
    """Immutable legal document wording and SHA-256 content digest."""

    id: uuid.UUID
    document_id: uuid.UUID
    version_number: int
    content_text: str
    content_html: str | None = None
    content_sha256: str
    published_at: datetime | None = None
    effective_from: datetime | None = None
    effective_to: datetime | None = None
    is_active: bool

    @classmethod
    def from_domain(cls, entity: LegalDocumentVersion) -> LegalDocumentVersionResponse:
        return cls(
            id=entity.id,
            document_id=entity.document_id,
            version_number=entity.version_number,
            content_text=entity.content_text,
            content_html=entity.content_html,
            content_sha256=entity.content_sha256,
            published_at=entity.published_at,
            effective_from=entity.effective_from,
            effective_to=entity.effective_to,
            is_active=entity.is_active,
        )


class PublishedLegalDocumentResponse(BaseModel):
    """Public or portal view of a legal document with its currently effective published version."""

    id: uuid.UUID
    slug: str
    document_type: LegalDocumentType
    title: str
    description: str | None = None
    is_required: bool
    active_version: LegalDocumentVersionResponse
    consent_purposes: list[ConsentPurposeResponse]

    @classmethod
    def from_domain(cls, entity: PublishedLegalDocument) -> PublishedLegalDocumentResponse:
        return cls(
            id=entity.document.id,
            slug=entity.document.slug,
            document_type=entity.document.document_type,
            title=entity.document.title,
            description=entity.document.description,
            is_required=entity.document.is_required,
            active_version=LegalDocumentVersionResponse.from_domain(entity.active_version),
            consent_purposes=[
                ConsentPurposeResponse.from_domain(p) for p in entity.consent_purposes
            ],
        )


classPublishedLegalDocumentListResponse = list[PublishedLegalDocumentResponse]


class PublishedLegalDocumentListResponse(BaseModel):
    """Collection of legal documents that currently have an eligible published version."""

    items: list[PublishedLegalDocumentResponse]


class AuthorizedDocumentVersionResponse(BaseModel):
    """Authorized view of an active published or previously accepted legal document version."""

    document_id: uuid.UUID
    slug: str
    document_type: LegalDocumentType
    title: str
    description: str | None = None
    is_required: bool
    version: LegalDocumentVersionResponse

    @classmethod
    def from_domain(
        cls,
        document: LegalDocument,
        version: LegalDocumentVersion,
    ) -> AuthorizedDocumentVersionResponse:
        return cls(
            document_id=document.id,
            slug=document.slug,
            document_type=document.document_type,
            title=document.title,
            description=document.description,
            is_required=document.is_required,
            version=LegalDocumentVersionResponse.from_domain(version),
        )


# ─── Guardian, Learner, and Authority Schemas ───────────────────────────────


class GuardianProfileResponse(BaseModel):
    """Permanent guardian identity and authoritative contact record."""

    id: uuid.UUID
    account_id: uuid.UUID | None = None
    first_name: str
    last_name: str
    full_name: str
    email: str
    phone: str | None = None
    alternative_phone: str | None = None
    preferred_contact_channel: PreferredContactChannel
    identity_verified: bool
    identity_verified_at: datetime | None = None
    verified_by_account_id: uuid.UUID | None = None
    notes: str | None = None
    created_at: datetime
    updated_at: datetime

    @classmethod
    def from_domain(cls, entity: GuardianProfile) -> GuardianProfileResponse:
        return cls(
            id=entity.id,
            account_id=entity.account_id,
            first_name=entity.first_name,
            last_name=entity.last_name,
            full_name=entity.full_name,
            email=entity.email,
            phone=entity.phone,
            alternative_phone=entity.alternative_phone,
            preferred_contact_channel=entity.preferred_contact_channel,
            identity_verified=entity.identity_verified,
            identity_verified_at=entity.identity_verified_at,
            verified_by_account_id=entity.verified_by_account_id,
            notes=entity.notes,
            created_at=entity.created_at,
            updated_at=entity.updated_at,
        )


class LearnerProfileResponse(BaseModel):
    """Permanent learner identity record decoupled from login accounts."""

    id: uuid.UUID
    account_id: uuid.UUID | None = None
    first_name: str
    last_name: str
    full_name: str
    preferred_name: str | None = None
    date_of_birth: date | None = None
    gender: LearnerGender | None = None
    emergency_contact_notes: str | None = None
    support_needs_notes: str | None = None
    created_at: datetime
    updated_at: datetime

    @classmethod
    def from_domain(cls, entity: LearnerProfile) -> LearnerProfileResponse:
        return cls(
            id=entity.id,
            account_id=entity.account_id,
            first_name=entity.first_name,
            last_name=entity.last_name,
            full_name=entity.full_name,
            preferred_name=entity.preferred_name,
            date_of_birth=entity.date_of_birth,
            gender=entity.gender,
            emergency_contact_notes=entity.emergency_contact_notes,
            support_needs_notes=entity.support_needs_notes,
            created_at=entity.created_at,
            updated_at=entity.updated_at,
        )


class GuardianAuthorityCheckResponse(BaseModel):
    """Immutable administrative verification audit entry for a guardian-learner link."""

    id: uuid.UUID
    link_id: uuid.UUID
    decision: AuthorityCheckDecision
    verification_method: str
    reviewer_account_id: uuid.UUID
    evidence_summary: str
    checked_at: datetime
    metadata: dict[str, Any] | None = None

    @classmethod
    def from_domain(cls, entity: GuardianAuthorityCheck) -> GuardianAuthorityCheckResponse:
        return cls(
            id=entity.id,
            link_id=entity.link_id,
            decision=entity.decision,
            verification_method=entity.verification_method,
            reviewer_account_id=entity.reviewer_account_id,
            evidence_summary=entity.evidence_summary,
            checked_at=entity.checked_at,
            metadata=entity.metadata,
        )


class GuardianLearnerLinkResponse(BaseModel):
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
    verified_at: datetime | None = None
    verified_by_account_id: uuid.UUID | None = None
    revoked_at: datetime | None = None
    revoked_by_account_id: uuid.UUID | None = None
    expires_at: datetime | None = None
    adult_authorization_recorded_at: datetime | None = None
    adult_authorization_evidence: str | None = None
    notes: str | None = None
    created_at: datetime
    updated_at: datetime
    authority_checks: list[GuardianAuthorityCheckResponse] = Field(default_factory=list)

    @classmethod
    def from_domain(cls, entity: GuardianLearnerLink) -> GuardianLearnerLinkResponse:
        return cls(
            id=entity.id,
            guardian_profile_id=entity.guardian_profile_id,
            learner_profile_id=entity.learner_profile_id,
            relationship=entity.relationship,
            authority_scope=entity.authority_scope,
            status=entity.status,
            is_primary_contact=entity.is_primary_contact,
            can_pickup=entity.can_pickup,
            can_authorize_medical=entity.can_authorize_medical,
            can_access_records=entity.can_access_records,
            verified_at=entity.verified_at,
            verified_by_account_id=entity.verified_by_account_id,
            revoked_at=entity.revoked_at,
            revoked_by_account_id=entity.revoked_by_account_id,
            expires_at=entity.expires_at,
            adult_authorization_recorded_at=entity.adult_authorization_recorded_at,
            adult_authorization_evidence=entity.adult_authorization_evidence,
            notes=entity.notes,
            created_at=entity.created_at,
            updated_at=entity.updated_at,
            authority_checks=[
                GuardianAuthorityCheckResponse.from_domain(c) for c in entity.authority_checks
            ],
        )


# ─── Acceptance & Consent Evidence Schemas ──────────────────────────────────


class DocumentAcceptanceResponse(BaseModel):
    """Immutable record of a legal document version acceptance or acknowledgement."""

    id: uuid.UUID
    document_version_id: uuid.UUID
    document_slug: str | None = None
    document_type: LegalDocumentType | None = None
    document_title: str | None = None
    version_number: int | None = None
    content_sha256: str | None = None
    application_id: uuid.UUID | None = None
    account_id: uuid.UUID | None = None
    guardian_profile_id: uuid.UUID | None = None
    accepted_at: datetime
    signer_name: str
    signer_email: str
    acceptance_context: dict[str, Any] | None = None
    created_at: datetime

    @classmethod
    def from_domain(cls, entity: DocumentAcceptance) -> DocumentAcceptanceResponse:
        return cls(
            id=entity.id,
            document_version_id=entity.document_version_id,
            document_slug=entity.document_slug,
            document_type=entity.document_type,
            document_title=entity.document_title,
            version_number=entity.version_number,
            content_sha256=entity.content_sha256,
            application_id=entity.application_id,
            account_id=entity.account_id,
            guardian_profile_id=entity.guardian_profile_id,
            accepted_at=entity.accepted_at,
            signer_name=entity.signer_name,
            signer_email=entity.signer_email,
            acceptance_context=entity.acceptance_context,
            created_at=entity.created_at,
        )


class ConsentEventResponse(BaseModel):
    """Immutable audit trail event for a guardian consent record."""

    id: uuid.UUID
    consent_id: uuid.UUID
    event_type: ConsentEventType
    previous_status: ConsentDecisionStatus | None = None
    new_status: ConsentDecisionStatus
    reason: str | None = None
    actor_account_id: uuid.UUID | None = None
    metadata: dict[str, Any] | None = None
    occurred_at: datetime

    @classmethod
    def from_domain(cls, entity: ConsentEvent) -> ConsentEventResponse:
        return cls(
            id=entity.id,
            consent_id=entity.consent_id,
            event_type=entity.event_type,
            previous_status=entity.previous_status,
            new_status=entity.new_status,
            reason=entity.reason,
            actor_account_id=entity.actor_account_id,
            metadata=entity.metadata,
            occurred_at=entity.occurred_at,
        )


class GuardianConsentResponse(BaseModel):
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
    application_id: uuid.UUID | None = None
    guardian_profile_id: uuid.UUID | None = None
    learner_profile_id: uuid.UUID | None = None
    status: ConsentDecisionStatus
    decided_at: datetime
    withdrawn_at: datetime | None = None
    withdrawal_reason: str | None = None
    signer_name: str
    signer_email: str
    audit_metadata: dict[str, Any] | None = None
    created_at: datetime
    updated_at: datetime
    events: list[ConsentEventResponse] = Field(default_factory=list)

    @classmethod
    def from_domain(cls, entity: GuardianConsent) -> GuardianConsentResponse:
        return cls(
            id=entity.id,
            purpose_id=entity.purpose_id,
            purpose_code=entity.purpose_code,
            purpose_category=entity.purpose_category,
            purpose_title=entity.purpose_title,
            is_mandatory=entity.is_mandatory,
            document_version_id=entity.document_version_id,
            document_slug=entity.document_slug,
            version_number=entity.version_number,
            content_sha256=entity.content_sha256,
            application_id=entity.application_id,
            guardian_profile_id=entity.guardian_profile_id,
            learner_profile_id=entity.learner_profile_id,
            status=entity.status,
            decided_at=entity.decided_at,
            withdrawn_at=entity.withdrawn_at,
            withdrawal_reason=entity.withdrawal_reason,
            signer_name=entity.signer_name,
            signer_email=entity.signer_email,
            audit_metadata=entity.audit_metadata,
            created_at=entity.created_at,
            updated_at=entity.updated_at,
            events=[ConsentEventResponse.from_domain(e) for e in entity.events],
        )


# ─── Paginated & Detail Response Schemas ────────────────────────────────────


class PaginatedGuardianListResponse(BaseModel):
    """Paginated guardian profile list."""

    items: list[GuardianProfileResponse]
    total: int
    page: int
    page_size: int
    total_pages: int

    @classmethod
    def from_domain(cls, result: PaginatedResult[GuardianProfile]) -> PaginatedGuardianListResponse:
        return cls(
            items=[GuardianProfileResponse.from_domain(g) for g in result.items],
            total=result.total,
            page=result.page,
            page_size=result.page_size,
            total_pages=result.total_pages,
        )


class PaginatedLearnerListResponse(BaseModel):
    """Paginated learner profile list."""

    items: list[LearnerProfileResponse]
    total: int
    page: int
    page_size: int
    total_pages: int

    @classmethod
    def from_domain(cls, result: PaginatedResult[LearnerProfile]) -> PaginatedLearnerListResponse:
        return cls(
            items=[LearnerProfileResponse.from_domain(learner) for learner in result.items],
            total=result.total,
            page=result.page,
            page_size=result.page_size,
            total_pages=result.total_pages,
        )


class PaginatedConsentListResponse(BaseModel):
    """Paginated guardian consent list."""

    items: list[GuardianConsentResponse]
    total: int
    page: int
    page_size: int
    total_pages: int

    @classmethod
    def from_domain(cls, result: PaginatedResult[GuardianConsent]) -> PaginatedConsentListResponse:
        return cls(
            items=[GuardianConsentResponse.from_domain(c) for c in result.items],
            total=result.total,
            page=result.page,
            page_size=result.page_size,
            total_pages=result.total_pages,
        )


class PaginatedDocumentAcceptanceListResponse(BaseModel):
    """Paginated legal document acceptance list."""

    items: list[DocumentAcceptanceResponse]
    total: int
    page: int
    page_size: int
    total_pages: int

    @classmethod
    def from_domain(
        cls, result: PaginatedResult[DocumentAcceptance]
    ) -> PaginatedDocumentAcceptanceListResponse:
        return cls(
            items=[DocumentAcceptanceResponse.from_domain(a) for a in result.items],
            total=result.total,
            page=result.page,
            page_size=result.page_size,
            total_pages=result.total_pages,
        )


class GuardianProfileDetailResponse(BaseModel):
    """Complete guardian profile details, links, acceptances, and consents."""

    profile: GuardianProfileResponse
    relationships: list[GuardianLearnerLinkResponse]
    document_acceptances: list[DocumentAcceptanceResponse]
    consents: list[GuardianConsentResponse]

    @classmethod
    def from_domain(cls, entity: GuardianProfileDetail) -> GuardianProfileDetailResponse:
        return cls(
            profile=GuardianProfileResponse.from_domain(entity.profile),
            relationships=[
                GuardianLearnerLinkResponse.from_domain(r) for r in entity.relationships
            ],
            document_acceptances=[
                DocumentAcceptanceResponse.from_domain(a) for a in entity.document_acceptances
            ],
            consents=[GuardianConsentResponse.from_domain(c) for c in entity.consents],
        )


class LearnerProfileDetailResponse(BaseModel):
    """Authorized detail view of a learner profile including guardian links and consents."""

    profile: LearnerProfileResponse
    relationships: list[GuardianLearnerLinkResponse]
    consents: list[GuardianConsentResponse]

    @classmethod
    def from_domain(cls, entity: LearnerProfileDetail) -> LearnerProfileDetailResponse:
        return cls(
            profile=LearnerProfileResponse.from_domain(entity.profile),
            relationships=[
                GuardianLearnerLinkResponse.from_domain(r) for r in entity.relationships
            ],
            consents=[GuardianConsentResponse.from_domain(c) for c in entity.consents],
        )


class PortalFamilyContextResponse(BaseModel):
    """Self-service family context for an authenticated guardian or learner."""

    guardian_profile: GuardianProfileResponse | None = None
    own_learner_profile: LearnerProfileResponse | None = None
    relationships: list[GuardianLearnerLinkResponse]
    authorized_learners: list[LearnerProfileResponse]

    @classmethod
    def from_domain(cls, entity: PortalFamilyContext) -> PortalFamilyContextResponse:
        return cls(
            guardian_profile=(
                GuardianProfileResponse.from_domain(entity.guardian_profile)
                if entity.guardian_profile is not None
                else None
            ),
            own_learner_profile=(
                LearnerProfileResponse.from_domain(entity.own_learner_profile)
                if entity.own_learner_profile is not None
                else None
            ),
            relationships=[
                GuardianLearnerLinkResponse.from_domain(r) for r in entity.relationships
            ],
            authorized_learners=[
                LearnerProfileResponse.from_domain(learner)
                for learner in entity.authorized_learners
            ],
        )


class PortalConsentHistoryResponse(BaseModel):
    """Authorized acceptance and consent history for the current portal user."""

    document_acceptances: list[DocumentAcceptanceResponse]
    consents: list[GuardianConsentResponse]

    @classmethod
    def from_domain(cls, entity: PortalConsentHistory) -> PortalConsentHistoryResponse:
        return cls(
            document_acceptances=[
                DocumentAcceptanceResponse.from_domain(a) for a in entity.document_acceptances
            ],
            consents=[GuardianConsentResponse.from_domain(c) for c in entity.consents],
        )


# ─── Request Schemas ────────────────────────────────────────────────────────


class CreateGuardianProfileRequest(BaseModel):
    """Payload to create a permanent guardian profile without requiring a login account."""

    model_config = ConfigDict(extra="forbid")

    first_name: str = Field(..., min_length=1, max_length=100)
    last_name: str = Field(..., min_length=1, max_length=100)
    email: str = Field(..., min_length=5, max_length=254)
    phone: str | None = Field(default=None, min_length=5, max_length=30)
    alternative_phone: str | None = Field(default=None, min_length=5, max_length=30)
    preferred_contact_channel: PreferredContactChannel = PreferredContactChannel.EMAIL
    identity_verified: bool = False
    notes: str | None = Field(default=None, max_length=1000)
    idempotency_key: uuid.UUID | None = None

    @field_validator("first_name", "last_name", "email", mode="before")
    @classmethod
    def _strip_required(cls, value: Any) -> Any:
        if isinstance(value, str):
            return value.strip()
        return value

    @field_validator("phone", "alternative_phone", "notes", mode="before")
    @classmethod
    def _clean_optional(cls, value: Any) -> Any:
        if isinstance(value, str):
            return _strip_optional(value)
        return value


class UpdateGuardianProfileRequest(BaseModel):
    """Allowlisted fields and audit evidence to update a guardian profile."""

    model_config = ConfigDict(extra="forbid")

    audit_notes: str = Field(..., min_length=5, max_length=500)
    expected_updated_at: datetime | None = None
    first_name: str | None = Field(default=None, min_length=1, max_length=100)
    last_name: str | None = Field(default=None, min_length=1, max_length=100)
    email: str | None = Field(default=None, min_length=5, max_length=254)
    phone: str | None = Field(default=None, min_length=5, max_length=30)
    clear_phone: bool = False
    alternative_phone: str | None = Field(default=None, min_length=5, max_length=30)
    clear_alternative_phone: bool = False
    preferred_contact_channel: PreferredContactChannel | None = None
    notes: str | None = Field(default=None, max_length=1000)
    clear_notes: bool = False

    @field_validator("audit_notes", "first_name", "last_name", "email", mode="before")
    @classmethod
    def _strip_text(cls, value: Any) -> Any:
        if isinstance(value, str):
            return value.strip()
        return value


class CreateLearnerProfileRequest(BaseModel):
    """Payload to create a permanent learner profile without requiring a login account."""

    model_config = ConfigDict(extra="forbid")

    first_name: str = Field(..., min_length=1, max_length=100)
    last_name: str = Field(..., min_length=1, max_length=100)
    preferred_name: str | None = Field(default=None, min_length=1, max_length=100)
    date_of_birth: date | None = None
    gender: LearnerGender | None = None
    emergency_contact_notes: str | None = Field(default=None, max_length=1000)
    support_needs_notes: str | None = Field(default=None, max_length=1000)
    idempotency_key: uuid.UUID | None = None

    @field_validator("first_name", "last_name", mode="before")
    @classmethod
    def _strip_required(cls, value: Any) -> Any:
        if isinstance(value, str):
            return value.strip()
        return value

    @field_validator(
        "preferred_name",
        "emergency_contact_notes",
        "support_needs_notes",
        mode="before",
    )
    @classmethod
    def _clean_optional(cls, value: Any) -> Any:
        if isinstance(value, str):
            return _strip_optional(value)
        return value


class UpdateLearnerProfileRequest(BaseModel):
    """Allowlisted fields and audit evidence to update a learner profile."""

    model_config = ConfigDict(extra="forbid")

    audit_notes: str = Field(..., min_length=5, max_length=500)
    expected_updated_at: datetime | None = None
    first_name: str | None = Field(default=None, min_length=1, max_length=100)
    last_name: str | None = Field(default=None, min_length=1, max_length=100)
    preferred_name: str | None = Field(default=None, min_length=1, max_length=100)
    clear_preferred_name: bool = False
    gender: LearnerGender | None = None
    clear_gender: bool = False
    emergency_contact_notes: str | None = Field(default=None, max_length=1000)
    clear_emergency_contact_notes: bool = False
    support_needs_notes: str | None = Field(default=None, max_length=1000)
    clear_support_needs_notes: bool = False

    @field_validator("audit_notes", "first_name", "last_name", mode="before")
    @classmethod
    def _strip_text(cls, value: Any) -> Any:
        if isinstance(value, str):
            return value.strip()
        return value


class CreatePendingGuardianLearnerLinkRequest(BaseModel):
    """Payload to create a guardian-learner relationship in pending_verification status."""

    model_config = ConfigDict(extra="forbid")

    guardian_profile_id: uuid.UUID
    learner_profile_id: uuid.UUID
    relationship: GuardianRelationship
    authority_scope: GuardianAuthorityScope = GuardianAuthorityScope.FULL_LEGAL_GUARDIAN
    is_primary_contact: bool = False
    notes: str | None = Field(default=None, max_length=1000)
    idempotency_key: uuid.UUID | None = None


class RecordGuardianAuthorityDecisionRequest(BaseModel):
    """Payload to record an administrative authority verification or modification decision."""

    model_config = ConfigDict(extra="forbid")

    decision: AuthorityCheckDecision
    verification_method: str = Field(..., min_length=3, max_length=100)
    evidence_summary: str = Field(..., min_length=5, max_length=1000)
    expected_status: GuardianAuthorityStatus | None = None
    authority_scope: GuardianAuthorityScope | None = None
    can_access_records: bool | None = None
    can_pickup: bool | None = None
    can_authorize_medical: bool | None = None
    expires_at: datetime | None = None
    adult_authorization_evidence: str | None = Field(default=None, max_length=1000)
    learner_date_of_birth: date | None = None
    metadata: dict[str, Any] | None = None
    idempotency_key: uuid.UUID | None = None

    @model_validator(mode="after")
    def validate_explicit_permission_choices(self) -> Self:
        if (
            self.decision == AuthorityCheckDecision.VERIFIED
            and (
                self.can_access_records is None
                or self.can_pickup is None
                or self.can_authorize_medical is None
            )
        ):
            raise ValueError(
                "Decisions granting guardian authority require explicit choices for "
                "can_access_records, can_pickup, and can_authorize_medical."
            )
        return self


class GuardianAuthorityDecisionResponse(BaseModel):
    """Updated guardian-learner relationship and the recorded authority check entry."""

    relationship: GuardianLearnerLinkResponse
    latest_check: GuardianAuthorityCheckResponse


class AttachAccountRequest(BaseModel):
    """Payload to attach an existing approved active account to a verified profile."""

    model_config = ConfigDict(extra="forbid")

    account_id: uuid.UUID
    assignment_notes: str = Field(..., min_length=5, max_length=500)


class MatchApplicationProfilesRequest(BaseModel):
    """Payload to match an enrolment application to guardian and learner profiles."""

    model_config = ConfigDict(extra="forbid")

    guardian_profile_id: uuid.UUID
    learner_profile_id: uuid.UUID
    matching_notes: str = Field(..., min_length=5, max_length=500)


class ApplicationProfileMatchResponse(BaseModel):
    """Outcome of matching an enrolment application to permanent profiles."""

    application_id: uuid.UUID
    guardian_profile_id: uuid.UUID
    learner_profile_id: uuid.UUID
    admitted_at: datetime | None = None
    status: str = "profiles_matched"

    @classmethod
    def from_domain(cls, entity: ApplicationProfileMatch) -> ApplicationProfileMatchResponse:
        return cls(
            application_id=entity.application_id,
            guardian_profile_id=entity.guardian_profile_id,
            learner_profile_id=entity.learner_profile_id,
            admitted_at=entity.admitted_at,
        )


class RecordApplicationReviewDecisionRequest(BaseModel):
    """Human review of an enrolment application. Does not create an enrolment."""

    model_config = ConfigDict(extra="forbid")

    decision: Literal["under_review", "approved", "rejected", "withdrawn"]
    expected_status: Literal["submitted", "under_review", "approved", "rejected", "withdrawn"]
    decision_notes: str = Field(..., min_length=5, max_length=1000)


class ApplicationReviewDecisionResponse(BaseModel):
    """Recorded admissions decision.

    creates_enrolment stays false until a later enrolment workflow exists.
    """

    application_id: uuid.UUID
    status: str
    admitted_at: datetime | None = None
    creates_enrolment: Literal[False] = False

    @classmethod
    def from_domain(cls, entity: ApplicationReviewDecision) -> ApplicationReviewDecisionResponse:
        return cls(
            application_id=entity.application_id,
            status=entity.status,
            admitted_at=entity.admitted_at,
        )


class RecordPortalDocumentAcceptanceRequest(BaseModel):
    """Payload to record an explicit legal document version acceptance in the portal."""

    model_config = ConfigDict(extra="forbid")

    document_version_id: uuid.UUID
    document_slug: str | None = Field(default=None, max_length=80)
    signer_name: str | None = Field(default=None, min_length=1, max_length=150)
    acceptance_context: dict[str, Any] | None = None
    idempotency_key: uuid.UUID | None = None


class RecordPortalConsentDecisionRequest(BaseModel):
    """Payload to record an explicit child-specific consent decision (granted or denied)."""

    model_config = ConfigDict(extra="forbid")

    learner_profile_id: uuid.UUID
    purpose_code: str = Field(..., min_length=1, max_length=50, pattern=r"^[a-z0-9_]+$")
    document_version_id: uuid.UUID
    status: InitialConsentDecisionStatus
    signer_name: str | None = Field(default=None, min_length=1, max_length=150)
    audit_metadata: dict[str, Any] | None = None
    idempotency_key: uuid.UUID | None = None


class WithdrawPortalConsentRequest(BaseModel):
    """Payload to withdraw an eligible granted consent decision. Explanation is optional."""

    model_config = ConfigDict(extra="forbid")

    withdrawal_reason: str | None = Field(default=None, max_length=1000)


class AdminApplicationSummaryResponse(BaseModel):
    """Authoritative summary of an enrolment application for admin inboxes."""

    id: uuid.UUID
    reference: str
    program_id: uuid.UUID
    program_title: str
    guardian_name: str
    guardian_email: str
    guardian_phone: str | None = None
    guardian_relationship: str
    learner_name: str
    learner_age_years: int
    status: str
    submitted_at: datetime
    matched_guardian_profile_id: uuid.UUID | None = None
    matched_learner_profile_id: uuid.UUID | None = None

    @classmethod
    def from_domain(cls, entity: AdminApplicationSummary) -> AdminApplicationSummaryResponse:
        return cls(
            id=entity.id,
            reference=entity.reference,
            program_id=entity.program_id,
            program_title=entity.program_title,
            guardian_name=entity.guardian_name,
            guardian_email=entity.guardian_email,
            guardian_phone=entity.guardian_phone,
            guardian_relationship=entity.guardian_relationship,
            learner_name=entity.learner_name,
            learner_age_years=entity.learner_age_years,
            status=entity.status,
            submitted_at=entity.submitted_at,
            matched_guardian_profile_id=entity.matched_guardian_profile_id,
            matched_learner_profile_id=entity.matched_learner_profile_id,
        )


class PaginatedApplicationListResponse(BaseModel):
    """Paginated collection of enrolment applications for administration."""

    items: list[AdminApplicationSummaryResponse]
    total: int
    page: int
    page_size: int
    total_pages: int


class ApplicationReviewEventResponse(BaseModel):
    """One recorded admissions review decision from the application audit trail."""

    from_status: str
    to_status: str
    notes: str
    actor_account_id: uuid.UUID | None = None
    occurred_at: datetime

    @classmethod
    def from_domain(cls, entity: ApplicationReviewEvent) -> ApplicationReviewEventResponse:
        return cls(
            from_status=entity.from_status,
            to_status=entity.to_status,
            notes=entity.notes,
            actor_account_id=entity.actor_account_id,
            occurred_at=entity.occurred_at,
        )


class AdminApplicationDetailResponse(BaseModel):
    """Detailed view of an enrolment application for administrative review."""

    id: uuid.UUID
    reference: str
    program_id: uuid.UUID
    program_title: str
    guardian_name: str
    guardian_email: str
    guardian_phone: str | None = None
    guardian_relationship: str
    learner_name: str
    learner_age_years: int
    status: str
    submitted_at: datetime
    notes: str | None = None
    declaration_version: int
    declaration_accepted_at: datetime
    matched_guardian_profile_id: uuid.UUID | None = None
    matched_learner_profile_id: uuid.UUID | None = None
    matched_guardian: GuardianProfileResponse | None = None
    matched_learner: LearnerProfileResponse | None = None
    document_acceptances: list[DocumentAcceptanceResponse] = []
    consents: list[GuardianConsentResponse] = []
    reviewed_at: datetime | None = None
    admitted_at: datetime | None = None
    review_history: list[ApplicationReviewEventResponse] = []

    @classmethod
    def from_domain(cls, entity: AdminApplicationDetail) -> AdminApplicationDetailResponse:
        return cls(
            id=entity.summary.id,
            reference=entity.summary.reference,
            program_id=entity.summary.program_id,
            program_title=entity.summary.program_title,
            guardian_name=entity.summary.guardian_name,
            guardian_email=entity.summary.guardian_email,
            guardian_phone=entity.summary.guardian_phone,
            guardian_relationship=entity.summary.guardian_relationship,
            learner_name=entity.summary.learner_name,
            learner_age_years=entity.summary.learner_age_years,
            status=entity.summary.status,
            submitted_at=entity.summary.submitted_at,
            notes=entity.notes,
            declaration_version=entity.declaration_version,
            declaration_accepted_at=entity.declaration_accepted_at,
            matched_guardian_profile_id=entity.summary.matched_guardian_profile_id,
            matched_learner_profile_id=entity.summary.matched_learner_profile_id,
            matched_guardian=(
                GuardianProfileResponse.from_domain(entity.matched_guardian)
                if entity.matched_guardian
                else None
            ),
            matched_learner=(
                LearnerProfileResponse.from_domain(entity.matched_learner)
                if entity.matched_learner
                else None
            ),
            document_acceptances=[
                DocumentAcceptanceResponse.from_domain(a) for a in entity.document_acceptances
            ],
            consents=[GuardianConsentResponse.from_domain(c) for c in entity.consents],
            reviewed_at=entity.reviewed_at,
            admitted_at=entity.admitted_at,
            review_history=[
                ApplicationReviewEventResponse.from_domain(e) for e in entity.review_history
            ],
        )


class AdminProgramSummaryResponse(BaseModel):
    """Summary of a learning program for the administrator catalogue."""

    id: uuid.UUID
    title: str
    slug: str
    pathway: str
    status: str
    min_age_years: int | None = None
    max_age_years: int | None = None
    capacity: int | None = None
    applications_enabled: bool
    applications_open_at: datetime | None = None
    applications_close_at: datetime | None = None
    applications_count: int
    enrolments_count: int
    created_at: datetime

    @classmethod
    def from_domain(cls, entity: AdminProgramSummary) -> AdminProgramSummaryResponse:
        return cls(
            id=entity.id,
            title=entity.title,
            slug=entity.slug,
            pathway=entity.pathway,
            status=entity.status,
            min_age_years=entity.min_age_years,
            max_age_years=entity.max_age_years,
            capacity=entity.capacity,
            applications_enabled=entity.applications_enabled,
            applications_open_at=entity.applications_open_at,
            applications_close_at=entity.applications_close_at,
            applications_count=entity.applications_count,
            enrolments_count=entity.enrolments_count,
            created_at=entity.created_at,
        )


class PaginatedProgramListResponse(BaseModel):
    """Paginated collection of programs for administrator catalogue."""

    items: list[AdminProgramSummaryResponse]
    total: int
    page: int = 1
    page_size: int = 50
    total_pages: int = 1


class AdminOverviewMetricsResponse(BaseModel):
    """Authoritative top-level dashboard metrics for the administrator portal."""

    applications_count: int
    submitted_applications_count: int
    learner_profiles_count: int
    guardian_profiles_count: int
    enrolments_count: int
    pending_verifications_count: int
    recent_applications: list[AdminApplicationSummaryResponse]

    @classmethod
    def from_domain(cls, entity: AdminOverviewMetrics) -> AdminOverviewMetricsResponse:
        return cls(
            applications_count=entity.applications_count,
            submitted_applications_count=entity.submitted_applications_count,
            learner_profiles_count=entity.learner_profiles_count,
            guardian_profiles_count=entity.guardian_profiles_count,
            enrolments_count=entity.enrolments_count,
            pending_verifications_count=entity.pending_verifications_count,
            recent_applications=[
                AdminApplicationSummaryResponse.from_domain(a) for a in entity.recent_applications
            ],
        )


class AdminAccountSummaryResponse(BaseModel):
    """Active LMS account eligible for profile attachment."""

    id: uuid.UUID
    email: str
    status: str
    created_at: datetime

    @classmethod
    def from_domain(cls, entity: AdminAccountSummary) -> AdminAccountSummaryResponse:
        return cls(
            id=entity.id,
            email=entity.email,
            status=entity.status,
            created_at=entity.created_at,
        )


class PaginatedAccountListResponse(BaseModel):
    """Paginated collection of active accounts for profile attachment."""

    items: list[AdminAccountSummaryResponse]
    total: int
    page: int = 1
    page_size: int = 20
    total_pages: int = 1
