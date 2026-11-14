"""Native PostgreSQL tests for identity accounts, server sessions, RLS, and role isolation.

Evidence class: NATIVE DATABASE. Runs against the isolated ``lms_test`` database
through independent connections with ``SET ROLE lms_portal`` and ``SET ROLE lms_api``.
"""

from __future__ import annotations

import asyncio
import uuid
from datetime import UTC, datetime, timedelta
from typing import Any

import psycopg
import pytest
from psycopg.errors import InsufficientPrivilege
from psycopg.rows import dict_row
from support.fixture_ledger import FixtureLedger

from app.infrastructure.database.connection import AsyncConnectionFactory
from app.modules.identity.application.commands import (
    derive_session_csrf_token,
    generate_opaque_token,
    hash_token,
)
from app.modules.identity.application.errors import UnauthenticatedError
from app.modules.identity.application.ports import (
    NewSessionRecord,
    ProviderAuthenticatedSession,
)
from app.modules.identity.domain.values import (
    AccountStatus,
    MfaAssuranceLevel,
    PortalRole,
    SignOutScope,
)
from app.modules.identity.infrastructure.in_memory import ReversibleTestCipher
from app.modules.identity.infrastructure.postgres import (
    PostgresAuthRateLimiter,
    PostgresIdentityRepository,
)

INSUFFICIENT_PRIVILEGE = "42501"


async def _expect_privilege_error(
    conn: psycopg.AsyncConnection[Any],
    statement: str,
    params: tuple[object, ...] = (),
) -> str:
    """Execute ``statement`` and assert it fails with PostgreSQL SQLSTATE 42501."""
    with pytest.raises(InsufficientPrivilege) as caught:
        await conn.execute(statement, params)  # type: ignore[arg-type]
    assert caught.value.sqlstate == INSUFFICIENT_PRIVILEGE
    return str(caught.value)


@pytest.mark.anyio
async def test_lms_api_role_is_completely_isolated_from_identity_tables(
    ledger: FixtureLedger,
    api_factory: AsyncConnectionFactory,
) -> None:
    """Public runtime role ``lms_api`` cannot read or write any identity/session tables."""
    ledger.create_account(status="active", roles=("administrator",))

    async with api_factory() as conn:
        for statement in (
            "SELECT id FROM lms.accounts",
            "SELECT id FROM lms.account_role_assignments",
            "SELECT id FROM lms.application_sessions",
            "SELECT id FROM lms.identity_audit_events",
            "SELECT bucket_key FROM lms.auth_rate_limits",
        ):
            await _expect_privilege_error(conn, statement)


@pytest.mark.anyio
async def test_lms_portal_cannot_self_approve_accounts_or_insert_roles(
    ledger: FixtureLedger,
    portal_factory: AsyncConnectionFactory,
) -> None:
    """Portal role ``lms_portal`` can only insert pending accounts and cannot grant roles."""
    account_id, supa_id = ledger.create_account(status="pending_approval")

    async with portal_factory() as conn:
        # 1. Cannot update account status to active
        async with conn.transaction():
            await conn.execute(
                "SELECT set_config('lms.account_id', %s, true), "
                "set_config('lms.supabase_user_id', %s, true)",
                (str(account_id), str(supa_id)),
            )
            await _expect_privilege_error(
                conn,
                "UPDATE lms.accounts SET status = 'active' WHERE id = %s",
                (account_id,),
            )

        # 2. Cannot update guardian_verified
        async with conn.transaction():
            await conn.execute(
                "SELECT set_config('lms.account_id', %s, true), "
                "set_config('lms.supabase_user_id', %s, true)",
                (str(account_id), str(supa_id)),
            )
            await _expect_privilege_error(
                conn,
                "UPDATE lms.accounts SET guardian_verified = true WHERE id = %s",
                (account_id,),
            )

        # 3. Cannot insert a role assignment
        async with conn.transaction():
            await conn.execute(
                "SELECT set_config('lms.account_id', %s, true), "
                "set_config('lms.supabase_user_id', %s, true)",
                (str(account_id), str(supa_id)),
            )
            await _expect_privilege_error(
                conn,
                "INSERT INTO lms.account_role_assignments (account_id, role, status) "
                "VALUES (%s, 'administrator', 'active')",
                (account_id,),
            )

        # 4. Cannot insert an account directly with status='active'
        evil_supa_id = ledger.register_supabase_user(uuid.uuid4())
        async with conn.transaction():
            await conn.execute(
                "SELECT set_config('lms.supabase_user_id', %s, true)",
                (str(evil_supa_id),),
            )
            await _expect_privilege_error(
                conn,
                "INSERT INTO lms.accounts (supabase_user_id, email, status) "
                "VALUES (%s, 'evil@example.test', 'active')",
                (evil_supa_id,),
            )


