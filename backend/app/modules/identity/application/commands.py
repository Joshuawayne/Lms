"""Command use cases for authentication, session rotation, MFA, and revocation.

Follows the whole-system algorithm: rate-limits and validates inputs, verifies
identity through the provider port, enforces LMS account standing, persists
encrypted provider tokens and hashed session identifiers atomically with audit
events, and rotates session identifiers on authentication and privilege elevation.
"""

from __future__ import annotations

import asyncio
import hashlib
import hmac
import secrets
from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from datetime import timedelta

from app.modules.identity.application.errors import (
    AccountRevokedError,
    AccountSuspendedError,
    AuthRateLimitExceededError,
    AuthServiceUnavailableError,
    ClientDisconnectedError,
    CsrfValidationError,
    InvalidCredentialsError,
    MfaVerificationFailedError,
)
from app.modules.identity.application.ports import (
    AuthRateLimiterPort,
    IdentityProviderPort,
    IdentityRepositoryPort,
    NewSessionRecord,
    ProviderTotpEnrolment,
    TokenCipherPort,
)
from app.modules.identity.domain.entities import ResolvedUserContext
from app.modules.identity.domain.values import (
    AccountStatus,
    IdentityAuditEventType,
    MfaAssuranceLevel,
    SignOutScope,
)

_CSRF_HMAC_DOMAIN = b"jjenga-session-csrf-v1"


def generate_opaque_token() -> str:
    """Generate a 256-bit cryptographically random URL-safe token."""
    return secrets.token_urlsafe(32)


def hash_token(token: str) -> str:
    """Compute the canonical SHA-256 hex digest of an opaque token."""
    return hashlib.sha256(token.strip().encode("utf-8")).hexdigest()


def derive_session_csrf_token(raw_session_token: str) -> str:
    """Derive the unforgeable CSRF token bound to a specific opaque session token.

    Only the SHA-256 digest of this derived token is stored in PostgreSQL
    (csrf_token_hash). Rotating the session token automatically rotates the
    CSRF token.
    """
    return hmac.new(
        raw_session_token.strip().encode("utf-8"),
        _CSRF_HMAC_DOMAIN,
        hashlib.sha256,
    ).hexdigest()


def verify_token_against_hash(candidate_token: str | None, expected_hash: str | None) -> bool:
    """Constant-time verification of a plaintext token against its stored SHA-256 hex digest."""
    if not candidate_token or not expected_hash:
        return False
    cleaned_candidate = candidate_token.strip()
    cleaned_expected = expected_hash.strip()
    if not cleaned_candidate or len(cleaned_expected) != 64:
        return False
    actual_hash = hash_token(cleaned_candidate)
    return secrets.compare_digest(actual_hash, cleaned_expected)


def hash_client_identifier(value: str) -> str:
    """Hash an email or IP address for privacy-preserving rate-limit and audit keys."""
    return hashlib.sha256(value.strip().lower().encode("utf-8")).hexdigest()


@dataclass(frozen=True)
class AuthenticatedSessionResult:
    """Result of establishing, resolving, or rotating an authenticated session."""

    context: ResolvedUserContext
    raw_session_token: str
    raw_csrf_token: str


@dataclass(frozen=True)
class SignInCommand:
    """Input for password-based sign-in."""

    email: str
    password: str
    csrf_header_token: str | None
    csrf_cookie_hash: str | None
    client_ip: str
    user_agent: str | None
    request_id: str | None
    idle_timeout_seconds: int
    absolute_timeout_seconds: int
    rate_limit: int
    rate_window_seconds: int
    is_aborted: Callable[[], Awaitable[bool]] | None = None


