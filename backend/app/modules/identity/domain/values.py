"""Value objects and enumerations for the identity and session module.

Expresses LMS account lifecycle states, portal roles, MFA assurance levels,
session states, and audit event types without depending on HTTP, Pydantic,
cryptography, or database libraries.
"""

from enum import StrEnum


class AccountStatus(StrEnum):
    """Authoritative LMS approval and standing status for an account."""

    PENDING_APPROVAL = "pending_approval"
    ACTIVE = "active"
    SUSPENDED = "suspended"
    REVOKED = "revoked"


class AccountAccessState(StrEnum):
    """Effective access posture for the current session and account."""

    UNVERIFIED_EMAIL = "unverified_email"
    PENDING_APPROVAL = "pending_approval"
    MFA_REQUIRED = "mfa_required"
    ACTIVE = "active"
    SUSPENDED = "suspended"
    REVOKED = "revoked"


class PortalRole(StrEnum):
    """Explicit LMS roles assignable to an approved account."""

    ADMINISTRATOR = "administrator"
    TEACHER = "teacher"
    PARENT = "parent"
    LEARNER = "learner"


class RoleAssignmentStatus(StrEnum):
    """Lifecycle status of an account role assignment."""

    ACTIVE = "active"
    REVOKED = "revoked"


class MfaAssuranceLevel(StrEnum):
    """Authenticator Assurance Level verified for the session."""

    AAL1 = "aal1"
    AAL2 = "aal2"


class SessionStatus(StrEnum):
    """Lifecycle status of a server-managed application session."""

    ACTIVE = "active"
    REVOKED = "revoked"
    EXPIRED = "expired"


class SignOutScope(StrEnum):
    """Scope of session revocation during sign-out."""

    LOCAL = "local"
    GLOBAL = "global"


class IdentityAuditEventType(StrEnum):
    """Audit event categories recorded in lms.identity_audit_events."""

    ACCOUNT_CREATED_PENDING = "account_created_pending"
    ACCOUNT_BOOTSTRAPPED_ADMIN = "account_bootstrapped_admin"
    ACCOUNT_STATUS_CHANGED = "account_status_changed"
    ROLE_ASSIGNED = "role_assigned"
    ROLE_REVOKED = "role_revoked"
    SIGN_IN_SUCCEEDED = "sign_in_succeeded"
    SIGN_IN_FAILED = "sign_in_failed"
    SESSION_CREATED = "session_created"
    SESSION_ROTATED = "session_rotated"
    SESSION_REFRESHED = "session_refreshed"
    SESSION_REVOKED = "session_revoked"
    MFA_ENROLLED = "mfa_enrolled"
    MFA_VERIFIED = "mfa_verified"
    MFA_FAILED = "mfa_failed"