@pytest.mark.anyio
async def test_session_and_account_rls_scopes_fail_closed_and_clear_on_transaction_end(
    ledger: FixtureLedger,
    portal_factory: AsyncConnectionFactory,
) -> None:
    """Without transaction-local scope variables, ``lms_portal`` sees zero rows."""
    repo = PostgresIdentityRepository(portal_factory)
    supa_id = ledger.register_supabase_user(uuid.uuid4())
    now = datetime.now(tz=UTC)
    raw_token = generate_opaque_token()
    token_hash = hash_token(raw_token)
    csrf_hash = hash_token(derive_session_csrf_token(raw_token))

    provider_session = ProviderAuthenticatedSession(
        supabase_user_id=supa_id,
        email=f"rls-{supa_id.hex[:8]}@example.test",
        email_verified=True,
        display_name="RLS User",
        access_token="access-1",
        refresh_token="refresh-1",
        expires_at=now + timedelta(hours=1),
        aal=MfaAssuranceLevel.AAL1,
        mfa_enrolled=False,
        totp_factor_id=None,
    )
    new_session = NewSessionRecord(
        token_hash=token_hash,
        csrf_token_hash=csrf_hash,
        supabase_user_id=supa_id,
        aal=MfaAssuranceLevel.AAL1,
        mfa_verified_at=None,
        encrypted_access_token=b"enc-access",
        encrypted_refresh_token=b"enc-refresh",
        provider_token_expires_at=now + timedelta(hours=1),
        idle_expires_at=now + timedelta(minutes=30),
        absolute_expires_at=now + timedelta(hours=8),
        ip_hash="a" * 64,
        user_agent_summary="pytest",
        request_id="req-rls",
    )

    account, roles, session = await repo.sync_account_and_create_session(
        provider_session=provider_session,
        new_session=new_session,
    )
    assert account.status == AccountStatus.PENDING_APPROVAL
    assert roles == ()

    async with portal_factory() as conn:
        # 1. Scoped transaction sees the session
        async with conn.transaction(), conn.cursor(row_factory=dict_row) as cur:
            await cur.execute(
                "SELECT set_config('lms.session_token_hash', %s, true)",
                (token_hash,),
            )
            await cur.execute("SELECT id FROM lms.application_sessions")
            rows = await cur.fetchall()
            assert len(rows) == 1
            assert rows[0]["id"] == session.id

        # 2. Next transaction on the same connection without scope sees nothing
        async with conn.cursor(row_factory=dict_row) as cur:
            await cur.execute("SELECT id FROM lms.application_sessions")
            assert await cur.fetchall() == []
            await cur.execute("SELECT id FROM lms.accounts")
            assert await cur.fetchall() == []


