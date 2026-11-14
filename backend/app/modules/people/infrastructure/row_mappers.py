"""Row mappers transforming PostgreSQL database tuples into domain entities.

Purpose:
Encapsulate dictionary row-to-domain entity conversions for people, guardian authority,
legal documents, and consent ledger records. Isolating mapping responsibilities simplifies
repository query methods and preserves Clean Architecture boundaries.
"""

from __future__ import annotations

from typing import Any

from app.modules.people.domain.entities import (
    ConsentEvent,
    ConsentPurpose,
    DocumentAcceptance,
    GuardianAuthorityCheck,
    GuardianConsent,
    GuardianLearnerLink,
    GuardianProfile,
    LearnerProfile,
    LegalDocument,
    LegalDocumentVersion,
)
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


def row_to_legal_document(row: dict[str, Any]) -> LegalDocument:
    """Map a database row to a LegalDocument entity."""
    return LegalDocument(
        id=row["id"],
        slug=row["slug"],
        document_type=LegalDocumentType(row["document_type"]),
        title=row["title"],
        description=row["description"],
        is_required=bool(row["is_required"]),
        created_at=row["created_at"],
        updated_at=row["updated_at"],
    )


def row_to_legal_document_version(row: dict[str, Any]) -> LegalDocumentVersion:
    """Map a database row to a LegalDocumentVersion entity."""
    return LegalDocumentVersion(
        id=row["id"],
        document_id=row["document_id"],
        version_number=int(row["version_number"]),
        content_text=row["content_text"],
        content_html=row["content_html"],
        content_sha256=row["content_sha256"],
        published_at=row["published_at"],
        effective_from=row["effective_from"],
        effective_to=row["effective_to"],
        is_active=bool(row["is_active"]),
        created_at=row["created_at"],
    )


def row_to_consent_purpose(row: dict[str, Any]) -> ConsentPurpose:
    """Map a database row to a ConsentPurpose entity."""
    return ConsentPurpose(
        id=row["id"],
        code=row["code"],
        category=ConsentCategory(row["category"]),
        document_id=row["document_id"],
        title=row["title"],
        description=row["description"],
        is_mandatory=bool(row["is_mandatory"]),
        default_opt_in=bool(row["default_opt_in"]),
        is_active=bool(row["is_active"]),
        created_at=row["created_at"],
    )


def row_to_guardian_profile(row: dict[str, Any]) -> GuardianProfile:
    """Map a database row to a GuardianProfile entity."""
    return GuardianProfile(
        id=row["id"],
        account_id=row["account_id"],
        first_name=row["first_name"],
        last_name=row["last_name"],
        email=row["email"],
        phone=row["phone"],
        alternative_phone=row["alternative_phone"],
        preferred_contact_channel=PreferredContactChannel(row["preferred_contact_channel"]),
        identity_verified=bool(row["identity_verified"]),
        identity_verified_at=row["identity_verified_at"],
        verified_by_account_id=row["verified_by_account_id"],
        notes=row["notes"],
        created_at=row["created_at"],
        updated_at=row["updated_at"],
    )


def row_to_learner_profile(row: dict[str, Any]) -> LearnerProfile:
    """Map a database row to a LearnerProfile entity."""
    return LearnerProfile(
        id=row["id"],
        account_id=row["account_id"],
        first_name=row["first_name"],
        last_name=row["last_name"],
        preferred_name=row["preferred_name"],
        date_of_birth=row["date_of_birth"],
        gender=LearnerGender(row["gender"]) if row["gender"] is not None else None,
        emergency_contact_notes=row["emergency_contact_notes"],
        support_needs_notes=row["support_needs_notes"],
        created_at=row["created_at"],
        updated_at=row["updated_at"],
    )


def row_to_authority_check(row: dict[str, Any]) -> GuardianAuthorityCheck:
    """Map a database row to a GuardianAuthorityCheck entity."""
    return GuardianAuthorityCheck(
        id=row["id"],
        link_id=row["link_id"],
        decision=AuthorityCheckDecision(row["decision"]),
        verification_method=row["verification_method"],
        reviewer_account_id=row["reviewer_account_id"],
        evidence_summary=row["evidence_summary"],
        checked_at=row["checked_at"],
        metadata=row["metadata"],
    )


