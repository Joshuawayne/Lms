"""In-memory and fake identity adapters for fast unit and contract testing.

Honors the exact invariants, state transitions, session rotation, and concurrency
semantics of the production adapters without requiring live external credentials.
"""

from __future__ import annotations

import asyncio
import uuid
from collections.abc import Awaitable, Callable
from dataclasses import dataclass, replace
from datetime import UTC, datetime, timedelta

from app.modules.identity.application.errors import (
    AccountRevokedError,
    AccountSuspendedError,
    AuthServiceUnavailableError,
    IdentityEmailTakenError,
    InvalidCredentialsError,
    MfaVerificationFailedError,
    UnauthenticatedError,
)
from app.modules.identity.application.ports import (
    AuthRateLimiterPort,
    IdentityProviderPort,
    IdentityRepositoryPort,
    NewSessionRecord,
    ProviderAuthenticatedSession,
    ProviderTotpEnrolment,
    TokenCipherPort,
)
from app.modules.identity.domain.entities import (
    Account,
    ApplicationSession,
    RoleAssignment,
)
from app.modules.identity.domain.values import (
    AccountStatus,
    IdentityAuditEventType,
    MfaAssuranceLevel,
    PortalRole,
    RoleAssignmentStatus,
    SessionStatus,
    SignOutScope,
)


class ReversibleTestCipher(TokenCipherPort):
    """Deterministic test cipher that prefixes and reverses bytes to prove encryption boundaries."""

    def encrypt(self, plaintext: str) -> bytes:
        return b"enc:" + plaintext.encode("utf-8")[::-1]

    def decrypt(self, ciphertext: bytes) -> str:
        if not ciphertext.startswith(b"enc:"):
            raise UnauthenticatedError()
        return ciphertext[4:][::-1].decode("utf-8")


@dataclass
class FakeProviderUser:
    """Synthetic provider identity registered in FakeIdentityProvider."""

    supabase_user_id: uuid.UUID
    email: str
    password: str
    email_verified: bool = True
    display_name: str | None = None
    mfa_enrolled: bool = False
    totp_factor_id: str | None = None
    totp_secret: str = "JBSWY3DPEHPK3PXP"
    valid_totp_code: str = "123456"
    revoked_or_banned: bool = False