@pytest.mark.anyio
async def test_postgres_identity_repository_session_rotation_and_rate_limiter(
    ledger: FixtureLedger,
    portal_factory: AsyncConnectionFactory,
) -> None:
    """Verify atomic session rotation on MFA elevation and rate-limit bucket enforcement."""
    account_id, supa_id = ledger.create_account(
        status="active",
        email_verified=True,
        roles=("administrator",),
    )
    repo = PostgresIdentityRepository(portal_factory)
    cipher = ReversibleTestCipher()
    now = await repo.get_current_time()

    raw_aal1 = generate_opaque_token()
    hash_aal1 = hash_token(raw_aal1)
    csrf_aal1 = hash_token(derive_session_csrf_token(raw_aal1))

    _, roles, session_aal1 = await repo.sync_account_and_create_session(
        provider_session=ProviderAuthenticatedSession(
            supabase_user_id=supa_id,
            email=f"admin-{supa_id.hex[:6]}@example.test",
            email_verified=True,
            display_name="Admin",
            access_token="access-aal1",
            refresh_token="refresh-aal1",
            expires_at=now + timedelta(hours=1),
            aal=MfaAssuranceLevel.AAL1,
            mfa_enrolled=True,
            totp_factor_id="factor-1",
        ),
        new_session=NewSessionRecord(
            token_hash=hash_aal1,
            csrf_token_hash=csrf_aal1,
            supabase_user_id=supa_id,
            aal=MfaAssuranceLevel.AAL1,
            mfa_verified_at=None,
            encrypted_access_token=cipher.encrypt("access-aal1"),
            encrypted_refresh_token=cipher.encrypt("refresh-aal1"),
            provider_token_expires_at=now + timedelta(hours=1),
            idle_expires_at=now + timedelta(minutes=30),
            absolute_expires_at=now + timedelta(hours=8),
            ip_hash="b" * 64,
            user_agent_summary="pytest",
            request_id="req-rot-1",
        ),
    )
    assert any(r.role == PortalRole.ADMINISTRATOR for r in roles)

    # Rotate session on AAL2 elevation
    raw_aal2 = generate_opaque_token()
    hash_aal2 = hash_token(raw_aal2)
    csrf_aal2 = hash_token(derive_session_csrf_token(raw_aal2))

    _, _, rotated = await repo.rotate_session_for_mfa(
        old_session=session_aal1,
        new_session=NewSessionRecord(
            token_hash=hash_aal2,
            csrf_token_hash=csrf_aal2,
            supabase_user_id=supa_id,
            aal=MfaAssuranceLevel.AAL2,
            mfa_verified_at=now,
            encrypted_access_token=cipher.encrypt("access-aal2"),
            encrypted_refresh_token=cipher.encrypt("refresh-aal2"),
            provider_token_expires_at=now + timedelta(hours=1),
            idle_expires_at=now + timedelta(minutes=30),
            absolute_expires_at=session_aal1.absolute_expires_at,
            ip_hash="b" * 64,
            user_agent_summary="pytest",
            request_id="req-rot-2",
        ),
    )
    assert rotated.aal == MfaAssuranceLevel.AAL2
    assert await repo.get_session_context_by_token_hash(hash_aal1) is None
    resolved = await repo.get_session_context_by_token_hash(hash_aal2)
    assert resolved is not None
    assert resolved[2].id == rotated.id

    # Revoke rotated session
    revoked_count = await repo.revoke_sessions(
        session_id=rotated.id,
        token_hash=hash_aal2,
        account_id=account_id,
        scope=SignOutScope.GLOBAL,
        reason="user_sign_out",
        request_id="req-rot-3",
    )
    assert revoked_count == 1
    assert await repo.get_session_context_by_token_hash(hash_aal2) is None

    # Rate limiter test
    limiter = PostgresAuthRateLimiter(portal_factory)
    bucket = ledger.register_rate_limit_key(f"it-rate-{uuid.uuid4().hex[:8]}")
    assert await limiter.check_and_increment(bucket, limit=2, window_seconds=60) is None
    assert await limiter.check_and_increment(bucket, limit=2, window_seconds=60) is None
    retry = await limiter.check_and_increment(bucket, limit=2, window_seconds=60)
    assert retry is not None
    assert retry > 0