class SignInUseCase:
    """Authenticate credentials via Supabase Auth and establish a revocable LMS session."""

    def __init__(
        self,
        provider: IdentityProviderPort,
        repository: IdentityRepositoryPort,
        cipher: TokenCipherPort,
        rate_limiter: AuthRateLimiterPort,
    ) -> None:
        self._provider = provider
        self._repository = repository
        self._cipher = cipher
        self._rate_limiter = rate_limiter

    async def execute(self, command: SignInCommand) -> AuthenticatedSessionResult:
        # 1. Enforce pre-session CSRF token match (defends against Login CSRF).
        if not verify_token_against_hash(command.csrf_header_token, command.csrf_cookie_hash):
            raise CsrfValidationError()

        normalized_email = command.email.strip().lower()
        email_key = f"signin:acct:{hash_client_identifier(normalized_email)}"
        ip_hash = hash_client_identifier(command.client_ip or "unknown")
        ip_key = f"signin:ip:{ip_hash}"

        # 2. Enforce shared rate limits concurrently. Classroom networks share a public IP, so the
        # network bucket allows 3x the per-identity limit while the per-account bucket
        # enforces the strict threshold.
        if command.rate_limit > 0:
            acct_retry, ip_retry = await asyncio.gather(
                self._rate_limiter.check_and_increment(
                    email_key,
                    limit=command.rate_limit,
                    window_seconds=command.rate_window_seconds,
                ),
                self._rate_limiter.check_and_increment(
                    ip_key,
                    limit=command.rate_limit * 3,
                    window_seconds=command.rate_window_seconds,
                ),
            )
            if acct_retry is not None:
                raise AuthRateLimitExceededError(acct_retry)
            if ip_retry is not None:
                raise AuthRateLimitExceededError(ip_retry)

        # Abort check before calling upstream provider
        if command.is_aborted and await command.is_aborted():
            raise ClientDisconnectedError()

        # 3. Verify credentials with the identity provider and validate the JWT.
        try:
            provider_session = await self._provider.sign_in_with_password(
                email=normalized_email,
                password=command.password,
            )
        except InvalidCredentialsError:
            raise

        # Abort check before creating database session to prevent orphaned sessions
        if command.is_aborted and await command.is_aborted():
            raise ClientDisconnectedError()

        # 4. Generate opaque session token and derived session-bound CSRF token.
        raw_session_token = generate_opaque_token()
        raw_csrf_token = derive_session_csrf_token(raw_session_token)
        now = await self._repository.get_current_time()
        idle_expires_at = now + timedelta(seconds=command.idle_timeout_seconds)
        absolute_expires_at = now + timedelta(seconds=command.absolute_timeout_seconds)
        if idle_expires_at > absolute_expires_at:
            idle_expires_at = absolute_expires_at

        new_session = NewSessionRecord(
            token_hash=hash_token(raw_session_token),
            csrf_token_hash=hash_token(raw_csrf_token),
            supabase_user_id=provider_session.supabase_user_id,
            aal=provider_session.aal,
            mfa_verified_at=(now if provider_session.aal == MfaAssuranceLevel.AAL2 else None),
            encrypted_access_token=self._cipher.encrypt(provider_session.access_token),
            encrypted_refresh_token=self._cipher.encrypt(provider_session.refresh_token),
            provider_token_expires_at=provider_session.expires_at,
            idle_expires_at=idle_expires_at,
            absolute_expires_at=absolute_expires_at,
            ip_hash=ip_hash,
            user_agent_summary=(command.user_agent.strip()[:255] if command.user_agent else None),
            request_id=command.request_id,
        )

        # 5. Sync account state (creating pending_approval if unmapped, rejecting if revoked)
        # and persist the new session + audit events atomically.
        account, roles, session = await self._repository.sync_account_and_create_session(
            provider_session=provider_session,
            new_session=new_session,
        )

        return AuthenticatedSessionResult(
            context=ResolvedUserContext(
                account=account,
                roles=roles,
                session=session,
                mfa_enrolled=provider_session.mfa_enrolled,
                totp_factor_id=provider_session.totp_factor_id,
            ),
            raw_session_token=raw_session_token,
            raw_csrf_token=raw_csrf_token,
        )


@dataclass(frozen=True)
class EnrolMfaTotpCommand:
    """Input for enrolling a TOTP authenticator factor."""

    current: AuthenticatedSessionResult
    friendly_name: str
    csrf_header_token: str | None
    request_id: str | None
    rate_limit: int
    rate_window_seconds: int


