"""Value objects and enumerations for the family, authority, and consent domain.

Matches the private ``lms`` PostgreSQL schema enumerations and constrained values
without depending on HTTP or persistence libraries.
"""

from __future__ import annotations

from enum import StrEnum


class GuardianLearnerRelationship(StrEnum):
    """Relationship between a guardian and a learner."""

    PARENT = "parent"
    GUARDIAN = "guardian"
    GRANDPARENT = "grandparent"
    SIBLING = "sibling"
    OTHER = "other"


GuardianRelationship = GuardianLearnerRelationship


class GuardianAuthorityStatus(StrEnum):
    """Verification lifecycle status of a guardian-learner relationship."""

    PENDING_VERIFICATION = "pending_verification"
    VERIFIED = "verified"
    SUSPENDED = "suspended"
    REVOKED = "revoked"


class GuardianAuthorityScope(StrEnum):
    """Scope of a guardian's authority over a learner."""

    FULL_LEGAL_GUARDIAN = "full_legal_guardian"
    PRIMARY_CAREGIVER = "primary_caregiver"
    EMERGENCY_ONLY = "emergency_only"
    ADULT_LEARNER_AUTHORIZED = "adult_learner_authorized"


class AuthorityCheckDecision(StrEnum):
    """Administrative decision recorded on a guardian-learner relationship."""

    VERIFIED = "verified"
    REJECTED = "rejected"
    SUSPENDED = "suspended"
    REVOKED = "revoked"
    MODIFIED = "modified"


class PreferredContactChannel(StrEnum):
    """Preferred communication channel for a guardian."""

    EMAIL = "email"
    PHONE = "phone"
    WHATSAPP = "whatsapp"
    SMS = "sms"


class LearnerGender(StrEnum):
    """Optional gender value recorded on a learner profile."""

    FEMALE = "female"
    MALE = "male"
    NON_BINARY = "non_binary"
    PREFER_NOT_TO_SAY = "prefer_not_to_say"


class LegalDocumentType(StrEnum):
    """Institutional legal document types."""

    TERMS_OF_SERVICE = "terms_of_service"
    PRIVACY_NOTICE = "privacy_notice"
    LEARNER_ENROLMENT_DECLARATION = "learner_enrolment_declaration"
    PROMOTIONAL_PHOTOGRAPHY_CONSENT = "promotional_photography_consent"
    MEDICAL_AUTHORIZATION = "medical_authorization"


class ConsentCategory(StrEnum):
    """Categories of processing and participation consent."""

    CORE_PROGRAM_PARTICIPATION = "core_program_participation"
    TERMS_AND_CONDITIONS = "terms_and_conditions"
    PRIVACY_NOTICE = "privacy_notice"
    EMERGENCY_MEDICAL_TREATMENT = "emergency_medical_treatment"
    PROMOTIONAL_PHOTOGRAPHY_AND_MEDIA = "promotional_photography_and_media"
    LEARNING_ANALYTICS_AND_FEEDBACK = "learning_analytics_and_feedback"


class ConsentDecisionStatus(StrEnum):
    """Current lifecycle status of a guardian consent record."""

    GRANTED = "granted"
    DENIED = "denied"
    WITHDRAWN = "withdrawn"


class InitialConsentDecisionStatus(StrEnum):
    """Explicit initial consent decision required when recording a new decision."""

    GRANTED = "granted"
    DENIED = "denied"


class ConsentEventType(StrEnum):
    """Immutable audit event types in the consent lifecycle."""

    CONSENT_GRANTED = "consent_granted"
    CONSENT_DENIED = "consent_denied"
    CONSENT_WITHDRAWN = "consent_withdrawn"
    PROFILE_LINKED = "profile_linked"
