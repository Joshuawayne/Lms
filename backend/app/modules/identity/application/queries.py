"""Query use cases for resolving current-user context and protected portal entry.

Validates opaque session cookies, enforces idle and absolute expiry, coordinates
concurrent server-side provider token refreshes, verifies provider-side identity
standing, and enforces administrator role and MFA assurance (aal2).
"""

from __future__ import annotations

import uuid
from datetime import datetime

from app.modules.identity.application.commands import (
    AuthenticatedSessionResult,
    derive_session_csrf_token,
    hash_token,
    verify_token_against_hash,
)
from app.modules.identity.application.errors import (
    AccountPendingApprovalError,
    AccountRevokedError,
    AccountSuspendedError,
    CsrfValidationError,
    EmailVerificationRequiredError,
    InsufficientRoleError,
    InvalidCredentialsError,
    MfaRequiredError,
    UnauthenticatedError,
)
from app.modules.identity.application.ports import (
    IdentityProviderPort,
    IdentityRepositoryPort,
    ProviderAuthenticatedSession,
    TokenCipherPort,
)
from app.modules.identity.domain.entities import (
    Account,
    ApplicationSession,
    ResolvedUserContext,
)
from app.modules.identity.domain.values import (
    AccountStatus,
    MfaAssuranceLevel,
    PortalRole,
    SignOutScope,
)


class ResolveCurrentUserUseCase:
    """Resolve and validate the current session, refreshing provider tokens when needed."""

    def __init__(
        self,
        provider: IdentityProviderPort,
        repository: IdentityRepositoryPort,
        cipher: TokenCipherPort,
    ) -> None:
        self._provider = provider
        self._repository = repository
        self._cipher = cipher

    async def _resolve_provider_state(
        self,
        *,
        session: ApplicationSession,
        token_hash: str,
        account_id: uuid.UUID,
        now: datetime,
        request_id: str | None,
    ) -> tuple[ApplicationSession, ProviderAuthenticatedSession]:
        if session.needs_provider_refresh(now):
            try:
                return await self._repository.coordinate_provider_refresh(
                    session_id=session.id,
                    token_hash=token_hash,
                    account_id=account_id,
                    expected_generation=session.provider_refresh_generation,
                    now=now,
                    cipher=self._cipher,
                    refresh_fn=lambda rt: self._provider.refresh_session(refresh_token=rt),
                    request_id=request_id,
                )
            except (InvalidCredentialsError, UnauthenticatedError) as err:
                await self._repository.revoke_sessions(
                    session_id=session.id,
                    token_hash=token_hash,
                    account_id=account_id,
                    scope=SignOutScope.LOCAL,
                    reason="provider_refresh_rejected",
                    request_id=request_id,
                )
                raise UnauthenticatedError(
                    "Your authentication session is no longer valid. Please sign in again."
                ) from err

        access_token = self._cipher.decrypt(session.encrypted_access_token)
        refresh_token = self._cipher.decrypt(session.encrypted_refresh_token)
        try:
            provider_state = await self._provider.get_user_and_factors(
                access_token=access_token,
                refresh_token=refresh_token,
            )
            return session, provider_state
        except (InvalidCredentialsError, UnauthenticatedError) as err:
            await self._repository.revoke_sessions(
                session_id=session.id,
                token_hash=token_hash,
                account_id=account_id,
                scope=SignOutScope.LOCAL,
                reason="provider_identity_revoked",
                request_id=request_id,
            )
            raise UnauthenticatedError(
                "Your authentication session was ended. Please sign in again."
            ) from err

    async def _reconcile_provider_facts(
        self,
        *,
        account: Account,
        session: ApplicationSession,
        token_hash: str,
        provider_state: ProviderAuthenticatedSession,
        request_id: str | None,
    ) -> tuple[Account, ApplicationSession]:
        if (
            provider_state.supabase_user_id != account.supabase_user_id
            or provider_state.supabase_user_id != session.supabase_user_id
        ):
            await self._repository.revoke_sessions(
                session_id=session.id,
                token_hash=token_hash,
                account_id=account.id,
                scope=SignOutScope.LOCAL,
                reason="identity_continuity_violation",
                request_id=request_id,
            )
            raise UnauthenticatedError("Identity continuity violation. Please sign in again.")

        if account.email_verified != provider_state.email_verified:
            account = await self._repository.update_account_email_verified(
                account_id=account.id,
                email_verified=provider_state.email_verified,
            )

        if (provider_state.aal == MfaAssuranceLevel.AAL1 or not provider_state.mfa_enrolled) and (
            session.aal != MfaAssuranceLevel.AAL1 or session.mfa_verified_at is not None
        ):
            session = await self._repository.demote_session_assurance(
                session_id=session.id,
                token_hash=token_hash,
                aal=MfaAssuranceLevel.AAL1,
            )

        return account, session

    async def execute(
        self,
        *,
        raw_session_token: str | None,
        idle_timeout_seconds: int,
        request_id: str | None = None,
    ) -> AuthenticatedSessionResult:
        if not raw_session_token or not raw_session_token.strip():
            raise UnauthenticatedError()

        cleaned_token = raw_session_token.strip()
        token_hash = hash_token(cleaned_token)

        found = await self._repository.get_session_context_by_token_hash(token_hash)
        if found is None:
            raise UnauthenticatedError()

        account, roles, session = found
        now = await self._repository.get_current_time()

        # 1. Enforce server-side idle and absolute session expiry.
        if session.is_expired(now):
            await self._repository.revoke_sessions(
                session_id=session.id,
                token_hash=token_hash,
                account_id=account.id,
                scope=SignOutScope.LOCAL,
                reason="session_expired",
                request_id=request_id,
            )
            raise UnauthenticatedError("Your session has expired. Please sign in again.")

        # 2. Enforce authoritative LMS revocation immediately.
        if account.status == AccountStatus.REVOKED:
            await self._repository.revoke_sessions(
                session_id=session.id,
                token_hash=token_hash,
                account_id=account.id,
                scope=SignOutScope.GLOBAL,
                reason="account_revoked",
                request_id=request_id,
            )
            raise AccountRevokedError()

        # 3. Coordinate server-side provider token refresh or verify provider standing.
        session, provider_state = await self._resolve_provider_state(
            session=session,
            token_hash=token_hash,
            account_id=account.id,
            now=now,
            request_id=request_id,
        )

        # 4. Enforce identity continuity and reconcile fresh provider facts before authorization.
        account, session = await self._reconcile_provider_facts(
            account=account,
            session=session,
            token_hash=token_hash,
            provider_state=provider_state,
            request_id=request_id,
        )

        # 5. Slide idle expiry forward within the absolute session lifetime.
        renewed_idle = session.next_idle_expiry(now, idle_timeout_seconds)
        touched = await self._repository.touch_session(
            session_id=session.id,
            token_hash=token_hash,
            now=now,
            idle_expires_at=renewed_idle,
        )
        if touched is None:
            raise UnauthenticatedError("Your authentication session is no longer active.")
        session = touched

        context = ResolvedUserContext(
            account=account,
            roles=roles,
            session=session,
            mfa_enrolled=provider_state.mfa_enrolled,
            totp_factor_id=provider_state.totp_factor_id,
        )
        return AuthenticatedSessionResult(
            context=context,
            raw_session_token=cleaned_token,
            raw_csrf_token=derive_session_csrf_token(cleaned_token),
        )