class EnrolMfaTotpUseCase:
    """Enrol a new TOTP factor in Supabase Auth for an authenticated user."""

    def __init__(
        self,
        provider: IdentityProviderPort,
        repository: IdentityRepositoryPort,
        cipher: TokenCipherPort,
        rate_limiter: AuthRateLimiterPort,
    ) -> None:
        self._provider = provider
        self._repository = repository
        self._cipher = cipher
        self._rate_limiter = rate_limiter

    async def execute(self, command: EnrolMfaTotpCommand) -> ProviderTotpEnrolment:
        session = command.current.context.session
        account = command.current.context.account

        if not verify_token_against_hash(command.csrf_header_token, session.csrf_token_hash):
            raise CsrfValidationError()

        if account.status == AccountStatus.REVOKED:
            raise AccountRevokedError()
        if account.status == AccountStatus.SUSPENDED:
            raise AccountSuspendedError()

        if command.rate_limit > 0:
            retry_after = await self._rate_limiter.check_and_increment(
                f"mfa:enrol:{account.id}",
                limit=command.rate_limit,
                window_seconds=command.rate_window_seconds,
            )
            if retry_after is not None:
                raise AuthRateLimitExceededError(retry_after)

        access_token = self._cipher.decrypt(session.encrypted_access_token)
        enrolment = await self._provider.enrol_totp(
            access_token=access_token,
            friendly_name=command.friendly_name.strip() or "Jjenga Code Authenticator",
        )
        await self._repository.record_audit_event(
            event_type=IdentityAuditEventType.MFA_ENROLLED,
            actor_account_id=account.id,
            target_account_id=account.id,
            session_id=session.id,
            request_id=command.request_id,
            detail={"factor_id": enrolment.factor_id},
        )
        return enrolment


@dataclass(frozen=True)
class VerifyMfaTotpCommand:
    """Input for challenging and verifying a TOTP factor code."""

    current: AuthenticatedSessionResult
    factor_id: str
    code: str
    csrf_header_token: str | None
    client_ip: str
    user_agent: str | None
    request_id: str | None
    idle_timeout_seconds: int
    rate_limit: int
    rate_window_seconds: int