@pytest.mark.anyio
async def test_postgres_concurrent_provider_refresh_coordinates_via_row_lock(
    ledger: FixtureLedger,
    portal_factory: AsyncConnectionFactory,
) -> None:
    """Two separate repository instances coordinate refresh via SELECT ... FOR UPDATE."""
    account_id, supa_id = ledger.create_account(
        status="active",
        email_verified=True,
        roles=("teacher",),
    )
    repo_instance_1 = PostgresIdentityRepository(portal_factory)
    repo_instance_2 = PostgresIdentityRepository(portal_factory)
    cipher = ReversibleTestCipher()
    now = await repo_instance_1.get_current_time()

    raw_token = generate_opaque_token()
    token_hash = hash_token(raw_token)
    csrf_hash = hash_token(derive_session_csrf_token(raw_token))

    # Create a session whose provider token is already due for refresh
    _, _, session = await repo_instance_1.sync_account_and_create_session(
        provider_session=ProviderAuthenticatedSession(
            supabase_user_id=supa_id,
            email=f"conc-{supa_id.hex[:6]}@example.test",
            email_verified=True,
            display_name="Concurrent User",
            access_token="initial-access",
            refresh_token="initial-refresh",
            expires_at=now - timedelta(seconds=10),
            aal=MfaAssuranceLevel.AAL1,
            mfa_enrolled=False,
        ),
        new_session=NewSessionRecord(
            token_hash=token_hash,
            csrf_token_hash=csrf_hash,
            supabase_user_id=supa_id,
            aal=MfaAssuranceLevel.AAL1,
            mfa_verified_at=None,
            encrypted_access_token=cipher.encrypt("initial-access"),
            encrypted_refresh_token=cipher.encrypt("initial-refresh"),
            provider_token_expires_at=now - timedelta(seconds=10),
            idle_expires_at=now + timedelta(minutes=30),
            absolute_expires_at=now + timedelta(hours=8),
            ip_hash="c" * 64,
            user_agent_summary="pytest",
            request_id="req-conc-init",
        ),
    )

    refresh_calls = 0

    async def refresh_fn(rt: str) -> ProviderAuthenticatedSession:
        nonlocal refresh_calls
        await asyncio.sleep(0.05)
        refresh_calls += 1
        assert rt == "initial-refresh"
        return ProviderAuthenticatedSession(
            supabase_user_id=supa_id,
            email=f"conc-{supa_id.hex[:6]}@example.test",
            email_verified=True,
            display_name="Concurrent User",
            access_token="rotated-access-1",
            refresh_token="rotated-refresh-1",
            expires_at=now + timedelta(hours=1),
            aal=MfaAssuranceLevel.AAL1,
            mfa_enrolled=False,
        )

    res_1, res_2 = await asyncio.gather(
        repo_instance_1.coordinate_provider_refresh(
            session_id=session.id,
            token_hash=token_hash,
            account_id=account_id,
            expected_generation=session.provider_refresh_generation,
            now=now,
            cipher=cipher,
            refresh_fn=refresh_fn,
            request_id="req-conc-1",
        ),
        repo_instance_2.coordinate_provider_refresh(
            session_id=session.id,
            token_hash=token_hash,
            account_id=account_id,
            expected_generation=session.provider_refresh_generation,
            now=now,
            cipher=cipher,
            refresh_fn=refresh_fn,
            request_id="req-conc-2",
        ),
    )

    assert refresh_calls == 1
    assert res_1[0].provider_refresh_generation == 1
    assert res_2[0].provider_refresh_generation == 1
    assert res_1[1].access_token == "rotated-access-1"
    assert res_2[1].access_token == "rotated-access-1"