class AuthorizeAdminPortalEntryUseCase:
    """Verify that the resolved actor is an approved, active administrator with aal2 MFA."""

    def execute(self, context: ResolvedUserContext) -> ResolvedUserContext:
        account = context.account
        if account.status == AccountStatus.REVOKED:
            raise AccountRevokedError()
        if account.status == AccountStatus.SUSPENDED:
            raise AccountSuspendedError()
        if not account.email_verified:
            raise EmailVerificationRequiredError()
        if account.status == AccountStatus.PENDING_APPROVAL or not context.active_roles:
            raise AccountPendingApprovalError()
        if not context.has_administrator_role:
            raise InsufficientRoleError(PortalRole.ADMINISTRATOR.value)
        if (
            context.session.aal != MfaAssuranceLevel.AAL2
            or context.session.mfa_verified_at is None
            or not context.mfa_enrolled
        ):
            raise MfaRequiredError()
        return context


class AuthorizePortalCapabilityUseCase:
    """Verify active account standing, MFA assurance, capability scope, and optional CSRF."""

    def execute(
        self,
        context: ResolvedUserContext,
        *,
        required_capabilities: tuple[str, ...],
        csrf_header_token: str | None = None,
        require_csrf: bool = False,
    ) -> ResolvedUserContext:
        if require_csrf and not verify_token_against_hash(
            csrf_header_token, context.session.csrf_token_hash
        ):
            raise CsrfValidationError()

        account = context.account
        if account.status == AccountStatus.REVOKED:
            raise AccountRevokedError()
        if account.status == AccountStatus.SUSPENDED:
            raise AccountSuspendedError()
        if not account.email_verified:
            raise EmailVerificationRequiredError()
        if account.status == AccountStatus.PENDING_APPROVAL or not context.active_roles:
            raise AccountPendingApprovalError()

        granted = set(context.allowed_capabilities)
        matching_capabilities = [cap for cap in required_capabilities if cap in granted]
        if not matching_capabilities:
            needs_admin = any(cap.startswith("admin:") for cap in required_capabilities)
            primary_role = (
                PortalRole.ADMINISTRATOR.value
                if needs_admin
                else (
                    PortalRole.PARENT.value
                    if any(cap.startswith("parent:") for cap in required_capabilities)
                    else (
                        PortalRole.TEACHER.value
                        if any(cap.startswith("teacher:") for cap in required_capabilities)
                        else PortalRole.LEARNER.value
                    )
                )
            )
            raise InsufficientRoleError(primary_role)

        admin_matching = [cap for cap in matching_capabilities if cap.startswith("admin:")]
        if admin_matching:
            if not context.has_administrator_role:
                raise InsufficientRoleError(PortalRole.ADMINISTRATOR.value)
            if (
                context.session.aal != MfaAssuranceLevel.AAL2
                or context.session.mfa_verified_at is None
                or not context.mfa_enrolled
            ):
                raise MfaRequiredError()

            global_admin_capabilities = {
                "admin:accounts:read",
                "admin:accounts:attach",
                "admin:people:read",
                "admin:people:write",
                "admin:authority:verify",
                "admin:applications:match",
                "admin:classes:read",
                "admin:classes:write",
                "admin:enrolments:write",
                "admin:attendance:write",
                "admin:reports:review",
            }
            if (
                any(cap in global_admin_capabilities for cap in admin_matching)
                and not context.has_global_administrator_role
            ):
                raise InsufficientRoleError(PortalRole.ADMINISTRATOR.value)
        elif context.mfa_required and (
            context.session.aal != MfaAssuranceLevel.AAL2
            or context.session.mfa_verified_at is None
            or not context.mfa_enrolled
        ):
            raise MfaRequiredError()

        return context