class FakeIdentityProvider(IdentityProviderPort):
    """Configurable in-memory implementation of IdentityProviderPort."""

    def __init__(self, clock: Callable[[], datetime] | None = None) -> None:
        self._clock = clock or (lambda: datetime.now(tz=UTC))
        self.users_by_email: dict[str, FakeProviderUser] = {}
        self.users_by_id: dict[uuid.UUID, FakeProviderUser] = {}
        self.active_access_tokens: dict[str, tuple[uuid.UUID, MfaAssuranceLevel, datetime]] = {}
        self.active_refresh_tokens: dict[str, tuple[uuid.UUID, MfaAssuranceLevel]] = {}
        self.sign_out_calls: list[tuple[str, SignOutScope]] = []
        self.refresh_call_count: int = 0
        self.simulate_sign_out_failure: bool = False
        self._token_seq: int = 0

    def register_user(self, user: FakeProviderUser) -> FakeProviderUser:
        normalized = user.email.strip().lower()
        user.email = normalized
        self.users_by_email[normalized] = user
        self.users_by_id[user.supabase_user_id] = user
        return user

    async def create_password_user(
        self, *, email: str, password: str, display_name: str
    ) -> uuid.UUID:
        normalized = email.strip().lower()
        if normalized in self.users_by_email:
            raise IdentityEmailTakenError()
        user = FakeProviderUser(
            supabase_user_id=uuid.uuid4(),
            email=normalized,
            password=password,
            display_name=display_name,
        )
        self.register_user(user)
        return user.supabase_user_id

    async def delete_user(self, supabase_user_id: uuid.UUID) -> None:
        user = self.users_by_id.pop(supabase_user_id, None)
        if user is not None:
            self.users_by_email.pop(user.email, None)

    async def update_user_password(self, supabase_user_id: uuid.UUID, password: str) -> None:
        user = self.users_by_id[supabase_user_id]
        user.password = password

    def _issue_session(
        self,
        user: FakeProviderUser,
        aal: MfaAssuranceLevel,
        *,
        ttl_seconds: int = 3600,
    ) -> ProviderAuthenticatedSession:
        self._token_seq += 1
        access = f"access-{user.supabase_user_id}-{aal.value}-{self._token_seq}"
        refresh = f"refresh-{user.supabase_user_id}-{aal.value}-{self._token_seq}"
        expires_at = self._clock() + timedelta(seconds=ttl_seconds)
        self.active_access_tokens[access] = (user.supabase_user_id, aal, expires_at)
        self.active_refresh_tokens[refresh] = (user.supabase_user_id, aal)
        return ProviderAuthenticatedSession(
            supabase_user_id=user.supabase_user_id,
            email=user.email,
            email_verified=user.email_verified,
            display_name=user.display_name,
            access_token=access,
            refresh_token=refresh,
            expires_at=expires_at,
            aal=aal,
            mfa_enrolled=user.mfa_enrolled,
            totp_factor_id=user.totp_factor_id,
        )

    async def sign_in_with_password(
        self, *, email: str, password: str
    ) -> ProviderAuthenticatedSession:
        user = self.users_by_email.get(email.strip().lower())
        if user is None or user.password != password or user.revoked_or_banned:
            raise InvalidCredentialsError()
        return self._issue_session(user, MfaAssuranceLevel.AAL1)

    async def get_user_and_factors(
        self, *, access_token: str, refresh_token: str
    ) -> ProviderAuthenticatedSession:
        token_info = self.active_access_tokens.get(access_token)
        if token_info is None and access_token.startswith("access-"):
            try:
                head, aal_str, _ = access_token.rsplit("-", 2)
                uid = uuid.UUID(head.removeprefix("access-"))
                aal = MfaAssuranceLevel(aal_str)
                user = self.users_by_id.get(uid)
                if user is None:
                    user = FakeProviderUser(
                        supabase_user_id=uid,
                        email=f"user-{uid.hex[:6]}@example.com",
                        password="FakePass!2026",
                        email_verified=True,
                        mfa_enrolled=True,
                    )
                    self.register_user(user)
                token_info = (uid, aal, self._clock() + timedelta(hours=8))
            except Exception:
                pass
        if token_info is None:
            raise InvalidCredentialsError()
        user_id, aal, expires_at = token_info
        user = self.users_by_id.get(user_id)
        if user is None or user.revoked_or_banned:
            raise InvalidCredentialsError()
        return ProviderAuthenticatedSession(
            supabase_user_id=user.supabase_user_id,
            email=user.email,
            email_verified=user.email_verified,
            display_name=user.display_name,
            access_token=access_token,
            refresh_token=refresh_token,
            expires_at=expires_at,
            aal=aal,
            mfa_enrolled=user.mfa_enrolled,
            totp_factor_id=user.totp_factor_id,
        )

    async def refresh_session(self, *, refresh_token: str) -> ProviderAuthenticatedSession:
        await asyncio.sleep(0)
        self.refresh_call_count += 1
        token_info = self.active_refresh_tokens.pop(refresh_token, None)
        if token_info is None:
            raise InvalidCredentialsError()
        user_id, aal = token_info
        user = self.users_by_id.get(user_id)
        if user is None or user.revoked_or_banned:
            raise InvalidCredentialsError()
        return self._issue_session(user, aal)

    async def enrol_totp(self, *, access_token: str, friendly_name: str) -> ProviderTotpEnrolment:
        token_info = self.active_access_tokens.get(access_token)
        if token_info is None:
            raise InvalidCredentialsError()
        user_id, _, _ = token_info
        user = self.users_by_id.get(user_id)
        if user is None or user.revoked_or_banned:
            raise InvalidCredentialsError()
        factor_id = user.totp_factor_id or str(uuid.uuid4())
        user.totp_factor_id = factor_id
        return ProviderTotpEnrolment(
            factor_id=factor_id,
            friendly_name=friendly_name,
            qr_code="data:image/svg+xml;utf-8,<svg xmlns='http://www.w3.org/2000/svg'></svg>",
            secret=user.totp_secret,
            uri=f"otpauth://totp/JjengaCode:{user.email}?secret={user.totp_secret}&issuer=JjengaCode",
        )

    async def verify_totp(
        self, *, access_token: str, factor_id: str, code: str
    ) -> ProviderAuthenticatedSession:
        token_info = self.active_access_tokens.get(access_token)
        if token_info is None:
            raise InvalidCredentialsError()
        user_id, _, _ = token_info
        user = self.users_by_id.get(user_id)
        if user is None or user.revoked_or_banned:
            raise InvalidCredentialsError()
        if user.totp_factor_id != factor_id or code != user.valid_totp_code:
            raise MfaVerificationFailedError()
        user.mfa_enrolled = True
        return self._issue_session(user, MfaAssuranceLevel.AAL2)

    async def sign_out(self, *, access_token: str, scope: SignOutScope) -> None:
        if self.simulate_sign_out_failure:
            raise AuthServiceUnavailableError("Simulated upstream provider outage during logout.")
        self.sign_out_calls.append((access_token, scope))
        token_info = self.active_access_tokens.pop(access_token, None)
        if scope == SignOutScope.GLOBAL and token_info is not None:
            target_uid = token_info[0]
            self.active_access_tokens = {
                k: v for k, v in self.active_access_tokens.items() if v[0] != target_uid
            }
            self.active_refresh_tokens = {
                k: v for k, v in self.active_refresh_tokens.items() if v[0] != target_uid
            }


