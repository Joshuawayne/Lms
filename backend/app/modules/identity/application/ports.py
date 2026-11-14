"""Application ports (protocols) for the identity and session module.

Defines narrow contracts for the identity provider, token encryption, shared
rate limiting, and portal persistence so use cases stay independent of HTTP,
cryptography, and database libraries.
"""

from __future__ import annotations

import uuid
from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from datetime import datetime
from typing import Protocol

from app.modules.identity.domain.entities import (
    Account,
    ApplicationSession,
    RoleAssignment,
)
from app.modules.identity.domain.values import (
    IdentityAuditEventType,
    MfaAssuranceLevel,
    SignOutScope,
)


@dataclass(frozen=True)
class ProviderAuthenticatedSession:
    """Verified identity and token material returned by the identity provider."""

    supabase_user_id: uuid.UUID
    email: str
    email_verified: bool
    display_name: str | None
    access_token: str
    refresh_token: str
    expires_at: datetime
    aal: MfaAssuranceLevel
    mfa_enrolled: bool
    totp_factor_id: str | None = None


@dataclass(frozen=True)
class ProviderTotpEnrolment:
    """TOTP authenticator enrolment details returned by the identity provider."""

    factor_id: str
    friendly_name: str
    qr_code: str
    secret: str
    uri: str


@dataclass(frozen=True)
class NewSessionRecord:
    """Parameters for creating or rotating an opaque application session."""

    token_hash: str
    csrf_token_hash: str
    supabase_user_id: uuid.UUID
    aal: MfaAssuranceLevel
    mfa_verified_at: datetime | None
    encrypted_access_token: bytes
    encrypted_refresh_token: bytes
    provider_token_expires_at: datetime
    idle_expires_at: datetime
    absolute_expires_at: datetime
    ip_hash: str | None = None
    user_agent_summary: str | None = None
    rotated_from_session_id: uuid.UUID | None = None
    request_id: str | None = None


class TokenCipherPort(Protocol):
    """Symmetric encryption contract for provider tokens retained server-side."""

    def encrypt(self, plaintext: str) -> bytes:
        """Encrypt a sensitive token string into ciphertext bytes."""
        ...

    def decrypt(self, ciphertext: bytes) -> str:
        """Decrypt ciphertext bytes back into the original token string."""
        ...


class IdentityProviderPort(Protocol):
    """Narrow server-side contract for Supabase Auth operations."""

    async def sign_in_with_password(
        self, *, email: str, password: str
    ) -> ProviderAuthenticatedSession:
        """Authenticate email/password credentials and verify the issued JWT."""
        ...

    async def get_user_and_factors(
        self, *, access_token: str, refresh_token: str
    ) -> ProviderAuthenticatedSession:
        """Verify the provider identity is still active and inspect enrolled TOTP factors."""
        ...

    async def refresh_session(self, *, refresh_token: str) -> ProviderAuthenticatedSession:
        """Exchange a provider refresh token for a rotated token pair and verify its JWT."""
        ...

    async def enrol_totp(self, *, access_token: str, friendly_name: str) -> ProviderTotpEnrolment:
        """Enrol a new TOTP factor for the authenticated user."""
        ...

    async def verify_totp(
        self, *, access_token: str, factor_id: str, code: str
    ) -> ProviderAuthenticatedSession:
        """Create and verify a TOTP challenge, returning an upgraded aal2 session."""
        ...

    async def sign_out(self, *, access_token: str, scope: SignOutScope) -> None:
        """Revoke the provider session for the requested scope (local or global)."""
        ...


class AuthRateLimiterPort(Protocol):
    """Shared atomic rate-limiting contract for authentication and MFA operations."""

    async def check_and_increment(
        self,
        bucket_key: str,
        *,
        limit: int,
        window_seconds: int,
    ) -> int | None:
        """Record one attempt for bucket_key; return Retry-After seconds if rate-limited."""
        ...


class IdentityRepositoryPort(Protocol):
    """Persistence contract for LMS accounts, roles, sessions, and audit events."""

    async def get_current_time(self) -> datetime:
        """Return the current database timestamp."""
        ...

    async def sync_account_and_create_session(
        self,
        *,
        provider_session: ProviderAuthenticatedSession,
        new_session: NewSessionRecord,
    ) -> tuple[Account, tuple[RoleAssignment, ...], ApplicationSession]:
        """Upsert/sync the LMS account (defaulting new accounts to pending_approval),
        reject revoked accounts, and create the session plus audit events atomically.
        """
        ...

    async def get_session_context_by_token_hash(
        self, token_hash: str
    ) -> tuple[Account, tuple[RoleAssignment, ...], ApplicationSession] | None:
        """Look up a session, its account, and its role assignments by token_hash."""
        ...

    async def touch_session(
        self,
        *,
        session_id: uuid.UUID,
        token_hash: str,
        now: datetime,
        idle_expires_at: datetime,
    ) -> ApplicationSession | None:
        """Update last_activity_at and sliding idle_expires_at for an active session."""
        ...

    async def coordinate_provider_refresh(
        self,
        *,
        session_id: uuid.UUID,
        token_hash: str,
        account_id: uuid.UUID,
        expected_generation: int,
        now: datetime,
        cipher: TokenCipherPort,
        refresh_fn: Callable[[str], Awaitable[ProviderAuthenticatedSession]],
        request_id: str | None = None,
    ) -> tuple[ApplicationSession, ProviderAuthenticatedSession]:
        """Coordinate provider token refresh across concurrent requests/instances using
        a database row lock (SELECT ... FOR UPDATE).
        """
        ...

    async def rotate_session_for_mfa(
        self,
        *,
        old_session: ApplicationSession,
        new_session: NewSessionRecord,
    ) -> tuple[Account, tuple[RoleAssignment, ...], ApplicationSession]:
        """Atomically mark old_session revoked (rotated) and insert the new aal2 session."""
        ...

    async def update_account_email_verified(
        self,
        *,
        account_id: uuid.UUID,
        email_verified: bool,
    ) -> Account:
        """Update email_verified on an account when reconciled with provider facts."""
        ...

    async def demote_session_assurance(
        self,
        *,
        session_id: uuid.UUID,
        token_hash: str,
        aal: MfaAssuranceLevel,
    ) -> ApplicationSession:
        """Demote the session assurance level and clear MFA verification timestamp."""
        ...

    async def revoke_sessions(
        self,
        *,
        session_id: uuid.UUID,
        token_hash: str,
        account_id: uuid.UUID,
        scope: SignOutScope,
        reason: str,
        request_id: str | None = None,
    ) -> int:
        """Revoke the current session (LOCAL) or all active account sessions (GLOBAL)."""
        ...

    async def record_audit_event(
        self,
        *,
        event_type: IdentityAuditEventType,
        actor_account_id: uuid.UUID | None,
        target_account_id: uuid.UUID | None,
        session_id: uuid.UUID | None,
        request_id: str | None = None,
        detail: dict[str, object] | None = None,
    ) -> None:
        """Append an identity audit event within the scoped account context."""
        ...