class VerifyMfaTotpUseCase:
    """Verify a TOTP code with Supabase Auth, elevate session assurance to aal2,
    and rotate the session and CSRF tokens.
    """

    def __init__(
        self,
        provider: IdentityProviderPort,
        repository: IdentityRepositoryPort,
        cipher: TokenCipherPort,
        rate_limiter: AuthRateLimiterPort,
    ) -> None:
        self._provider = provider
        self._repository = repository
        self._cipher = cipher
        self._rate_limiter = rate_limiter

    async def execute(self, command: VerifyMfaTotpCommand) -> AuthenticatedSessionResult:
        old_session = command.current.context.session
        account = command.current.context.account

        if not verify_token_against_hash(command.csrf_header_token, old_session.csrf_token_hash):
            raise CsrfValidationError()

        if account.status == AccountStatus.REVOKED:
            raise AccountRevokedError()
        if account.status == AccountStatus.SUSPENDED:
            raise AccountSuspendedError()

        if command.rate_limit > 0:
            retry_after = await self._rate_limiter.check_and_increment(
                f"mfa:verify:{account.id}",
                limit=command.rate_limit,
                window_seconds=command.rate_window_seconds,
            )
            if retry_after is not None:
                raise AuthRateLimitExceededError(retry_after)

        access_token = self._cipher.decrypt(old_session.encrypted_access_token)
        try:
            upgraded_provider = await self._provider.verify_totp(
                access_token=access_token,
                factor_id=command.factor_id.strip(),
                code=command.code.strip(),
            )
        except MfaVerificationFailedError:
            await self._repository.record_audit_event(
                event_type=IdentityAuditEventType.MFA_FAILED,
                actor_account_id=account.id,
                target_account_id=account.id,
                session_id=old_session.id,
                request_id=command.request_id,
                detail={"factor_id": command.factor_id.strip()},
            )
            raise

        # Server-side assurance check: never trust client flags; require verified aal2.
        if upgraded_provider.aal != MfaAssuranceLevel.AAL2:
            await self._repository.record_audit_event(
                event_type=IdentityAuditEventType.MFA_FAILED,
                actor_account_id=account.id,
                target_account_id=account.id,
                session_id=old_session.id,
                request_id=command.request_id,
                detail={"reason": "provider_did_not_issue_aal2"},
            )
            raise MfaVerificationFailedError(
                "Multi-factor assurance elevation could not be verified."
            )

        # Rotate session token and CSRF token upon privilege elevation (aal1 -> aal2).
        raw_session_token = generate_opaque_token()
        raw_csrf_token = derive_session_csrf_token(raw_session_token)
        now = await self._repository.get_current_time()
        idle_expires_at = min(
            now + timedelta(seconds=command.idle_timeout_seconds),
            old_session.absolute_expires_at,
        )

        new_session = NewSessionRecord(
            token_hash=hash_token(raw_session_token),
            csrf_token_hash=hash_token(raw_csrf_token),
            supabase_user_id=account.supabase_user_id,
            aal=MfaAssuranceLevel.AAL2,
            mfa_verified_at=now,
            encrypted_access_token=self._cipher.encrypt(upgraded_provider.access_token),
            encrypted_refresh_token=self._cipher.encrypt(upgraded_provider.refresh_token),
            provider_token_expires_at=upgraded_provider.expires_at,
            idle_expires_at=idle_expires_at,
            absolute_expires_at=old_session.absolute_expires_at,
            ip_hash=hash_client_identifier(command.client_ip or "unknown"),
            user_agent_summary=(command.user_agent.strip()[:255] if command.user_agent else None),
            rotated_from_session_id=old_session.id,
            request_id=command.request_id,
        )

        updated_account, roles, rotated_session = await self._repository.rotate_session_for_mfa(
            old_session=old_session,
            new_session=new_session,
        )

        return AuthenticatedSessionResult(
            context=ResolvedUserContext(
                account=updated_account,
                roles=roles,
                session=rotated_session,
                mfa_enrolled=True,
                totp_factor_id=command.factor_id.strip(),
            ),
            raw_session_token=raw_session_token,
            raw_csrf_token=raw_csrf_token,
        )


@dataclass(frozen=True)
class SignOutCommand:
    """Input for revoking the current session or all sessions for the account."""

    current: AuthenticatedSessionResult
    scope: SignOutScope
    csrf_header_token: str | None
    request_id: str | None


class SignOutUseCase:
    """Revoke local LMS session(s) before invoking Supabase sign-out."""

    def __init__(
        self,
        provider: IdentityProviderPort,
        repository: IdentityRepositoryPort,
        cipher: TokenCipherPort,
    ) -> None:
        self._provider = provider
        self._repository = repository
        self._cipher = cipher

    async def execute(self, command: SignOutCommand) -> int:
        session = command.current.context.session
        account = command.current.context.account

        if not verify_token_against_hash(command.csrf_header_token, session.csrf_token_hash):
            raise CsrfValidationError()

        # 1. Revoke local application session(s) in PostgreSQL first so subsequent
        # requests are immediately blocked even if the external provider call fails.
        revoked_count = await self._repository.revoke_sessions(
            session_id=session.id,
            token_hash=session.token_hash,
            account_id=account.id,
            scope=command.scope,
            reason=f"user_sign_out_{command.scope.value}",
            request_id=command.request_id,
        )

        # 2. Best-effort provider sign-out with matching scope (local vs global).
        try:
            access_token = self._cipher.decrypt(session.encrypted_access_token)
            await self._provider.sign_out(
                access_token=access_token,
                scope=command.scope,
            )
        except (AuthServiceUnavailableError, InvalidCredentialsError):
            # Local session is already revoked; do not fail logout if provider is unreachable
            # or the provider token was already revoked.
            pass

        return revoked_count