def row_to_guardian_learner_link(
    row: dict[str, Any],
    checks: tuple[GuardianAuthorityCheck, ...] = (),
) -> GuardianLearnerLink:
    """Map a database row and attached authority check history to a GuardianLearnerLink entity."""
    return GuardianLearnerLink(
        id=row["id"],
        guardian_profile_id=row["guardian_profile_id"],
        learner_profile_id=row["learner_profile_id"],
        relationship=GuardianRelationship(row["relationship"]),
        authority_scope=GuardianAuthorityScope(row["authority_scope"]),
        status=GuardianAuthorityStatus(row["status"]),
        is_primary_contact=bool(row["is_primary_contact"]),
        can_pickup=bool(row["can_pickup"]),
        can_authorize_medical=bool(row["can_authorize_medical"]),
        can_access_records=bool(row["can_access_records"]),
        verified_at=row["verified_at"],
        verified_by_account_id=row["verified_by_account_id"],
        revoked_at=row["revoked_at"],
        revoked_by_account_id=row["revoked_by_account_id"],
        expires_at=row["expires_at"],
        adult_authorization_recorded_at=row["adult_authorization_recorded_at"],
        adult_authorization_evidence=row["adult_authorization_evidence"],
        notes=row["notes"],
        created_at=row["created_at"],
        updated_at=row["updated_at"],
        authority_checks=checks,
    )


def row_to_document_acceptance(row: dict[str, Any]) -> DocumentAcceptance:
    """Map a database row to a DocumentAcceptance entity."""
    return DocumentAcceptance(
        id=row["id"],
        document_version_id=row["document_version_id"],
        document_slug=row.get("document_slug"),
        document_type=(
            LegalDocumentType(row["document_type"])
            if row.get("document_type") is not None
            else None
        ),
        document_title=row.get("document_title"),
        version_number=(
            int(row["version_number"]) if row.get("version_number") is not None else None
        ),
        content_sha256=row.get("content_sha256"),
        application_id=row["application_id"],
        account_id=row["account_id"],
        guardian_profile_id=row["guardian_profile_id"],
        accepted_at=row["accepted_at"],
        signer_name=row["signer_name"],
        signer_email=row["signer_email"],
        acceptance_context=row["acceptance_context"],
        created_at=row["created_at"],
    )


def row_to_consent_event(row: dict[str, Any]) -> ConsentEvent:
    """Map a database row to a ConsentEvent entity."""
    return ConsentEvent(
        id=row["id"],
        consent_id=row["consent_id"],
        event_type=ConsentEventType(row["event_type"]),
        previous_status=(
            ConsentDecisionStatus(row["previous_status"])
            if row["previous_status"] is not None
            else None
        ),
        new_status=ConsentDecisionStatus(row["new_status"]),
        reason=row["reason"],
        actor_account_id=row["actor_account_id"],
        metadata=row["metadata"],
        occurred_at=row["occurred_at"],
    )


def row_to_guardian_consent(
    row: dict[str, Any],
    events: tuple[ConsentEvent, ...] = (),
) -> GuardianConsent:
    """Map a database row and audit events to a GuardianConsent entity."""
    return GuardianConsent(
        id=row["id"],
        purpose_id=row["purpose_id"],
        purpose_code=row["purpose_code"],
        purpose_category=ConsentCategory(row["purpose_category"]),
        purpose_title=row["purpose_title"],
        is_mandatory=bool(row["is_mandatory"]),
        document_version_id=row["document_version_id"],
        document_slug=row["document_slug"],
        version_number=int(row["version_number"]),
        content_sha256=row["content_sha256"],
        application_id=row["application_id"],
        guardian_profile_id=row["guardian_profile_id"],
        learner_profile_id=row["learner_profile_id"],
        status=ConsentDecisionStatus(row["status"]),
        decided_at=row["decided_at"],
        withdrawn_at=row["withdrawn_at"],
        withdrawal_reason=row["withdrawal_reason"],
        signer_name=row["signer_name"],
        signer_email=row["signer_email"],
        audit_metadata=row["audit_metadata"],
        created_at=row["created_at"],
        updated_at=row["updated_at"],
        events=events,
    )