class InMemoryAuthRateLimiter(AuthRateLimiterPort):
    """In-memory implementation of AuthRateLimiterPort for unit and contract tests."""

    def __init__(self, clock: Callable[[], datetime] | None = None) -> None:
        self._clock = clock or (lambda: datetime.now(tz=UTC))
        self._buckets: dict[str, tuple[datetime, int]] = {}

    async def check_and_increment(
        self,
        bucket_key: str,
        *,
        limit: int,
        window_seconds: int,
    ) -> int | None:
        if limit <= 0:
            return None
        now = self._clock()
        entry = self._buckets.get(bucket_key)
        window = timedelta(seconds=window_seconds)
        if entry is None or (now - entry[0]) >= window:
            self._buckets[bucket_key] = (now, 1)
            return None
        started_at, count = entry
        new_count = count + 1
        self._buckets[bucket_key] = (started_at, new_count)
        if new_count > limit:
            remaining = int((started_at + window - now).total_seconds()) + 1
            return max(1, remaining)
        return None


class InMemoryIdentityRepository(IdentityRepositoryPort):
    """In-memory implementation of IdentityRepositoryPort with async row lock simulation."""

    def __init__(self, clock: Callable[[], datetime] | None = None) -> None:
        self._clock = clock or (lambda: datetime.now(tz=UTC))
        self.accounts: dict[uuid.UUID, Account] = {}
        self.accounts_by_supabase_id: dict[uuid.UUID, uuid.UUID] = {}
        self.roles_by_account: dict[uuid.UUID, list[RoleAssignment]] = {}
        self.sessions_by_id: dict[uuid.UUID, ApplicationSession] = {}
        self.sessions_by_token_hash: dict[str, uuid.UUID] = {}
        self.audit_events: list[dict[str, object]] = []
        self._refresh_locks: dict[uuid.UUID, asyncio.Lock] = {}
        self.simulate_db_failure: bool = False

    def seed_account(
        self,
        *,
        supabase_user_id: uuid.UUID,
        email: str,
        status: AccountStatus = AccountStatus.PENDING_APPROVAL,
        email_verified: bool = True,
        guardian_verified: bool = False,
        display_name: str | None = None,
        roles: tuple[PortalRole, ...] = (),
    ) -> Account:
        now = self._clock()
        account_id = uuid.uuid4()
        account = Account(
            id=account_id,
            supabase_user_id=supabase_user_id,
            email=email.strip().lower(),
            email_verified=email_verified,
            guardian_verified=guardian_verified,
            display_name=display_name,
            status=status,
            approved_at=now if status == AccountStatus.ACTIVE else None,
            suspended_reason=None,
            created_at=now,
            updated_at=now,
        )
        self.accounts[account_id] = account
        self.accounts_by_supabase_id[supabase_user_id] = account_id
        self.roles_by_account[account_id] = [
            RoleAssignment(
                id=uuid.uuid4(),
                account_id=account_id,
                role=role,
                program_id=None,
                status=RoleAssignmentStatus.ACTIVE,
                assigned_at=now,
            )
            for role in roles
        ]
        return account

    async def get_current_time(self) -> datetime:
        return self._clock()

    async def sync_account_and_create_session(
        self,
        *,
        provider_session: ProviderAuthenticatedSession,
        new_session: NewSessionRecord,
    ) -> tuple[Account, tuple[RoleAssignment, ...], ApplicationSession]:
        now = self._clock()
        existing_id = self.accounts_by_supabase_id.get(provider_session.supabase_user_id)
        if existing_id is None:
            account_id = uuid.uuid4()
            account = Account(
                id=account_id,
                supabase_user_id=provider_session.supabase_user_id,
                email=provider_session.email,
                email_verified=provider_session.email_verified,
                guardian_verified=False,
                display_name=provider_session.display_name,
                status=AccountStatus.PENDING_APPROVAL,
                approved_at=None,
                suspended_reason=None,
                created_at=now,
                updated_at=now,
            )
            self.accounts[account_id] = account
            self.accounts_by_supabase_id[provider_session.supabase_user_id] = account_id
            self.roles_by_account.setdefault(account_id, [])
            await self.record_audit_event(
                event_type=IdentityAuditEventType.ACCOUNT_CREATED_PENDING,
                actor_account_id=account.id,
                target_account_id=account.id,
                session_id=None,
                request_id=new_session.request_id,
                detail={"status": AccountStatus.PENDING_APPROVAL.value},
            )
        else:
            current = self.accounts[existing_id]
            account = replace(
                current,
                email=provider_session.email,
                email_verified=provider_session.email_verified,
                display_name=provider_session.display_name or current.display_name,
                updated_at=now,
            )
            self.accounts[existing_id] = account

        if account.status == AccountStatus.REVOKED:
            await self.record_audit_event(
                event_type=IdentityAuditEventType.SIGN_IN_FAILED,
                actor_account_id=account.id,
                target_account_id=account.id,
                session_id=None,
                request_id=new_session.request_id,
                detail={"reason": "account_revoked"},
            )
            raise AccountRevokedError()

        session_id = uuid.uuid4()
        session = ApplicationSession(
            id=session_id,
            token_hash=new_session.token_hash,
            csrf_token_hash=new_session.csrf_token_hash,
            account_id=account.id,
            supabase_user_id=new_session.supabase_user_id,
            aal=new_session.aal,
            mfa_verified_at=new_session.mfa_verified_at,
            encrypted_access_token=new_session.encrypted_access_token,
            encrypted_refresh_token=new_session.encrypted_refresh_token,
            provider_token_expires_at=new_session.provider_token_expires_at,
            provider_refresh_generation=0,
            status=SessionStatus.ACTIVE,
            created_at=now,
            last_activity_at=now,
            idle_expires_at=new_session.idle_expires_at,
            absolute_expires_at=new_session.absolute_expires_at,
            rotated_from_session_id=new_session.rotated_from_session_id,
        )
        self.sessions_by_id[session_id] = session
        self.sessions_by_token_hash[session.token_hash] = session_id

        await self.record_audit_event(
            event_type=IdentityAuditEventType.SIGN_IN_SUCCEEDED,
            actor_account_id=account.id,
            target_account_id=account.id,
            session_id=session.id,
            request_id=new_session.request_id,
            detail={"aal": session.aal.value},
        )
        await self.record_audit_event(
            event_type=IdentityAuditEventType.SESSION_CREATED,
            actor_account_id=account.id,
            target_account_id=account.id,
            session_id=session.id,
            request_id=new_session.request_id,
            detail={"aal": session.aal.value},
        )

        roles = tuple(
            r
            for r in self.roles_by_account.get(account.id, [])
            if r.status == RoleAssignmentStatus.ACTIVE
        )
        return account, roles, session

    async def get_session_context_by_token_hash(
        self, token_hash: str
    ) -> tuple[Account, tuple[RoleAssignment, ...], ApplicationSession] | None:
        session_id = self.sessions_by_token_hash.get(token_hash)
        if session_id is None:
            return None
        session = self.sessions_by_id.get(session_id)
        if session is None or session.status != SessionStatus.ACTIVE:
            return None
        account = self.accounts.get(session.account_id)
        if account is None:
            return None
        roles = tuple(
            r
            for r in self.roles_by_account.get(account.id, [])
            if r.status == RoleAssignmentStatus.ACTIVE
        )
        return account, roles, session

    async def touch_session(
        self,
        *,
        session_id: uuid.UUID,
        token_hash: str,
        now: datetime,
        idle_expires_at: datetime,
    ) -> ApplicationSession | None:
        session = self.sessions_by_id.get(session_id)
        if (
            session is None
            or session.token_hash != token_hash
            or session.status != SessionStatus.ACTIVE
            or session.is_expired(now)
        ):
            return None
        updated = replace(session, last_activity_at=now, idle_expires_at=idle_expires_at)
        self.sessions_by_id[session_id] = updated
        return updated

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
        lock = self._refresh_locks.setdefault(session_id, asyncio.Lock())
        async with lock:
            locked = self.sessions_by_id.get(session_id)
            if (
                locked is None
                or locked.token_hash != token_hash
                or locked.status != SessionStatus.ACTIVE
            ):
                raise UnauthenticatedError()

            account = self.accounts.get(account_id)
            if account is None:
                raise UnauthenticatedError()

            if (
                locked.provider_refresh_generation != expected_generation
                or not locked.needs_provider_refresh(now)
            ):
                return locked, ProviderAuthenticatedSession(
                    supabase_user_id=locked.supabase_user_id,
                    email=account.email,
                    email_verified=account.email_verified,
                    display_name=account.display_name,
                    access_token=cipher.decrypt(locked.encrypted_access_token),
                    refresh_token=cipher.decrypt(locked.encrypted_refresh_token),
                    expires_at=locked.provider_token_expires_at,
                    aal=locked.aal,
                    mfa_enrolled=(
                        locked.aal == MfaAssuranceLevel.AAL2 and locked.mfa_verified_at is not None
                    ),
                )

            refresh_token = cipher.decrypt(locked.encrypted_refresh_token)
            refreshed = await refresh_fn(refresh_token)
            if refreshed.supabase_user_id != locked.supabase_user_id:
                raise UnauthenticatedError("Identity continuity violation during token refresh.")

            new_aal = refreshed.aal if refreshed.aal == MfaAssuranceLevel.AAL1 else locked.aal
            new_mfa_verified_at = (
                None if new_aal == MfaAssuranceLevel.AAL1 else locked.mfa_verified_at
            )

            updated = replace(
                locked,
                encrypted_access_token=cipher.encrypt(refreshed.access_token),
                encrypted_refresh_token=cipher.encrypt(refreshed.refresh_token),
                provider_token_expires_at=refreshed.expires_at,
                provider_refresh_generation=locked.provider_refresh_generation + 1,
                last_activity_at=now,
                aal=new_aal,
                mfa_verified_at=new_mfa_verified_at,
            )
            self.sessions_by_id[session_id] = updated

            if refreshed.email_verified != account.email_verified:
                self.accounts[account_id] = replace(
                    account, email_verified=refreshed.email_verified
                )

            await self.record_audit_event(
                event_type=IdentityAuditEventType.SESSION_REFRESHED,
                actor_account_id=account_id,
                target_account_id=account_id,
                session_id=session_id,
                request_id=request_id,
                detail={"generation": updated.provider_refresh_generation},
            )
            return updated, refreshed

    async def update_account_email_verified(
        self,
        *,
        account_id: uuid.UUID,
        email_verified: bool,
    ) -> Account:
        acc = self.accounts.get(account_id)
        if acc is None:
            raise UnauthenticatedError("Account not found.")
        updated = replace(acc, email_verified=email_verified)
        self.accounts[account_id] = updated
        return updated

    async def demote_session_assurance(
        self,
        *,
        session_id: uuid.UUID,
        token_hash: str,
        aal: MfaAssuranceLevel,
    ) -> ApplicationSession:
        sess = self.sessions_by_id.get(session_id)
        if sess is None or sess.token_hash != token_hash:
            raise UnauthenticatedError("Session not found.")
        updated = replace(sess, aal=aal, mfa_verified_at=None)
        self.sessions_by_id[session_id] = updated
        return updated

    async def rotate_session_for_mfa(
        self,
        *,
        old_session: ApplicationSession,
        new_session: NewSessionRecord,
    ) -> tuple[Account, tuple[RoleAssignment, ...], ApplicationSession]:
        account = self.accounts.get(old_session.account_id)
        if account is None:
            raise UnauthenticatedError("Account not found.")
        if account.status == AccountStatus.REVOKED:
            raise AccountRevokedError()
        if account.status == AccountStatus.SUSPENDED:
            raise AccountSuspendedError()

        current_stored = self.sessions_by_id.get(old_session.id)
        if (
            current_stored is None
            or current_stored.token_hash != old_session.token_hash
            or current_stored.status != SessionStatus.ACTIVE
        ):
            raise UnauthenticatedError(
                "Your authentication session is no longer active or valid for elevation."
            )

        now = self._clock()
        if current_stored.is_expired(now):
            raise UnauthenticatedError("Your authentication session has expired.")

        revoked_old = replace(
            current_stored,
            status=SessionStatus.REVOKED,
            revoked_at=now,
            revoked_reason="rotated_on_mfa",
        )
        self.sessions_by_id[old_session.id] = revoked_old
        if old_session.token_hash in self.sessions_by_token_hash:
            del self.sessions_by_token_hash[old_session.token_hash]

        new_id = uuid.uuid4()
        rotated = ApplicationSession(
            id=new_id,
            token_hash=new_session.token_hash,
            csrf_token_hash=new_session.csrf_token_hash,
            account_id=old_session.account_id,
            supabase_user_id=new_session.supabase_user_id,
            aal=new_session.aal,
            mfa_verified_at=new_session.mfa_verified_at,
            encrypted_access_token=new_session.encrypted_access_token,
            encrypted_refresh_token=new_session.encrypted_refresh_token,
            provider_token_expires_at=new_session.provider_token_expires_at,
            provider_refresh_generation=0,
            status=SessionStatus.ACTIVE,
            created_at=now,
            last_activity_at=now,
            idle_expires_at=new_session.idle_expires_at,
            absolute_expires_at=new_session.absolute_expires_at,
            rotated_from_session_id=old_session.id,
        )
        self.sessions_by_id[new_id] = rotated
        self.sessions_by_token_hash[rotated.token_hash] = new_id

        roles = tuple(
            r
            for r in self.roles_by_account.get(account.id, [])
            if r.status == RoleAssignmentStatus.ACTIVE
        )
        await self.record_audit_event(
            event_type=IdentityAuditEventType.MFA_VERIFIED,
            actor_account_id=account.id,
            target_account_id=account.id,
            session_id=rotated.id,
            request_id=new_session.request_id,
            detail={"aal": MfaAssuranceLevel.AAL2.value},
        )
        await self.record_audit_event(
            event_type=IdentityAuditEventType.SESSION_ROTATED,
            actor_account_id=account.id,
            target_account_id=account.id,
            session_id=rotated.id,
            request_id=new_session.request_id,
            detail={"rotated_from_session_id": str(old_session.id)},
        )
        return account, roles, rotated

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
        if self.simulate_db_failure:
            raise AuthServiceUnavailableError(
                "Simulated database failure during session revocation."
            )
        now = self._clock()
        count = 0
        for sid, sess in self.sessions_by_id.items():
            match = (
                sess.account_id == account_id if scope == SignOutScope.GLOBAL else sid == session_id
            )
            if match and sess.status == SessionStatus.ACTIVE:
                self.sessions_by_id[sid] = replace(
                    sess,
                    status=SessionStatus.REVOKED,
                    revoked_at=now,
                    revoked_reason=reason,
                )
                count += 1
        await self.record_audit_event(
            event_type=IdentityAuditEventType.SESSION_REVOKED,
            actor_account_id=account_id,
            target_account_id=account_id,
            session_id=session_id,
            request_id=request_id,
            detail={"scope": scope.value, "reason": reason, "revoked_count": count},
        )
        return count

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
        self.audit_events.append(
            {
                "event_type": event_type,
                "actor_account_id": actor_account_id,
                "target_account_id": target_account_id,
                "session_id": session_id,
                "request_id": request_id,
                "detail": detail,
            }
        )
