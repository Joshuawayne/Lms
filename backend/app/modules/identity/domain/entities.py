"""Domain entities and authorization evaluation rules for the identity module.

Encapsulates account approval checks, role evaluation, administrator MFA
assurance requirements, and session expiry invariants independently of HTTP
and persistence adapters.
"""

from __future__ import annotations

import uuid
from dataclasses import dataclass
from datetime import datetime, timedelta

from app.modules.identity.domain.values import (
    AccountAccessState,
    AccountStatus,
    MfaAssuranceLevel,
    PortalRole,
    RoleAssignmentStatus,
    SessionStatus,
)


@dataclass(frozen=True)
class RoleAssignment:
    """An explicit role assignment granted to an LMS account."""

    id: uuid.UUID
    account_id: uuid.UUID
    role: PortalRole
    program_id: uuid.UUID | None
    status: RoleAssignmentStatus
    assigned_at: datetime


@dataclass(frozen=True)
class Account:
    """An LMS account mapped to a verified Supabase Auth identity.

    Email verification and guardian verification are distinct requirements.
    A valid identity defaults to PENDING_APPROVAL and cannot access protected
    portal capabilities until approved and assigned an active role.
    """

    id: uuid.UUID
    supabase_user_id: uuid.UUID
    email: str
    email_verified: bool
    guardian_verified: bool
    display_name: str | None
    status: AccountStatus
    approved_at: datetime | None
    suspended_reason: str | None
    created_at: datetime
    updated_at: datetime


@dataclass(frozen=True)
class ApplicationSession:
    """A server-owned application session stored in PostgreSQL.

    Only SHA-256 digests of the browser session token and CSRF token are stored.
    Provider access and refresh tokens remain encrypted at rest.
    """

    id: uuid.UUID
    token_hash: str
    csrf_token_hash: str
    account_id: uuid.UUID
    supabase_user_id: uuid.UUID
    aal: MfaAssuranceLevel
    mfa_verified_at: datetime | None
    encrypted_access_token: bytes
    encrypted_refresh_token: bytes
    provider_token_expires_at: datetime
    provider_refresh_generation: int
    status: SessionStatus
    created_at: datetime
    last_activity_at: datetime
    idle_expires_at: datetime
    absolute_expires_at: datetime
    revoked_at: datetime | None = None
    revoked_reason: str | None = None
    rotated_from_session_id: uuid.UUID | None = None

    def is_expired(self, now: datetime) -> bool:
        """Whether this session is inactive, past idle timeout, or past absolute lifetime."""
        if self.status != SessionStatus.ACTIVE:
            return True
        if now >= self.idle_expires_at:
            return True
        return now >= self.absolute_expires_at

    def needs_provider_refresh(self, now: datetime, skew_seconds: int = 60) -> bool:
        """Whether the retained provider access token is expired or within the renewal window."""
        return now + timedelta(seconds=skew_seconds) >= self.provider_token_expires_at

    def next_idle_expiry(self, now: datetime, idle_timeout_seconds: int) -> datetime:
        """Compute the renewed sliding idle expiry, bounded by absolute_expires_at."""
        candidate = now + timedelta(seconds=idle_timeout_seconds)
        return min(candidate, self.absolute_expires_at)