def test_bootstrap_first_admin_promotes_verified_identity_and_records_audit(
    ledger: FixtureLedger,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Operator bootstrap approves the account, assigns administrator role, and logs audit."""
    from pathlib import Path

    repo_root = Path(__file__).resolve().parents[4]
    monkeypatch.syspath_prepend(str(repo_root))

    from scripts.auth_tools import bootstrap_admin_in_database

    from app.modules.identity.infrastructure.supabase_auth import AdminVerifiedUser

    supa_id = ledger.register_supabase_user(uuid.uuid4())
    verified = AdminVerifiedUser(
        supabase_user_id=supa_id,
        email=f"bootstrap-{supa_id.hex[:6]}@example.test",
        email_verified=True,
        display_name="Bootstrapped Admin",
    )

    with ledger.connect() as conn:
        account_id = bootstrap_admin_in_database(
            conn,
            verified_user=verified,
            allow_additional_admin=True,
        )
        # Re-running for the same user is idempotent
        same_id = bootstrap_admin_in_database(
            conn,
            verified_user=verified,
            allow_additional_admin=False,
        )
        assert same_id == account_id

        # Attempting to bootstrap a different user without allow_additional_admin fails closed
        other_supa_id = ledger.register_supabase_user(uuid.uuid4())
        other_verified = AdminVerifiedUser(
            supabase_user_id=other_supa_id,
            email=f"other-{other_supa_id.hex[:6]}@example.test",
            email_verified=True,
            display_name="Other",
        )
        with pytest.raises(RuntimeError, match="already exists"):
            bootstrap_admin_in_database(
                conn,
                verified_user=other_verified,
                allow_additional_admin=False,
            )

    assert (
        ledger.scalar(
            "SELECT status::text FROM lms.accounts WHERE id = %s",
            (account_id,),
        )
        == "active"
    )
    assert (
        ledger.scalar(
            "SELECT count(*) FROM lms.account_role_assignments "
            "WHERE account_id = %s AND role = 'administrator' AND status = 'active'",
            (account_id,),
        )
        == 1
    )
    assert (
        ledger.scalar(
            "SELECT count(*) FROM lms.identity_audit_events "
            "WHERE target_account_id = %s AND event_type = 'account_bootstrapped_admin'",
            (account_id,),
        )
        >= 1
    )


@pytest.mark.anyio
async def test_postgres_rotation_after_revocation_fails_atomically(
    ledger: FixtureLedger,
    portal_factory: AsyncConnectionFactory,
) -> None:
    """Proves revocation before MFA rotation blocks successor creation across connections."""
    account_id, supa_id = ledger.create_account(
        status="active",
        email_verified=True,
        roles=("administrator",),
    )
    repo1 = PostgresIdentityRepository(portal_factory)
    repo2 = PostgresIdentityRepository(portal_factory)
    cipher = ReversibleTestCipher()
    now = await repo1.get_current_time()

    raw_token = generate_opaque_token()
    token_hash = hash_token(raw_token)
    csrf_hash = hash_token(derive_session_csrf_token(raw_token))

    _, _, session = await repo1.sync_account_and_create_session(
        provider_session=ProviderAuthenticatedSession(
            supabase_user_id=supa_id,
            email=f"rot-rev-{supa_id.hex[:6]}@example.test",
            email_verified=True,
            display_name="Revoke Race Admin",
            access_token="initial-access",
            refresh_token="initial-refresh",
            expires_at=now + timedelta(hours=1),
            aal=MfaAssuranceLevel.AAL1,
            mfa_enrolled=True,
            totp_factor_id="factor-race",
        ),
        new_session=NewSessionRecord(
            token_hash=token_hash,
            csrf_token_hash=csrf_hash,
            supabase_user_id=supa_id,
            aal=MfaAssuranceLevel.AAL1,
            mfa_verified_at=None,
            encrypted_access_token=cipher.encrypt("initial-access"),
            encrypted_refresh_token=cipher.encrypt("initial-refresh"),
            provider_token_expires_at=now + timedelta(hours=1),
            idle_expires_at=now + timedelta(minutes=30),
            absolute_expires_at=now + timedelta(hours=8),
            ip_hash="c" * 64,
            user_agent_summary="pytest",
            request_id="req-rot-rev-1",
        ),
    )

    # Separate connection revokes the local session
    await repo1.revoke_sessions(
        session_id=session.id,
        token_hash=token_hash,
        account_id=account_id,
        scope=SignOutScope.LOCAL,
        reason="user_signed_out_device",
        request_id="req-rot-rev-2",
    )

    # Attempt MFA rotation on the revoked session -> must fail closed atomically
    raw_aal2 = generate_opaque_token()
    rot_record = NewSessionRecord(
        token_hash=hash_token(raw_aal2),
        csrf_token_hash=hash_token(derive_session_csrf_token(raw_aal2)),
        supabase_user_id=supa_id,
        aal=MfaAssuranceLevel.AAL2,
        mfa_verified_at=now,
        encrypted_access_token=cipher.encrypt("elevated-access"),
        encrypted_refresh_token=cipher.encrypt("elevated-refresh"),
        provider_token_expires_at=now + timedelta(hours=1),
        idle_expires_at=now + timedelta(minutes=30),
        absolute_expires_at=session.absolute_expires_at,
        ip_hash="c" * 64,
        user_agent_summary="pytest",
        request_id="req-rot-rev-3",
    )
    with pytest.raises(UnauthenticatedError):
        await repo2.rotate_session_for_mfa(
            old_session=session,
            new_session=rot_record,
        )

    # Assert database contains zero successor sessions created from this old session
    successors = ledger.scalar(
        "SELECT count(*) FROM lms.application_sessions WHERE rotated_from_session_id = %s",
        (session.id,),
    )
    assert successors == 0


@pytest.mark.anyio
async def test_postgres_concurrent_mfa_rotations_allow_only_one_successor(
    ledger: FixtureLedger,
    portal_factory: AsyncConnectionFactory,
) -> None:
    """Two concurrent MFA completions for the same session yield exactly one successor."""
    account_id, supa_id = ledger.create_account(
        status="active",
        email_verified=True,
        roles=("administrator",),
    )
    repo1 = PostgresIdentityRepository(portal_factory)
    repo2 = PostgresIdentityRepository(portal_factory)
    cipher = ReversibleTestCipher()
    now = await repo1.get_current_time()

    raw_token = generate_opaque_token()
    token_hash = hash_token(raw_token)
    csrf_hash = hash_token(derive_session_csrf_token(raw_token))

    _, _, session = await repo1.sync_account_and_create_session(
        provider_session=ProviderAuthenticatedSession(
            supabase_user_id=supa_id,
            email=f"concrot-{supa_id.hex[:6]}@example.test",
            email_verified=True,
            display_name="Concurrent Rotation Admin",
            access_token="initial-access",
            refresh_token="initial-refresh",
            expires_at=now + timedelta(hours=1),
            aal=MfaAssuranceLevel.AAL1,
            mfa_enrolled=True,
            totp_factor_id="factor-conc",
        ),
        new_session=NewSessionRecord(
            token_hash=token_hash,
            csrf_token_hash=csrf_hash,
            supabase_user_id=supa_id,
            aal=MfaAssuranceLevel.AAL1,
            mfa_verified_at=None,
            encrypted_access_token=cipher.encrypt("initial-access"),
            encrypted_refresh_token=cipher.encrypt("initial-refresh"),
            provider_token_expires_at=now + timedelta(hours=1),
            idle_expires_at=now + timedelta(minutes=30),
            absolute_expires_at=now + timedelta(hours=8),
            ip_hash="d" * 64,
            user_agent_summary="pytest",
            request_id="req-concrot-init",
        ),
    )

    raw_cand_1 = generate_opaque_token()
    raw_cand_2 = generate_opaque_token()

    cand_1 = NewSessionRecord(
        token_hash=hash_token(raw_cand_1),
        csrf_token_hash=hash_token(derive_session_csrf_token(raw_cand_1)),
        supabase_user_id=supa_id,
        aal=MfaAssuranceLevel.AAL2,
        mfa_verified_at=now,
        encrypted_access_token=cipher.encrypt("elev-1"),
        encrypted_refresh_token=cipher.encrypt("elev-ref-1"),
        provider_token_expires_at=now + timedelta(hours=1),
        idle_expires_at=now + timedelta(minutes=30),
        absolute_expires_at=session.absolute_expires_at,
        ip_hash="d" * 64,
        user_agent_summary="pytest",
        rotated_from_session_id=session.id,
        request_id="req-concrot-cand-1",
    )
    cand_2 = NewSessionRecord(
        token_hash=hash_token(raw_cand_2),
        csrf_token_hash=hash_token(derive_session_csrf_token(raw_cand_2)),
        supabase_user_id=supa_id,
        aal=MfaAssuranceLevel.AAL2,
        mfa_verified_at=now,
        encrypted_access_token=cipher.encrypt("elev-2"),
        encrypted_refresh_token=cipher.encrypt("elev-ref-2"),
        provider_token_expires_at=now + timedelta(hours=1),
        idle_expires_at=now + timedelta(minutes=30),
        absolute_expires_at=session.absolute_expires_at,
        ip_hash="d" * 64,
        user_agent_summary="pytest",
        rotated_from_session_id=session.id,
        request_id="req-concrot-cand-2",
    )

    results = await asyncio.gather(
        repo1.rotate_session_for_mfa(old_session=session, new_session=cand_1),
        repo2.rotate_session_for_mfa(old_session=session, new_session=cand_2),
        return_exceptions=True,
    )

    successes = [r for r in results if not isinstance(r, Exception)]
    failures = [r for r in results if isinstance(r, UnauthenticatedError)]
    assert len(successes) == 1
    assert len(failures) == 1

    # Exactly one active successor session exists in PostgreSQL
    active_successors = ledger.scalar(
        "SELECT count(*) FROM lms.application_sessions "
        "WHERE rotated_from_session_id = %s AND status = 'active'",
        (session.id,),
    )
    assert active_successors == 1


@pytest.mark.anyio
async def test_postgres_refresh_with_aal1_demotes_session_and_updates_email_verified(
    ledger: FixtureLedger,
    portal_factory: AsyncConnectionFactory,
) -> None:
    """Fresh provider facts reporting AAL1 and unverified email update PostgreSQL state."""
    account_id, supa_id = ledger.create_account(
        status="active",
        email_verified=True,
        roles=("administrator",),
    )
    repo = PostgresIdentityRepository(portal_factory)
    cipher = ReversibleTestCipher()
    now = await repo.get_current_time()

    raw_token = generate_opaque_token()
    token_hash = hash_token(raw_token)
    csrf_hash = hash_token(derive_session_csrf_token(raw_token))

    # Create an initial AAL2 session
    _, _, session = await repo.sync_account_and_create_session(
        provider_session=ProviderAuthenticatedSession(
            supabase_user_id=supa_id,
            email=f"demote-{supa_id.hex[:6]}@example.test",
            email_verified=True,
            display_name="Demote Test",
            access_token="initial-access",
            refresh_token="initial-refresh",
            expires_at=now - timedelta(seconds=5),
            aal=MfaAssuranceLevel.AAL2,
            mfa_enrolled=True,
            totp_factor_id="factor-demote",
        ),
        new_session=NewSessionRecord(
            token_hash=token_hash,
            csrf_token_hash=csrf_hash,
            supabase_user_id=supa_id,
            aal=MfaAssuranceLevel.AAL2,
            mfa_verified_at=now - timedelta(hours=1),
            encrypted_access_token=cipher.encrypt("initial-access"),
            encrypted_refresh_token=cipher.encrypt("initial-refresh"),
            provider_token_expires_at=now - timedelta(seconds=5),
            idle_expires_at=now + timedelta(minutes=30),
            absolute_expires_at=now + timedelta(hours=8),
            ip_hash="e" * 64,
            user_agent_summary="pytest",
            request_id="req-demote-init",
        ),
    )
    assert session.aal == MfaAssuranceLevel.AAL2

    # Refresh callback returns AAL1 and email_verified=False
    async def fresh_aal1_refresh(rt: str) -> ProviderAuthenticatedSession:
        return ProviderAuthenticatedSession(
            supabase_user_id=supa_id,
            email=f"demote-{supa_id.hex[:6]}@example.test",
            email_verified=False,
            display_name="Demote Test",
            access_token="refreshed-aal1-access",
            refresh_token="refreshed-aal1-refresh",
            expires_at=now + timedelta(hours=1),
            aal=MfaAssuranceLevel.AAL1,
            mfa_enrolled=False,
            totp_factor_id=None,
        )

    updated_session, provider_state = await repo.coordinate_provider_refresh(
        session_id=session.id,
        token_hash=token_hash,
        account_id=account_id,
        expected_generation=session.provider_refresh_generation,
        now=now,
        cipher=cipher,
        refresh_fn=fresh_aal1_refresh,
        request_id="req-demote-refresh",
    )

    assert updated_session.aal == MfaAssuranceLevel.AAL1
    assert updated_session.mfa_verified_at is None
    assert provider_state.email_verified is False

    # Assert persisted session in PostgreSQL is demoted to AAL1 with NULL mfa_verified_at
    db_aal = ledger.scalar(
        "SELECT aal::text FROM lms.application_sessions WHERE id = %s",
        (session.id,),
    )
    db_mfa_time = ledger.scalar(
        "SELECT mfa_verified_at FROM lms.application_sessions WHERE id = %s",
        (session.id,),
    )
    assert db_aal == "aal1"
    assert db_mfa_time is None

    # Assert persisted account in PostgreSQL has email_verified = false
    db_email_verified = ledger.scalar(
        "SELECT email_verified FROM lms.accounts WHERE id = %s",
        (account_id,),
    )
    assert db_email_verified is False
