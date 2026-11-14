"""PostgreSQL persistence adapters for the identity and session module.

Operates under the restricted `lms_portal` runtime role with explicit
transaction-local RLS context (`lms.session_token_hash`, `lms.account_id`,
`lms.supabase_user_id`, `lms.rate_limit_key`). Coordinates multi-instance
provider token refreshes via PostgreSQL row-level locks (`SELECT ... FOR UPDATE`).
"""

from __future__ import annotations

import json
import uuid
from collections.abc import Awaitable, Callable, Generator
from contextlib import AbstractAsyncContextManager, contextmanager
from datetime import UTC, datetime
from typing import Any

import psycopg
from psycopg.rows import dict_row

from app.modules.identity.application.errors import (
    AccountRevokedError,
    AccountSuspendedError,
    AuthServiceUnavailableError,
    UnauthenticatedError,
)
from app.modules.identity.application.ports import (
    AuthRateLimiterPort,
    IdentityRepositoryPort,
    NewSessionRecord,
    ProviderAuthenticatedSession,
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

AsyncConnectionFactory = Callable[[], AbstractAsyncContextManager[psycopg.AsyncConnection[Any]]]

_ACCOUNT_COLUMNS = (
    "id, supabase_user_id, email, email_verified, guardian_verified, display_name, "
    "status, approved_at, suspended_reason, created_at, updated_at"
)
_ROLE_COLUMNS = "id, account_id, role, program_id, status, assigned_at"
_SESSION_COLUMNS = (
    "id, token_hash, csrf_token_hash, account_id, supabase_user_id, aal, mfa_verified_at, "
    "encrypted_access_token, encrypted_refresh_token, provider_token_expires_at, "
    "provider_refresh_generation, status, created_at, last_activity_at, idle_expires_at, "
    "absolute_expires_at, revoked_at, revoked_reason, rotated_from_session_id"
)


@contextmanager
def _unavailable_as_auth_error() -> Generator[None]:
    """Translate connectivity and socket failures into retryable 503 auth errors."""
    try:
        yield
    except (psycopg.OperationalError, OSError) as err:
        raise AuthServiceUnavailableError() from err


async def _set_tx_scope(
    cur: psycopg.AsyncCursor[Any],
    *,
    session_token_hash: str | None = None,
    account_id: uuid.UUID | None = None,
    supabase_user_id: uuid.UUID | None = None,
    rate_limit_key: str | None = None,
) -> None:
    """Set transaction-local (is_local = true) RLS variables for lms_portal."""
    if session_token_hash is not None:
        await cur.execute(
            "SELECT set_config('lms.session_token_hash', %(val)s, true)",
            {"val": session_token_hash},
        )
    if account_id is not None:
        await cur.execute(
            "SELECT set_config('lms.account_id', %(val)s, true)",
            {"val": str(account_id)},
        )
    if supabase_user_id is not None:
        await cur.execute(
            "SELECT set_config('lms.supabase_user_id', %(val)s, true)",
            {"val": str(supabase_user_id)},
        )
    if rate_limit_key is not None:
        await cur.execute(
            "SELECT set_config('lms.rate_limit_key', %(val)s, true)",
            {"val": rate_limit_key},
        )


def _row_to_account(row: dict[str, Any]) -> Account:
    return Account(
        id=row["id"],
        supabase_user_id=row["supabase_user_id"],
        email=row["email"],
        email_verified=row["email_verified"],
        guardian_verified=row["guardian_verified"],
        display_name=row["display_name"],
        status=AccountStatus(row["status"]),
        approved_at=row["approved_at"],
        suspended_reason=row["suspended_reason"],
        created_at=row["created_at"],
        updated_at=row["updated_at"],
    )


def _row_to_role(row: dict[str, Any]) -> RoleAssignment:
    return RoleAssignment(
        id=row["id"],
        account_id=row["account_id"],
        role=PortalRole(row["role"]),
        program_id=row["program_id"],
        status=RoleAssignmentStatus(row["status"]),
        assigned_at=row["assigned_at"],
    )


def _row_to_session(row: dict[str, Any]) -> ApplicationSession:
    return ApplicationSession(
        id=row["id"],
        token_hash=row["token_hash"],
        csrf_token_hash=row["csrf_token_hash"],
        account_id=row["account_id"],
        supabase_user_id=row["supabase_user_id"],
        aal=MfaAssuranceLevel(row["aal"]),
        mfa_verified_at=row["mfa_verified_at"],
        encrypted_access_token=bytes(row["encrypted_access_token"]),
        encrypted_refresh_token=bytes(row["encrypted_refresh_token"]),
        provider_token_expires_at=row["provider_token_expires_at"],
        provider_refresh_generation=row["provider_refresh_generation"],
        status=SessionStatus(row["status"]),
        created_at=row["created_at"],
        last_activity_at=row["last_activity_at"],
        idle_expires_at=row["idle_expires_at"],
        absolute_expires_at=row["absolute_expires_at"],
        revoked_at=row["revoked_at"],
        revoked_reason=row["revoked_reason"],
        rotated_from_session_id=row["rotated_from_session_id"],
    )


class PostgresAuthRateLimiter(AuthRateLimiterPort):
    """Shared atomic rate limiter backed by lms.auth_rate_limits."""

    def __init__(self, connection_factory: AsyncConnectionFactory) -> None:
        self._connection_factory = connection_factory

    async def check_and_increment(
        self,
        bucket_key: str,
        *,
        limit: int,
        window_seconds: int,
    ) -> int | None:
        if limit <= 0:
            return None
        with _unavailable_as_auth_error():
            async with (
                self._connection_factory() as conn,
                conn.transaction(),
                conn.cursor(row_factory=dict_row) as cur,
            ):
                await _set_tx_scope(cur, rate_limit_key=bucket_key)
                await cur.execute(
                    """
                    INSERT INTO lms.auth_rate_limits (
                        bucket_key, window_started_at, attempt_count, updated_at
                    ) VALUES (
                        %(bucket_key)s, now(), 1, now()
                    )
                    ON CONFLICT (bucket_key) DO UPDATE
                    SET window_started_at = CASE
                            WHEN now() - lms.auth_rate_limits.window_started_at
                                 >= (%(window_seconds)s * interval '1 second')
                            THEN now()
                            ELSE lms.auth_rate_limits.window_started_at
                        END,
                        attempt_count = CASE
                            WHEN now() - lms.auth_rate_limits.window_started_at
                                 >= (%(window_seconds)s * interval '1 second')
                            THEN 1
                            ELSE lms.auth_rate_limits.attempt_count + 1
                        END,
                        updated_at = now()
                    RETURNING
                        attempt_count,
                        GREATEST(
                            1,
                            CEIL(
                                EXTRACT(
                                    EPOCH FROM (
                                        (
                                            window_started_at
                                            + (%(window_seconds)s * interval '1 second')
                                        )
                                        - now()
                                    )
                                )
                            )::int
                        ) AS retry_after
                    """,
                    {"bucket_key": bucket_key, "window_seconds": window_seconds},
                )
                row = await cur.fetchone()
                if row is not None and int(row["attempt_count"]) > limit:
                    return int(row["retry_after"])
                return None


class PostgresIdentityRepository(IdentityRepositoryPort):
    """PostgreSQL implementation of IdentityRepositoryPort under lms_portal."""

    def __init__(self, connection_factory: AsyncConnectionFactory) -> None:
        self._connection_factory = connection_factory

    async def get_current_time(self) -> datetime:
        return datetime.now(UTC)

    async def sync_account_and_create_session(
        self,
        *,
        provider_session: ProviderAuthenticatedSession,
        new_session: NewSessionRecord,
    ) -> tuple[Account, tuple[RoleAssignment, ...], ApplicationSession]:
        revoked_account = False
        with _unavailable_as_auth_error():
            async with (
                self._connection_factory() as conn,
                conn.transaction(),
                conn.cursor(row_factory=dict_row) as cur,
            ):
                await _set_tx_scope(
                    cur,
                    supabase_user_id=provider_session.supabase_user_id,
                    session_token_hash=new_session.token_hash,
                )

                await cur.execute(
                    f"SELECT {_ACCOUNT_COLUMNS} FROM lms.accounts "
                    "WHERE supabase_user_id = %(supabase_user_id)s",
                    {"supabase_user_id": provider_session.supabase_user_id},
                )
                existing_row = await cur.fetchone()
                created_pending = False

                if existing_row is None:
                    await cur.execute(
                        f"INSERT INTO lms.accounts ("
                        "supabase_user_id, email, email_verified, display_name, status"
                        ") VALUES ("
                        "%(supabase_user_id)s, %(email)s, %(email_verified)s, %(display_name)s, "
                        "'pending_approval'"
                        ") ON CONFLICT (supabase_user_id) DO UPDATE SET "
                        "email = EXCLUDED.email, "
                        "email_verified = EXCLUDED.email_verified, "
                        "display_name = COALESCE(EXCLUDED.display_name, lms.accounts.display_name) "
                        f"RETURNING {_ACCOUNT_COLUMNS}",
                        {
                            "supabase_user_id": provider_session.supabase_user_id,
                            "email": provider_session.email,
                            "email_verified": provider_session.email_verified,
                            "display_name": provider_session.display_name,
                        },
                    )
                    account_row = await cur.fetchone()
                    created_pending = True
                else:
                    await _set_tx_scope(cur, account_id=existing_row["id"])
                    await cur.execute(
                        f"UPDATE lms.accounts SET "
                        "email = %(email)s, "
                        "email_verified = %(email_verified)s, "
                        "display_name = COALESCE(%(display_name)s, display_name) "
                        "WHERE id = %(id)s AND supabase_user_id = %(supabase_user_id)s "
                        f"RETURNING {_ACCOUNT_COLUMNS}",
                        {
                            "id": existing_row["id"],
                            "supabase_user_id": provider_session.supabase_user_id,
                            "email": provider_session.email,
                            "email_verified": provider_session.email_verified,
                            "display_name": provider_session.display_name,
                        },
                    )
                    account_row = await cur.fetchone()

                if account_row is None:
                    raise AuthServiceUnavailableError()

                account = _row_to_account(account_row)
                await _set_tx_scope(cur, account_id=account.id)

                if created_pending:
                    await self._insert_audit_event(
                        cur,
                        event_type=IdentityAuditEventType.ACCOUNT_CREATED_PENDING,
                        actor_account_id=account.id,
                        target_account_id=account.id,
                        session_id=None,
                        request_id=new_session.request_id,
                        detail={"status": AccountStatus.PENDING_APPROVAL.value},
                    )

                if account.status == AccountStatus.REVOKED:
                    await self._insert_audit_event(
                        cur,
                        event_type=IdentityAuditEventType.SIGN_IN_FAILED,
                        actor_account_id=account.id,
                        target_account_id=account.id,
                        session_id=None,
                        request_id=new_session.request_id,
                        detail={"reason": "account_revoked"},
                    )
                    revoked_account = True
                else:
                    roles = await self._fetch_roles(cur, account.id)
                    session = await self._insert_session(cur, account.id, new_session)
                    await self._insert_audit_event(
                        cur,
                        event_type=IdentityAuditEventType.SIGN_IN_SUCCEEDED,
                        actor_account_id=account.id,
                        target_account_id=account.id,
                        session_id=session.id,
                        request_id=new_session.request_id,
                        detail={"aal": session.aal.value, "account_status": account.status.value},
                    )
                    await self._insert_audit_event(
                        cur,
                        event_type=IdentityAuditEventType.SESSION_CREATED,
                        actor_account_id=account.id,
                        target_account_id=account.id,
                        session_id=session.id,
                        request_id=new_session.request_id,
                        detail={"aal": session.aal.value},
                    )

        if revoked_account:
            raise AccountRevokedError()

        return account, roles, session

    async def get_session_context_by_token_hash(
        self, token_hash: str
    ) -> tuple[Account, tuple[RoleAssignment, ...], ApplicationSession] | None:
        with _unavailable_as_auth_error():
            async with (
                self._connection_factory() as conn,
                conn.transaction(),
                conn.cursor(row_factory=dict_row) as cur,
            ):
                await _set_tx_scope(cur, session_token_hash=token_hash)
                await cur.execute(
                    f"SELECT {_SESSION_COLUMNS} FROM lms.application_sessions "
                    "WHERE token_hash = %(token_hash)s AND status = 'active'",
                    {"token_hash": token_hash},
                )
                session_row = await cur.fetchone()
                if session_row is None:
                    return None
                session = _row_to_session(session_row)

                await _set_tx_scope(
                    cur,
                    account_id=session.account_id,
                    supabase_user_id=session.supabase_user_id,
                )
                await cur.execute(
                    f"SELECT {_ACCOUNT_COLUMNS} FROM lms.accounts WHERE id = %(id)s",
                    {"id": session.account_id},
                )
                account_row = await cur.fetchone()
                if account_row is None:
                    return None
                account = _row_to_account(account_row)
                roles = await self._fetch_roles(cur, account.id)
                return account, roles, session

    async def touch_session(
        self,
        *,
        session_id: uuid.UUID,
        token_hash: str,
        now: datetime,
        idle_expires_at: datetime,
    ) -> ApplicationSession | None:
        with _unavailable_as_auth_error():
            async with (
                self._connection_factory() as conn,
                conn.transaction(),
                conn.cursor(row_factory=dict_row) as cur,
            ):
                await _set_tx_scope(cur, session_token_hash=token_hash)
                await cur.execute(
                    f"UPDATE lms.application_sessions SET "
                    "last_activity_at = %(now)s, "
                    "idle_expires_at = %(idle_expires_at)s "
                    "WHERE id = %(id)s AND token_hash = %(token_hash)s AND status = 'active' "
                    "AND idle_expires_at > %(now)s AND absolute_expires_at > %(now)s "
                    f"RETURNING {_SESSION_COLUMNS}",
                    {
                        "id": session_id,
                        "token_hash": token_hash,
                        "now": now,
                        "idle_expires_at": idle_expires_at,
                    },
                )
                row = await cur.fetchone()
                return _row_to_session(row) if row else None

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
        with _unavailable_as_auth_error():
            async with (
                self._connection_factory() as conn,
                conn.transaction(),
                conn.cursor(row_factory=dict_row) as cur,
            ):
                await _set_tx_scope(
                    cur,
                    session_token_hash=token_hash,
                    account_id=account_id,
                )
                # Exclusive row lock serializes concurrent refreshes across all workers/instances.
                await cur.execute(
                    f"SELECT {_SESSION_COLUMNS} FROM lms.application_sessions "
                    "WHERE id = %(id)s AND token_hash = %(token_hash)s "
                    "FOR UPDATE",
                    {"id": session_id, "token_hash": token_hash},
                )
                locked_row = await cur.fetchone()
                if locked_row is None:
                    raise UnauthenticatedError()

                locked_session = _row_to_session(locked_row)
                if locked_session.status != SessionStatus.ACTIVE:
                    raise UnauthenticatedError()

                # If a concurrent worker already refreshed the session while we waited
                # on the row lock, reuse the committed tokens instead of re-consuming.
                if (
                    locked_session.provider_refresh_generation != expected_generation
                    or not locked_session.needs_provider_refresh(now)
                ):
                    await cur.execute(
                        f"SELECT {_ACCOUNT_COLUMNS} FROM lms.accounts WHERE id = %(id)s",
                        {"id": account_id},
                    )
                    acc_row = await cur.fetchone()
                    if acc_row is None:
                        raise UnauthenticatedError()
                    acc = _row_to_account(acc_row)
                    return locked_session, ProviderAuthenticatedSession(
                        supabase_user_id=locked_session.supabase_user_id,
                        email=acc.email,
                        email_verified=acc.email_verified,
                        display_name=acc.display_name,
                        access_token=cipher.decrypt(locked_session.encrypted_access_token),
                        refresh_token=cipher.decrypt(locked_session.encrypted_refresh_token),
                        expires_at=locked_session.provider_token_expires_at,
                        aal=locked_session.aal,
                        mfa_enrolled=(
                            locked_session.aal == MfaAssuranceLevel.AAL2
                            and locked_session.mfa_verified_at is not None
                        ),
                    )

                refresh_token = cipher.decrypt(locked_session.encrypted_refresh_token)
                refreshed = await refresh_fn(refresh_token)
                if refreshed.supabase_user_id != locked_session.supabase_user_id:
                    raise UnauthenticatedError(
                        "Identity continuity violation during token refresh."
                    )

                new_access_enc = cipher.encrypt(refreshed.access_token)
                new_refresh_enc = cipher.encrypt(refreshed.refresh_token)

                # Fresh provider facts constrain session assurance
                new_aal = (
                    refreshed.aal if refreshed.aal == MfaAssuranceLevel.AAL1 else locked_session.aal
                )
                new_mfa_verified_at = (
                    None if new_aal == MfaAssuranceLevel.AAL1 else locked_session.mfa_verified_at
                )

                await cur.execute(
                    f"UPDATE lms.application_sessions SET "
                    "encrypted_access_token = %(access)s, "
                    "encrypted_refresh_token = %(refresh)s, "
                    "provider_token_expires_at = %(expires_at)s, "
                    "provider_refresh_generation = provider_refresh_generation + 1, "
                    "last_activity_at = now(), "
                    "aal = %(aal)s, "
                    "mfa_verified_at = %(mfa_verified_at)s "
                    "WHERE id = %(id)s "
                    f"RETURNING {_SESSION_COLUMNS}",
                    {
                        "id": session_id,
                        "access": new_access_enc,
                        "refresh": new_refresh_enc,
                        "expires_at": refreshed.expires_at,
                        "aal": new_aal.value,
                        "mfa_verified_at": new_mfa_verified_at,
                    },
                )
                updated_row = await cur.fetchone()
                if updated_row is None:
                    raise UnauthenticatedError()
                updated_session = _row_to_session(updated_row)

                # Reconcile account email verification if provider reports a change
                await _set_tx_scope(
                    cur,
                    session_token_hash=token_hash,
                    account_id=account_id,
                    supabase_user_id=locked_session.supabase_user_id,
                )
                await cur.execute(
                    f"SELECT {_ACCOUNT_COLUMNS} FROM lms.accounts WHERE id = %(id)s",
                    {"id": account_id},
                )
                acc_row = await cur.fetchone()
                if acc_row is not None and acc_row["email_verified"] != refreshed.email_verified:
                    await cur.execute(
                        "UPDATE lms.accounts SET email_verified = %(email_verified)s, "
                        "updated_at = now() WHERE id = %(id)s",
                        {"email_verified": refreshed.email_verified, "id": account_id},
                    )

                await self._insert_audit_event(
                    cur,
                    event_type=IdentityAuditEventType.SESSION_REFRESHED,
                    actor_account_id=account_id,
                    target_account_id=account_id,
                    session_id=session_id,
                    request_id=request_id,
                    detail={"generation": updated_session.provider_refresh_generation},
                )
                return updated_session, refreshed

    async def update_account_email_verified(
        self,
        *,
        account_id: uuid.UUID,
        email_verified: bool,
    ) -> Account:
        with _unavailable_as_auth_error():
            async with (
                self._connection_factory() as conn,
                conn.transaction(),
                conn.cursor(row_factory=dict_row) as cur,
            ):
                await _set_tx_scope(cur, account_id=account_id)
                await cur.execute(
                    f"SELECT {_ACCOUNT_COLUMNS} FROM lms.accounts WHERE id = %(id)s",
                    {"id": account_id},
                )
                acc_row = await cur.fetchone()
                if acc_row is None:
                    raise UnauthenticatedError("Account not found.")
                account = _row_to_account(acc_row)

                await _set_tx_scope(
                    cur,
                    account_id=account_id,
                    supabase_user_id=account.supabase_user_id,
                )
                await cur.execute(
                    f"UPDATE lms.accounts SET email_verified = %(email_verified)s, "
                    "updated_at = now() "
                    "WHERE id = %(id)s "
                    f"RETURNING {_ACCOUNT_COLUMNS}",
                    {"id": account_id, "email_verified": email_verified},
                )
                row = await cur.fetchone()
                if row is None:
                    raise UnauthenticatedError("Account not found.")
                return _row_to_account(row)

    async def demote_session_assurance(
        self,
        *,
        session_id: uuid.UUID,
        token_hash: str,
        aal: MfaAssuranceLevel,
    ) -> ApplicationSession:
        with _unavailable_as_auth_error():
            async with (
                self._connection_factory() as conn,
                conn.transaction(),
                conn.cursor(row_factory=dict_row) as cur,
            ):
                await _set_tx_scope(cur, session_token_hash=token_hash)
                await cur.execute(
                    f"UPDATE lms.application_sessions SET aal = %(aal)s, mfa_verified_at = NULL "
                    "WHERE id = %(id)s AND token_hash = %(token_hash)s "
                    f"RETURNING {_SESSION_COLUMNS}",
                    {"id": session_id, "token_hash": token_hash, "aal": aal.value},
                )
                row = await cur.fetchone()
                if row is None:
                    raise UnauthenticatedError("Session not found.")
                return _row_to_session(row)

    async def rotate_session_for_mfa(
        self,
        *,
        old_session: ApplicationSession,
        new_session: NewSessionRecord,
    ) -> tuple[Account, tuple[RoleAssignment, ...], ApplicationSession]:
        with _unavailable_as_auth_error():
            async with (
                self._connection_factory() as conn,
                conn.transaction(),
                conn.cursor(row_factory=dict_row) as cur,
            ):
                await _set_tx_scope(
                    cur,
                    session_token_hash=old_session.token_hash,
                    account_id=old_session.account_id,
                    supabase_user_id=old_session.supabase_user_id,
                )

                # Recheck authoritative database standing of the account.
                await cur.execute(
                    f"SELECT {_ACCOUNT_COLUMNS} FROM lms.accounts WHERE id = %(id)s",
                    {"id": old_session.account_id},
                )
                account_row = await cur.fetchone()
                if account_row is None:
                    raise UnauthenticatedError()
                account = _row_to_account(account_row)
                if account.status == AccountStatus.REVOKED:
                    raise AccountRevokedError()
                if account.status == AccountStatus.SUSPENDED:
                    raise AccountSuspendedError()

                # Atomically conditionally revoke the old session only if it is currently
                # matching, active, and unexpired according to authoritative database time.
                await cur.execute(
                    "UPDATE lms.application_sessions SET "
                    "status = 'revoked', "
                    "revoked_at = now(), "
                    "revoked_reason = 'rotated_on_mfa' "
                    "WHERE id = %(id)s AND token_hash = %(token_hash)s AND status = 'active' "
                    "AND idle_expires_at > now() AND absolute_expires_at > now() "
                    "RETURNING id",
                    {"id": old_session.id, "token_hash": old_session.token_hash},
                )
                revoked_row = await cur.fetchone()
                if revoked_row is None:
                    raise UnauthenticatedError(
                        "Your authentication session is no longer active or valid for elevation."
                    )

                # Insert the new elevated session.
                await _set_tx_scope(
                    cur,
                    session_token_hash=new_session.token_hash,
                    account_id=old_session.account_id,
                    supabase_user_id=old_session.supabase_user_id,
                )
                rotated_session = await self._insert_session(
                    cur, old_session.account_id, new_session
                )

                roles = await self._fetch_roles(cur, account.id)

                await self._insert_audit_event(
                    cur,
                    event_type=IdentityAuditEventType.MFA_VERIFIED,
                    actor_account_id=account.id,
                    target_account_id=account.id,
                    session_id=rotated_session.id,
                    request_id=new_session.request_id,
                    detail={"aal": MfaAssuranceLevel.AAL2.value},
                )
                await self._insert_audit_event(
                    cur,
                    event_type=IdentityAuditEventType.SESSION_ROTATED,
                    actor_account_id=account.id,
                    target_account_id=account.id,
                    session_id=rotated_session.id,
                    request_id=new_session.request_id,
                    detail={"rotated_from_session_id": str(old_session.id)},
                )
                return account, roles, rotated_session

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
        with _unavailable_as_auth_error():
            async with (
                self._connection_factory() as conn,
                conn.transaction(),
                conn.cursor(row_factory=dict_row) as cur,
            ):
                await _set_tx_scope(
                    cur,
                    session_token_hash=token_hash,
                    account_id=account_id,
                )
                if scope == SignOutScope.GLOBAL:
                    result = await cur.execute(
                        "UPDATE lms.application_sessions SET "
                        "status = 'revoked', "
                        "revoked_at = now(), "
                        "revoked_reason = %(reason)s "
                        "WHERE account_id = %(account_id)s AND status = 'active'",
                        {"account_id": account_id, "reason": reason[:200]},
                    )
                else:
                    result = await cur.execute(
                        "UPDATE lms.application_sessions SET "
                        "status = 'revoked', "
                        "revoked_at = now(), "
                        "revoked_reason = %(reason)s "
                        "WHERE id = %(id)s AND status = 'active'",
                        {"id": session_id, "reason": reason[:200]},
                    )
                revoked_count = result.rowcount or 0
                await self._insert_audit_event(
                    cur,
                    event_type=IdentityAuditEventType.SESSION_REVOKED,
                    actor_account_id=account_id,
                    target_account_id=account_id,
                    session_id=session_id,
                    request_id=request_id,
                    detail={
                        "scope": scope.value,
                        "reason": reason[:200],
                        "revoked_count": revoked_count,
                    },
                )
                return revoked_count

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
        with _unavailable_as_auth_error():
            async with (
                self._connection_factory() as conn,
                conn.transaction(),
                conn.cursor(row_factory=dict_row) as cur,
            ):
                await _set_tx_scope(
                    cur,
                    account_id=actor_account_id or target_account_id,
                )
                await self._insert_audit_event(
                    cur,
                    event_type=event_type,
                    actor_account_id=actor_account_id,
                    target_account_id=target_account_id,
                    session_id=session_id,
                    request_id=request_id,
                    detail=detail,
                )

    @staticmethod
    async def _fetch_roles(
        cur: psycopg.AsyncCursor[dict[str, Any]], account_id: uuid.UUID
    ) -> tuple[RoleAssignment, ...]:
        await cur.execute(
            f"SELECT {_ROLE_COLUMNS} FROM lms.account_role_assignments "
            "WHERE account_id = %(account_id)s AND status = 'active' "
            "ORDER BY assigned_at ASC, id ASC",
            {"account_id": account_id},
        )
        rows = await cur.fetchall()
        return tuple(_row_to_role(r) for r in rows)

    @staticmethod
    async def _insert_session(
        cur: psycopg.AsyncCursor[dict[str, Any]],
        account_id: uuid.UUID,
        record: NewSessionRecord,
    ) -> ApplicationSession:
        await cur.execute(
            f"INSERT INTO lms.application_sessions ("
            "token_hash, csrf_token_hash, account_id, supabase_user_id, aal, mfa_verified_at, "
            "encrypted_access_token, encrypted_refresh_token, provider_token_expires_at, "
            "idle_expires_at, absolute_expires_at, rotated_from_session_id, ip_hash, "
            "user_agent_summary"
            ") VALUES ("
            "%(token_hash)s, %(csrf_token_hash)s, %(account_id)s, %(supabase_user_id)s, "
            "%(aal)s, %(mfa_verified_at)s, %(encrypted_access_token)s, "
            "%(encrypted_refresh_token)s, %(provider_token_expires_at)s, "
            "%(idle_expires_at)s, %(absolute_expires_at)s, %(rotated_from_session_id)s, "
            "%(ip_hash)s, %(user_agent_summary)s"
            f") RETURNING {_SESSION_COLUMNS}",
            {
                "token_hash": record.token_hash,
                "csrf_token_hash": record.csrf_token_hash,
                "account_id": account_id,
                "supabase_user_id": record.supabase_user_id,
                "aal": record.aal.value,
                "mfa_verified_at": record.mfa_verified_at,
                "encrypted_access_token": record.encrypted_access_token,
                "encrypted_refresh_token": record.encrypted_refresh_token,
                "provider_token_expires_at": record.provider_token_expires_at,
                "idle_expires_at": record.idle_expires_at,
                "absolute_expires_at": record.absolute_expires_at,
                "rotated_from_session_id": record.rotated_from_session_id,
                "ip_hash": record.ip_hash,
                "user_agent_summary": record.user_agent_summary,
            },
        )
        row = await cur.fetchone()
        if row is None:
            raise AuthServiceUnavailableError()
        return _row_to_session(row)

    @staticmethod
    async def _insert_audit_event(
        cur: psycopg.AsyncCursor[dict[str, Any]],
        *,
        event_type: IdentityAuditEventType,
        actor_account_id: uuid.UUID | None,
        target_account_id: uuid.UUID | None,
        session_id: uuid.UUID | None,
        request_id: str | None,
        detail: dict[str, object] | None,
    ) -> None:
        await cur.execute(
            "INSERT INTO lms.identity_audit_events ("
            "event_type, actor_account_id, target_account_id, session_id, request_id, detail"
            ") VALUES ("
            "%(event_type)s, %(actor_account_id)s, %(target_account_id)s, %(session_id)s, "
            "%(request_id)s, %(detail)s::jsonb"
            ")",
            {
                "event_type": event_type.value,
                "actor_account_id": actor_account_id,
                "target_account_id": target_account_id,
                "session_id": session_id,
                "request_id": request_id[:100] if request_id else None,
                "detail": json.dumps(detail) if detail is not None else None,
            },
        )