@dataclass(frozen=True)
class ResolvedUserContext:
    """Authoritative evaluation of an authenticated actor's current context and permissions."""

    account: Account
    roles: tuple[RoleAssignment, ...]
    session: ApplicationSession
    mfa_enrolled: bool
    totp_factor_id: str | None = None

    @property
    def active_roles(self) -> tuple[RoleAssignment, ...]:
        """Return only currently active role assignments."""
        return tuple(r for r in self.roles if r.status == RoleAssignmentStatus.ACTIVE)

    @property
    def has_administrator_role(self) -> bool:
        """True when holding an active administrator role assignment (global or program)."""
        return any(r.role == PortalRole.ADMINISTRATOR for r in self.active_roles)

    @property
    def has_global_administrator_role(self) -> bool:
        """True when holding an active global administrator assignment (program_id IS NULL)."""
        return any(
            r.role == PortalRole.ADMINISTRATOR and r.program_id is None for r in self.active_roles
        )

    @property
    def has_program_administrator_role(self) -> bool:
        """True when the account holds an active program-scoped administrator assignment."""
        return any(
            r.role == PortalRole.ADMINISTRATOR and r.program_id is not None
            for r in self.active_roles
        )

    @property
    def mfa_required(self) -> bool:
        """Administrators must always complete MFA (aal2) before portal access."""
        return (
            self.account.status == AccountStatus.ACTIVE
            and self.account.email_verified
            and self.has_administrator_role
        )

    @property
    def access_state(self) -> AccountAccessState:
        """Determine the authoritative access posture for the current session."""
        if self.account.status == AccountStatus.REVOKED:
            return AccountAccessState.REVOKED
        if self.account.status == AccountStatus.SUSPENDED:
            return AccountAccessState.SUSPENDED
        if not self.account.email_verified:
            return AccountAccessState.UNVERIFIED_EMAIL
        if self.account.status == AccountStatus.PENDING_APPROVAL or not self.active_roles:
            return AccountAccessState.PENDING_APPROVAL
        if self.mfa_required and self.session.aal != MfaAssuranceLevel.AAL2:
            return AccountAccessState.MFA_REQUIRED
        return AccountAccessState.ACTIVE

    @property
    def allowed_capabilities(self) -> tuple[str, ...]:
        """Capabilities granted to this session in its current state."""
        state = self.access_state
        if state in {
            AccountAccessState.UNVERIFIED_EMAIL,
            AccountAccessState.PENDING_APPROVAL,
            AccountAccessState.SUSPENDED,
            AccountAccessState.REVOKED,
        }:
            return ()
        if state == AccountAccessState.MFA_REQUIRED:
            if self.mfa_enrolled:
                return ("mfa:verify",)
            return ("mfa:enrol", "mfa:verify")

        capabilities: list[str] = []
        role_set = {r.role for r in self.active_roles}
        if PortalRole.ADMINISTRATOR in role_set and self.session.aal == MfaAssuranceLevel.AAL2:
            capabilities.append("admin:portal:access")
            if self.has_global_administrator_role:
                capabilities.extend(
                    [
                        "admin:accounts:read",
                        "admin:accounts:attach",
                        "admin:programs:read",
                        "admin:people:read",
                        "admin:people:write",
                        "admin:authority:verify",
                        "admin:applications:match",
                        "admin:classes:read",
                        "admin:classes:write",
                        "admin:enrolments:write",
                        "admin:attendance:write",
                        "admin:reports:review",
                    ]
                )
            else:
                capabilities.append("admin:programs:read")
        if PortalRole.TEACHER in role_set:
            capabilities.extend(
                [
                    "teacher:portal:access",
                    "teacher:attendance:write",
                    "teacher:observations:write",
                    "teacher:assessments:write",
                    "teacher:reflections:write",
                    "teacher:reports:write",
                    "teacher:activities:write",
                    "teacher:assignments:write",
                    "teacher:live-classes:write",
                ]
            )
        if PortalRole.PARENT in role_set:
            if self.account.guardian_verified:
                capabilities.append("parent:portal:access")
            capabilities.extend(
                [
                    "parent:family:read",
                    "parent:consents:write",
                ]
            )
        if PortalRole.LEARNER in role_set:
            capabilities.extend(
                [
                    "learner:portal:access",
                    "learner:profile:read",
                ]
            )
        return tuple(capabilities)

    @property
    def next_action(self) -> str:
        """Explainable next step for the user interface and workflow guidance."""
        state = self.access_state
        if state == AccountAccessState.UNVERIFIED_EMAIL:
            return "Verify your email address using the confirmation link before continuing."
        if state == AccountAccessState.PENDING_APPROVAL:
            return (
                "Your identity is verified and awaiting Jjenga Code administrator approval "
                "and role assignment."
            )
        if state == AccountAccessState.SUSPENDED:
            return (
                "This account is currently suspended. Contact the Jjenga Code administration "
                "team for assistance."
            )
        if state == AccountAccessState.REVOKED:
            return "Access for this account has been revoked."
        if state == AccountAccessState.MFA_REQUIRED:
            if not self.mfa_enrolled:
                return (
                    "Enrol an authenticator app (TOTP) and verify a 6-digit code to enter "
                    "the administrator portal."
                )
            return (
                "Enter a 6-digit verification code from your authenticator app to complete "
                "administrator sign-in."
            )
        if self.has_administrator_role:
            return "Proceed to the administrator entry portal."
        return "Your account is active."
