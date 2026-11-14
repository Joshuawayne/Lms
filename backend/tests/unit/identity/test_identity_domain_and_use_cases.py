"""Unit tests for identity domain evaluation, token encryption, and use cases."""

from __future__ import annotations

import asyncio
import uuid
from datetime import UTC, datetime, timedelta

import pytest
from cryptography.fernet import Fernet
from pydantic import SecretStr

from app.modules.identity.application.commands import (
    EnrolMfaTotpCommand,
    EnrolMfaTotpUseCase,
    SignInCommand,
    SignInUseCase,
    SignOutCommand,
    SignOutUseCase,
    VerifyMfaTotpCommand,
    VerifyMfaTotpUseCase,
    generate_opaque_token,
    hash_token,
)
from app.modules.identity.application.errors import (
    AccountPendingApprovalError,
    AuthRateLimitExceededError,
    AuthServiceUnavailableError,
    ClientDisconnectedError,
    EmailVerificationRequiredError,
    InsufficientRoleError,
    InvalidCredentialsError,
    MfaRequiredError,
    MfaVerificationFailedError,
    UnauthenticatedError,
)
from app.modules.identity.application.queries import (
    AuthorizeAdminPortalEntryUseCase,
    AuthorizePortalCapabilityUseCase,
    ResolveCurrentUserUseCase,
)
from app.modules.identity.domain.entities import (
    Account,
    ApplicationSession,
    ResolvedUserContext,
    RoleAssignment,
)
from app.modules.identity.domain.values import (
    AccountAccessState,
    AccountStatus,
    MfaAssuranceLevel,
    PortalRole,
    RoleAssignmentStatus,
    SessionStatus,
    SignOutScope,
)
from app.modules.identity.infrastructure.crypto import FernetTokenCipher
from app.modules.identity.infrastructure.in_memory import (
    FakeIdentityProvider,
    FakeProviderUser,
    InMemoryAuthRateLimiter,
    InMemoryIdentityRepository,
    ReversibleTestCipher,
)


def _sample_account(
    *,
    status: AccountStatus = AccountStatus.ACTIVE,
    email_verified: bool = True,
    guardian_verified: bool = False,
) -> Account:
    now = datetime(2026, 11, 2, 12, 0, tzinfo=UTC)
    return Account(
        id=uuid.uuid4(),
        supabase_user_id=uuid.uuid4(),
        email="user@example.org",
        email_verified=email_verified,
        guardian_verified=guardian_verified,
        display_name="Sample User",
        status=status,
        approved_at=now if status == AccountStatus.ACTIVE else None,
        suspended_reason=None,
        created_at=now,
        updated_at=now,
    )


def _sample_session(
    account: Account,
    *,
    aal: MfaAssuranceLevel = MfaAssuranceLevel.AAL1,
    mfa_verified: bool = False,
) -> ApplicationSession:
    now = datetime(2026, 11, 2, 12, 0, tzinfo=UTC)
    return ApplicationSession(
        id=uuid.uuid4(),
        token_hash="a" * 64,
        csrf_token_hash="b" * 64,
        account_id=account.id,
        supabase_user_id=account.supabase_user_id,
        aal=aal,
        mfa_verified_at=now if mfa_verified else None,
        encrypted_access_token=b"enc:access",
        encrypted_refresh_token=b"enc:refresh",
        provider_token_expires_at=now + timedelta(minutes=30),
        provider_refresh_generation=0,
        status=SessionStatus.ACTIVE,
        created_at=now,
        last_activity_at=now,
        idle_expires_at=now + timedelta(minutes=30),
        absolute_expires_at=now + timedelta(hours=8),
    )


def _role(
    account_id: uuid.UUID,
    role: PortalRole,
    *,
    program_id: uuid.UUID | None = None,
) -> RoleAssignment:
    return RoleAssignment(
        id=uuid.uuid4(),
        account_id=account_id,
        role=role,
        program_id=program_id,
        status=RoleAssignmentStatus.ACTIVE,
        assigned_at=datetime(2026, 11, 2, 12, 0, tzinfo=UTC),
    )


def test_resolved_user_context_separates_auth_approval_mfa_and_guardian_verification() -> None:
    # 1. Pending approval account gets no capabilities even with verified email
    pending_acct = _sample_account(status=AccountStatus.PENDING_APPROVAL, email_verified=True)
    pending_ctx = ResolvedUserContext(
        account=pending_acct,
        roles=(),
        session=_sample_session(pending_acct),
        mfa_enrolled=False,
    )
    assert pending_ctx.access_state == AccountAccessState.PENDING_APPROVAL
    assert pending_ctx.allowed_capabilities == ()

    # 2. Active parent with verified email but guardian_verified=False gets no parent access
    parent_unverified = _sample_account(
        status=AccountStatus.ACTIVE, email_verified=True, guardian_verified=False
    )
    parent_ctx_unverified = ResolvedUserContext(
        account=parent_unverified,
        roles=(_role(parent_unverified.id, PortalRole.PARENT),),
        session=_sample_session(parent_unverified),
        mfa_enrolled=False,
    )
    assert parent_ctx_unverified.access_state == AccountAccessState.ACTIVE
    assert "parent:portal:access" not in parent_ctx_unverified.allowed_capabilities

    # 3. Active parent with guardian_verified=True gets parent:portal:access
    parent_verified = _sample_account(
        status=AccountStatus.ACTIVE, email_verified=True, guardian_verified=True
    )
    parent_ctx_verified = ResolvedUserContext(
        account=parent_verified,
        roles=(_role(parent_verified.id, PortalRole.PARENT),),
        session=_sample_session(parent_verified),
        mfa_enrolled=False,
    )
    assert "parent:portal:access" in parent_ctx_verified.allowed_capabilities

    # 4. Active administrator at AAL1 is gated by MFA_REQUIRED
    admin_acct = _sample_account(status=AccountStatus.ACTIVE, email_verified=True)
    admin_aal1_ctx = ResolvedUserContext(
        account=admin_acct,
        roles=(_role(admin_acct.id, PortalRole.ADMINISTRATOR),),
        session=_sample_session(admin_acct, aal=MfaAssuranceLevel.AAL1),
        mfa_enrolled=False,
    )
    assert admin_aal1_ctx.access_state == AccountAccessState.MFA_REQUIRED
    assert admin_aal1_ctx.allowed_capabilities == ("mfa:enrol", "mfa:verify")
    assert "admin:portal:access" not in admin_aal1_ctx.allowed_capabilities

    # 5. Active administrator at AAL2 gets admin portal capabilities
    admin_aal2_ctx = ResolvedUserContext(
        account=admin_acct,
        roles=(_role(admin_acct.id, PortalRole.ADMINISTRATOR),),
        session=_sample_session(admin_acct, aal=MfaAssuranceLevel.AAL2, mfa_verified=True),
        mfa_enrolled=True,
        totp_factor_id="factor-1",
    )
    assert admin_aal2_ctx.access_state == AccountAccessState.ACTIVE
    assert "admin:portal:access" in admin_aal2_ctx.allowed_capabilities


def test_authorize_admin_portal_entry_enforces_status_role_and_aal2() -> None:
    authorizer = AuthorizeAdminPortalEntryUseCase()

    unverified = _sample_account(status=AccountStatus.ACTIVE, email_verified=False)
    unverified_ctx = ResolvedUserContext(
        account=unverified,
        roles=(_role(unverified.id, PortalRole.ADMINISTRATOR),),
        session=_sample_session(unverified, aal=MfaAssuranceLevel.AAL2, mfa_verified=True),
        mfa_enrolled=True,
    )
    with pytest.raises(EmailVerificationRequiredError):
        authorizer.execute(unverified_ctx)

    pending = _sample_account(status=AccountStatus.PENDING_APPROVAL, email_verified=True)
    pending_ctx = ResolvedUserContext(
        account=pending,
        roles=(),
        session=_sample_session(pending, aal=MfaAssuranceLevel.AAL2, mfa_verified=True),
        mfa_enrolled=True,
    )
    with pytest.raises(AccountPendingApprovalError):
        authorizer.execute(pending_ctx)

    teacher = _sample_account(status=AccountStatus.ACTIVE, email_verified=True)
    teacher_ctx = ResolvedUserContext(
        account=teacher,
        roles=(_role(teacher.id, PortalRole.TEACHER),),
        session=_sample_session(teacher, aal=MfaAssuranceLevel.AAL2, mfa_verified=True),
        mfa_enrolled=True,
    )
    with pytest.raises(InsufficientRoleError):
        authorizer.execute(teacher_ctx)

    admin = _sample_account(status=AccountStatus.ACTIVE, email_verified=True)
    admin_ctx = ResolvedUserContext(
        account=admin,
        roles=(_role(admin.id, PortalRole.ADMINISTRATOR),),
        session=_sample_session(admin, aal=MfaAssuranceLevel.AAL1, mfa_verified=False),
        mfa_enrolled=True,
    )
    with pytest.raises(MfaRequiredError):
        authorizer.execute(admin_ctx)


def test_fernet_token_cipher_encrypts_and_rejects_tampered_ciphertext() -> None:
    key = SecretStr(Fernet.generate_key().decode("ascii"))
    cipher = FernetTokenCipher(key)
    ciphertext = cipher.encrypt("provider-secret-refresh-token")
    assert b"provider-secret-refresh-token" not in ciphertext
    assert cipher.decrypt(ciphertext) == "provider-secret-refresh-token"

    with pytest.raises(UnauthenticatedError):
        cipher.decrypt(b"tampered-ciphertext")


@pytest.mark.anyio
async def test_sign_in_mfa_rotation_and_scoped_sign_out_lifecycle() -> None:
    current_time = datetime(2026, 11, 2, 9, 0, tzinfo=UTC)
    provider = FakeIdentityProvider()
    repo = InMemoryIdentityRepository(clock=lambda: current_time)
    cipher = ReversibleTestCipher()
    limiter = InMemoryAuthRateLimiter(clock=lambda: current_time)

    admin_uid = uuid.uuid4()
    provider.register_user(
        FakeProviderUser(
            supabase_user_id=admin_uid,
            email="admin@jengacode.tech",
            password="CorrectHorseBatteryStaple!",
            email_verified=True,
            display_name="Primary Admin",
            valid_totp_code="654321",
        )
    )
    repo.seed_account(
        supabase_user_id=admin_uid,
        email="admin@jengacode.tech",
        status=AccountStatus.ACTIVE,
        email_verified=True,
        roles=(PortalRole.ADMINISTRATOR,),
    )

    sign_in = SignInUseCase(provider, repo, cipher, limiter)
    pre_csrf = generate_opaque_token()
    pre_csrf_hash = hash_token(pre_csrf)

    # 1. Sign in -> creates AAL1 session, requires MFA
    aal1_result = await sign_in.execute(
        SignInCommand(
            email="admin@jengacode.tech",
            password="CorrectHorseBatteryStaple!",
            csrf_header_token=pre_csrf,
            csrf_cookie_hash=pre_csrf_hash,
            client_ip="127.0.0.1",
            user_agent="pytest",
            request_id="req-1",
            idle_timeout_seconds=1800,
            absolute_timeout_seconds=28800,
            rate_limit=10,
            rate_window_seconds=60,
        )
    )
    assert aal1_result.context.access_state == AccountAccessState.MFA_REQUIRED
    aal1_session_token = aal1_result.raw_session_token
    aal1_csrf_token = aal1_result.raw_csrf_token

    # 2. Enrol TOTP factor
    enrol_uc = EnrolMfaTotpUseCase(provider, repo, cipher, limiter)
    enrolment = await enrol_uc.execute(
        EnrolMfaTotpCommand(
            current=aal1_result,
            friendly_name="Admin Phone",
            csrf_header_token=aal1_csrf_token,
            request_id="req-2",
            rate_limit=10,
            rate_window_seconds=60,
        )
    )
    assert enrolment.secret == "JBSWY3DPEHPK3PXP"

    # 3. Verify TOTP code -> rotates session token and CSRF token, elevates to AAL2
    verify_uc = VerifyMfaTotpUseCase(provider, repo, cipher, limiter)
    bad_verify_cmd = VerifyMfaTotpCommand(
        current=aal1_result,
        factor_id=enrolment.factor_id,
        code="000000",
        csrf_header_token=aal1_csrf_token,
        client_ip="127.0.0.1",
        user_agent="pytest",
        request_id="req-3-bad",
        idle_timeout_seconds=1800,
        rate_limit=10,
        rate_window_seconds=60,
    )
    with pytest.raises(MfaVerificationFailedError):
        await verify_uc.execute(bad_verify_cmd)

    aal2_result = await verify_uc.execute(
        VerifyMfaTotpCommand(
            current=aal1_result,
            factor_id=enrolment.factor_id,
            code="654321",
            csrf_header_token=aal1_csrf_token,
            client_ip="127.0.0.1",
            user_agent="pytest",
            request_id="req-3",
            idle_timeout_seconds=1800,
            rate_limit=10,
            rate_window_seconds=60,
        )
    )
    assert aal2_result.context.access_state == AccountAccessState.ACTIVE
    assert aal2_result.context.session.aal == MfaAssuranceLevel.AAL2
    assert aal2_result.raw_session_token != aal1_session_token
    assert aal2_result.raw_csrf_token != aal1_csrf_token

    # 4. Old AAL1 session token is immediately invalid (rotated)
    resolve_uc = ResolveCurrentUserUseCase(provider, repo, cipher)
    with pytest.raises(UnauthenticatedError):
        await resolve_uc.execute(
            raw_session_token=aal1_session_token,
            idle_timeout_seconds=1800,
        )

    # 5. Rotated AAL2 session token resolves cleanly
    resolved = await resolve_uc.execute(
        raw_session_token=aal2_result.raw_session_token,
        idle_timeout_seconds=1800,
    )
    assert resolved.context.session.id == aal2_result.context.session.id

    # 6. Sign out revokes the active session
    sign_out_uc = SignOutUseCase(provider, repo, cipher)
    revoked_count = await sign_out_uc.execute(
        SignOutCommand(
            current=resolved,
            scope=SignOutScope.LOCAL,
            csrf_header_token=resolved.raw_csrf_token,
            request_id="req-4",
        )
    )
    assert revoked_count == 1
    with pytest.raises(UnauthenticatedError):
        await resolve_uc.execute(
            raw_session_token=aal2_result.raw_session_token,
            idle_timeout_seconds=1800,
        )


@pytest.mark.anyio
async def test_concurrent_provider_token_refresh_coordinates_single_refresh() -> None:
    current_time = datetime(2026, 11, 2, 9, 0, tzinfo=UTC)
    provider = FakeIdentityProvider(clock=lambda: current_time)
    repo = InMemoryIdentityRepository(clock=lambda: current_time)
    cipher = ReversibleTestCipher()
    limiter = InMemoryAuthRateLimiter(clock=lambda: current_time)

    uid = uuid.uuid4()
    provider.register_user(
        FakeProviderUser(
            supabase_user_id=uid,
            email="concurrent@jengacode.tech",
            password="Password123!",
            email_verified=True,
        )
    )
    repo.seed_account(
        supabase_user_id=uid,
        email="concurrent@jengacode.tech",
        status=AccountStatus.ACTIVE,
        email_verified=True,
        roles=(PortalRole.TEACHER,),
    )

    sign_in = SignInUseCase(provider, repo, cipher, limiter)
    csrf = generate_opaque_token()
    signed_in = await sign_in.execute(
        SignInCommand(
            email="concurrent@jengacode.tech",
            password="Password123!",
            csrf_header_token=csrf,
            csrf_cookie_hash=hash_token(csrf),
            client_ip="127.0.0.1",
            user_agent="pytest",
            request_id="req-c1",
            idle_timeout_seconds=7200,
            absolute_timeout_seconds=28800,
            rate_limit=10,
            rate_window_seconds=60,
        )
    )

    # Advance clock past provider token expiry (1h) while within LMS session idle timeout (2h)
    current_time = current_time + timedelta(minutes=65)
    resolve_instance_a = ResolveCurrentUserUseCase(provider, repo, cipher)
    resolve_instance_b = ResolveCurrentUserUseCase(provider, repo, cipher)

    results = await asyncio.gather(
        resolve_instance_a.execute(
            raw_session_token=signed_in.raw_session_token,
            idle_timeout_seconds=7200,
        ),
        resolve_instance_b.execute(
            raw_session_token=signed_in.raw_session_token,
            idle_timeout_seconds=7200,
        ),
    )
    assert len(results) == 2
    assert provider.refresh_call_count == 1
    assert results[0].context.session.provider_refresh_generation == 1
    assert results[1].context.session.provider_refresh_generation == 1


@pytest.mark.anyio
async def test_sign_in_rate_limiter_blocks_excessive_attempts() -> None:
    now = datetime(2026, 11, 2, 9, 0, tzinfo=UTC)
    provider = FakeIdentityProvider()
    repo = InMemoryIdentityRepository(clock=lambda: now)
    cipher = ReversibleTestCipher()
    limiter = InMemoryAuthRateLimiter(clock=lambda: now)
    sign_in = SignInUseCase(provider, repo, cipher, limiter)
    csrf = generate_opaque_token()
    csrf_hash = hash_token(csrf)

    bad_sign_in_cmd = SignInCommand(
        email="target@example.org",
        password="wrong",
        csrf_header_token=csrf,
        csrf_cookie_hash=csrf_hash,
        client_ip="127.0.0.1",
        user_agent=None,
        request_id=None,
        idle_timeout_seconds=1800,
        absolute_timeout_seconds=28800,
        rate_limit=2,
        rate_window_seconds=60,
    )

    for _ in range(2):
        with pytest.raises(InvalidCredentialsError):
            await sign_in.execute(bad_sign_in_cmd)

    with pytest.raises(AuthRateLimitExceededError) as exc_info:
        await sign_in.execute(bad_sign_in_cmd)
    assert exc_info.value.retry_after_seconds > 0


@pytest.mark.anyio
async def test_mfa_rotation_fails_if_session_was_revoked_during_verification() -> None:
    now = datetime(2026, 11, 2, 10, 0, tzinfo=UTC)
    provider = FakeIdentityProvider(clock=lambda: now)
    repo = InMemoryIdentityRepository(clock=lambda: now)
    cipher = ReversibleTestCipher()
    limiter = InMemoryAuthRateLimiter(clock=lambda: now)

    uid = uuid.uuid4()
    provider.register_user(
        FakeProviderUser(
            supabase_user_id=uid,
            email="mfa-race@example.org",
            password="Password123!",
            email_verified=True,
            mfa_enrolled=True,
            totp_secret="JBSWY3DPEHPK3PXP",
        )
    )
    repo.seed_account(
        supabase_user_id=uid,
        email="mfa-race@example.org",
        status=AccountStatus.ACTIVE,
        email_verified=True,
        roles=(PortalRole.ADMINISTRATOR,),
    )

    sign_in = SignInUseCase(provider, repo, cipher, limiter)
    csrf = generate_opaque_token()
    signed_in = await sign_in.execute(
        SignInCommand(
            email="mfa-race@example.org",
            password="Password123!",
            csrf_header_token=csrf,
            csrf_cookie_hash=hash_token(csrf),
            client_ip="127.0.0.1",
            user_agent="pytest",
            request_id="req-mfa-race",
            idle_timeout_seconds=1800,
            absolute_timeout_seconds=28800,
            rate_limit=10,
            rate_window_seconds=60,
        )
    )
    old_session = signed_in.context.session

    # Enrol factor
    enrol_use_case = EnrolMfaTotpUseCase(provider, repo, cipher, limiter)
    enrolled = await enrol_use_case.execute(
        EnrolMfaTotpCommand(
            current=signed_in,
            csrf_header_token=signed_in.raw_csrf_token,
            friendly_name="Race Authenticator",
            request_id="req-enrol",
            rate_limit=10,
            rate_window_seconds=60,
        )
    )

    # Synthetic reproduction: Revoke account local session while MFA is in flight
    await repo.revoke_sessions(
        session_id=old_session.id,
        token_hash=old_session.token_hash,
        account_id=signed_in.context.account.id,
        scope=SignOutScope.LOCAL,
        reason="user_logged_out_elsewhere",
    )

    # MFA verification must fail closed and NOT create an active successor
    verify_use_case = VerifyMfaTotpUseCase(provider, repo, cipher, limiter)
    verify_cmd = VerifyMfaTotpCommand(
        current=signed_in,
        factor_id=enrolled.factor_id,
        code="123456",
        csrf_header_token=signed_in.raw_csrf_token,
        client_ip="127.0.0.1",
        user_agent="pytest",
        request_id="req-mfa-complete",
        idle_timeout_seconds=1800,
        rate_limit=10,
        rate_window_seconds=60,
    )
    with pytest.raises(UnauthenticatedError):
        await verify_use_case.execute(verify_cmd)

    # Assert no active sessions exist for this account
    active_sessions = [
        s
        for s in repo.sessions_by_id.values()
        if s.account_id == signed_in.context.account.id and s.status == SessionStatus.ACTIVE
    ]
    assert active_sessions == []


@pytest.mark.anyio
async def test_fresh_provider_aal1_demotes_session_assurance_and_blocks_admin() -> None:
    now = datetime(2026, 11, 2, 10, 0, tzinfo=UTC)
    provider = FakeIdentityProvider(clock=lambda: now)
    repo = InMemoryIdentityRepository(clock=lambda: now)
    cipher = ReversibleTestCipher()
    limiter = InMemoryAuthRateLimiter(clock=lambda: now)

    uid = uuid.uuid4()
    user = FakeProviderUser(
        supabase_user_id=uid,
        email="aal-demote@example.org",
        password="Password123!",
        email_verified=True,
        mfa_enrolled=True,
        totp_secret="JBSWY3DPEHPK3PXP",
    )
    provider.register_user(user)
    repo.seed_account(
        supabase_user_id=uid,
        email="aal-demote@example.org",
        status=AccountStatus.ACTIVE,
        email_verified=True,
        roles=(PortalRole.ADMINISTRATOR,),
    )

    # Sign in and complete MFA to reach AAL2
    sign_in = SignInUseCase(provider, repo, cipher, limiter)
    csrf = generate_opaque_token()
    signed_in = await sign_in.execute(
        SignInCommand(
            email="aal-demote@example.org",
            password="Password123!",
            csrf_header_token=csrf,
            csrf_cookie_hash=hash_token(csrf),
            client_ip="127.0.0.1",
            user_agent="pytest",
            request_id="req-demote-signin",
            idle_timeout_seconds=1800,
            absolute_timeout_seconds=28800,
            rate_limit=10,
            rate_window_seconds=60,
        )
    )
    enrolled = await EnrolMfaTotpUseCase(provider, repo, cipher, limiter).execute(
        EnrolMfaTotpCommand(
            current=signed_in,
            csrf_header_token=signed_in.raw_csrf_token,
            friendly_name="Admin Phone",
            request_id="req-demote-enrol",
            rate_limit=10,
            rate_window_seconds=60,
        )
    )
    elevated = await VerifyMfaTotpUseCase(provider, repo, cipher, limiter).execute(
        VerifyMfaTotpCommand(
            current=signed_in,
            factor_id=enrolled.factor_id,
            code="123456",
            csrf_header_token=signed_in.raw_csrf_token,
            client_ip="127.0.0.1",
            user_agent="pytest",
            request_id="req-demote-verify",
            idle_timeout_seconds=1800,
            rate_limit=10,
            rate_window_seconds=60,
        )
    )
    assert elevated.context.session.aal == MfaAssuranceLevel.AAL2

    # Provider now returns AAL1 (e.g. unenrollment or downgraded assurance)
    provider.users_by_email["aal-demote@example.org"].mfa_enrolled = False
    provider.users_by_email["aal-demote@example.org"].totp_factor_id = None

    # Session resolver inspects fresh provider facts and demotes session assurance
    resolver = ResolveCurrentUserUseCase(provider, repo, cipher)
    reconciled = await resolver.execute(
        raw_session_token=elevated.raw_session_token,
        idle_timeout_seconds=1800,
    )
    assert reconciled.context.session.aal == MfaAssuranceLevel.AAL1
    assert reconciled.context.session.mfa_verified_at is None

    # Authorization gateway rejects entry because AAL2 is strictly required
    gateway = AuthorizeAdminPortalEntryUseCase()
    with pytest.raises(MfaRequiredError):
        gateway.execute(reconciled.context)


@pytest.mark.anyio
async def test_fresh_provider_unverified_email_blocks_admin_entry() -> None:
    now = datetime(2026, 11, 2, 10, 0, tzinfo=UTC)
    provider = FakeIdentityProvider(clock=lambda: now)
    repo = InMemoryIdentityRepository(clock=lambda: now)
    cipher = ReversibleTestCipher()
    limiter = InMemoryAuthRateLimiter(clock=lambda: now)

    uid = uuid.uuid4()
    provider.register_user(
        FakeProviderUser(
            supabase_user_id=uid,
            email="unverify@example.org",
            password="Password123!",
            email_verified=True,
        )
    )
    repo.seed_account(
        supabase_user_id=uid,
        email="unverify@example.org",
        status=AccountStatus.ACTIVE,
        email_verified=True,
        roles=(PortalRole.ADMINISTRATOR,),
    )

    sign_in = SignInUseCase(provider, repo, cipher, limiter)
    csrf = generate_opaque_token()
    signed_in = await sign_in.execute(
        SignInCommand(
            email="unverify@example.org",
            password="Password123!",
            csrf_header_token=csrf,
            csrf_cookie_hash=hash_token(csrf),
            client_ip="127.0.0.1",
            user_agent="pytest",
            request_id="req-unverify",
            idle_timeout_seconds=1800,
            absolute_timeout_seconds=28800,
            rate_limit=10,
            rate_window_seconds=60,
        )
    )

    # Provider reports email_verified = False
    provider.users_by_email["unverify@example.org"].email_verified = False

    resolver = ResolveCurrentUserUseCase(provider, repo, cipher)
    reconciled = await resolver.execute(
        raw_session_token=signed_in.raw_session_token,
        idle_timeout_seconds=1800,
    )
    assert reconciled.context.account.email_verified is False

    # Authorization gateway immediately blocks access with EmailVerificationRequiredError
    authorizer = AuthorizeAdminPortalEntryUseCase()
    with pytest.raises(EmailVerificationRequiredError):
        authorizer.execute(reconciled.context)


@pytest.mark.anyio
async def test_sign_out_use_case_succeeds_even_when_provider_fails() -> None:
    now = datetime(2026, 11, 2, 10, 0, tzinfo=UTC)
    provider = FakeIdentityProvider(clock=lambda: now)
    repo = InMemoryIdentityRepository(clock=lambda: now)
    cipher = ReversibleTestCipher()
    limiter = InMemoryAuthRateLimiter(clock=lambda: now)

    uid = uuid.uuid4()
    provider.register_user(
        FakeProviderUser(
            supabase_user_id=uid,
            email="outage@example.org",
            password="Password123!",
            email_verified=True,
        )
    )
    repo.seed_account(
        supabase_user_id=uid,
        email="outage@example.org",
        status=AccountStatus.ACTIVE,
        email_verified=True,
        roles=(PortalRole.TEACHER,),
    )

    sign_in = SignInUseCase(provider, repo, cipher, limiter)
    csrf = generate_opaque_token()
    signed_in = await sign_in.execute(
        SignInCommand(
            email="outage@example.org",
            password="Password123!",
            csrf_header_token=csrf,
            csrf_cookie_hash=hash_token(csrf),
            client_ip="127.0.0.1",
            user_agent="pytest",
            request_id="req-outage",
            idle_timeout_seconds=1800,
            absolute_timeout_seconds=28800,
            rate_limit=10,
            rate_window_seconds=60,
        )
    )

    # Simulate provider outage on sign-out
    async def failing_sign_out(*, access_token: str, scope: SignOutScope) -> None:
        raise AuthServiceUnavailableError("Provider is down")

    provider.sign_out = failing_sign_out  # type: ignore[method-assign]

    sign_out_use_case = SignOutUseCase(provider, repo, cipher)
    count = await sign_out_use_case.execute(
        SignOutCommand(
            current=signed_in,
            scope=SignOutScope.LOCAL,
            csrf_header_token=signed_in.raw_csrf_token,
            request_id="req-logout",
        )
    )
    assert count == 1

    # Verify session is revoked locally despite upstream failure
    stored = repo.sessions_by_id[signed_in.context.session.id]
    assert stored.status == SessionStatus.REVOKED


@pytest.mark.anyio
async def test_sign_in_aborts_and_prevents_orphaned_session_when_client_disconnects() -> None:
    now = datetime(2026, 11, 2, 10, 0, tzinfo=UTC)
    cipher = ReversibleTestCipher()
    provider = FakeIdentityProvider()
    repo = InMemoryIdentityRepository(clock=lambda: now)
    limiter = InMemoryAuthRateLimiter(clock=lambda: now)

    user_uid = uuid.uuid4()
    provider.register_user(
        FakeProviderUser(
            supabase_user_id=user_uid,
            email="abort-test@jengacode.tech",
            password="CorrectPassword123!",
            email_verified=True,
            display_name="Abort Tester",
        )
    )
    repo.seed_account(
        supabase_user_id=user_uid,
        email="abort-test@jengacode.tech",
        status=AccountStatus.ACTIVE,
        email_verified=True,
        roles=(PortalRole.ADMINISTRATOR,),
    )

    sign_in = SignInUseCase(provider, repo, cipher, limiter)
    csrf = generate_opaque_token()

    # Case 1: Aborted before calling upstream provider
    async def aborted_before() -> bool:
        return True

    with pytest.raises(ClientDisconnectedError):
        await sign_in.execute(
            SignInCommand(
                email="abort-test@jengacode.tech",
                password="CorrectPassword123!",
                csrf_header_token=csrf,
                csrf_cookie_hash=hash_token(csrf),
                client_ip="127.0.0.1",
                user_agent="pytest",
                request_id="req-abort-1",
                idle_timeout_seconds=1800,
                absolute_timeout_seconds=28800,
                rate_limit=10,
                rate_window_seconds=60,
                is_aborted=aborted_before,
            )
        )
    assert len(repo.sessions_by_id) == 0

    # Case 2: Aborted after upstream authentication completes (e.g. client timed out during auth)
    call_count = 0

    async def aborted_after_provider() -> bool:
        nonlocal call_count
        call_count += 1
        # False on first check (before provider), True on second check (after provider)
        return call_count > 1

    with pytest.raises(ClientDisconnectedError):
        await sign_in.execute(
            SignInCommand(
                email="abort-test@jengacode.tech",
                password="CorrectPassword123!",
                csrf_header_token=csrf,
                csrf_cookie_hash=hash_token(csrf),
                client_ip="127.0.0.1",
                user_agent="pytest",
                request_id="req-abort-2",
                idle_timeout_seconds=1800,
                absolute_timeout_seconds=28800,
                rate_limit=10,
                rate_window_seconds=60,
                is_aborted=aborted_after_provider,
            )
        )
    # Crucial assertion: no orphaned session was created in the repository
    assert len(repo.sessions_by_id) == 0


def test_administrator_scope_global_vs_program_assignments_and_revocations() -> None:
    """Administrator capability evaluation distinguishes global authority from program scope."""
    acct = _sample_account(status=AccountStatus.ACTIVE, email_verified=True)
    authorizer = AuthorizePortalCapabilityUseCase()
    program_id = uuid.uuid4()

    # 1. Global administrator: program_id is None, at AAL2 receives all global admin capabilities
    global_admin_role = _role(acct.id, PortalRole.ADMINISTRATOR, program_id=None)
    global_ctx = ResolvedUserContext(
        account=acct,
        roles=(global_admin_role,),
        session=_sample_session(acct, aal=MfaAssuranceLevel.AAL2, mfa_verified=True),
        mfa_enrolled=True,
    )
    assert global_ctx.has_administrator_role is True
    assert global_ctx.has_global_administrator_role is True
    assert global_ctx.has_program_administrator_role is False
    assert "admin:people:read" in global_ctx.allowed_capabilities
    assert "admin:people:write" in global_ctx.allowed_capabilities
    assert "admin:authority:verify" in global_ctx.allowed_capabilities
    assert "admin:accounts:attach" in global_ctx.allowed_capabilities
    assert "admin:applications:match" in global_ctx.allowed_capabilities
    # Authorized for global operations
    assert (
        authorizer.execute(global_ctx, required_capabilities=("admin:people:read",)).account.id
        == acct.id
    )

    # 2. Program-scoped administrator: assigned only to one program
    prog_admin_role = _role(acct.id, PortalRole.ADMINISTRATOR, program_id=program_id)
    prog_ctx = ResolvedUserContext(
        account=acct,
        roles=(prog_admin_role,),
        session=_sample_session(acct, aal=MfaAssuranceLevel.AAL2, mfa_verified=True),
        mfa_enrolled=True,
    )
    assert prog_ctx.has_administrator_role is True
    assert prog_ctx.has_global_administrator_role is False
    assert prog_ctx.has_program_administrator_role is True
    assert "admin:portal:access" in prog_ctx.allowed_capabilities
    assert "admin:programs:read" in prog_ctx.allowed_capabilities
    # Must NOT have global family/people/matching/attachment capabilities
    assert "admin:people:read" not in prog_ctx.allowed_capabilities
    assert "admin:people:write" not in prog_ctx.allowed_capabilities
    assert "admin:authority:verify" not in prog_ctx.allowed_capabilities
    assert "admin:accounts:attach" not in prog_ctx.allowed_capabilities
    assert "admin:applications:match" not in prog_ctx.allowed_capabilities

    # Rejection of global family operations by a program-scoped administrator
    with pytest.raises(InsufficientRoleError):
        authorizer.execute(prog_ctx, required_capabilities=("admin:people:read",))
    with pytest.raises(InsufficientRoleError):
        authorizer.execute(prog_ctx, required_capabilities=("admin:people:write",))
    with pytest.raises(InsufficientRoleError):
        authorizer.execute(prog_ctx, required_capabilities=("admin:authority:verify",))
    with pytest.raises(InsufficientRoleError):
        authorizer.execute(prog_ctx, required_capabilities=("admin:accounts:attach",))
    with pytest.raises(InsufficientRoleError):
        authorizer.execute(prog_ctx, required_capabilities=("admin:applications:match",))

    # 3. Revoked assignments are discarded from active_roles
    revoked_admin_role = RoleAssignment(
        id=uuid.uuid4(),
        account_id=acct.id,
        role=PortalRole.ADMINISTRATOR,
        program_id=None,
        status=RoleAssignmentStatus.REVOKED,
        assigned_at=datetime(2026, 11, 2, 12, 0, tzinfo=UTC),
    )
    revoked_ctx = ResolvedUserContext(
        account=acct,
        roles=(revoked_admin_role,),
        session=_sample_session(acct, aal=MfaAssuranceLevel.AAL2, mfa_verified=True),
        mfa_enrolled=True,
    )
    assert revoked_ctx.active_roles == ()
    assert revoked_ctx.has_administrator_role is False
    assert revoked_ctx.has_global_administrator_role is False
    assert revoked_ctx.access_state == AccountAccessState.PENDING_APPROVAL
    assert revoked_ctx.allowed_capabilities == ()

    # 4. Accounts holding multiple approved roles (e.g. parent + program admin,
    # or teacher + global admin)
    multi_role_ctx = ResolvedUserContext(
        account=_sample_account(
            status=AccountStatus.ACTIVE, email_verified=True, guardian_verified=True
        ),
        roles=(
            _role(acct.id, PortalRole.PARENT),
            _role(acct.id, PortalRole.ADMINISTRATOR, program_id=program_id),
        ),
        session=_sample_session(acct, aal=MfaAssuranceLevel.AAL2, mfa_verified=True),
        mfa_enrolled=True,
    )
    assert multi_role_ctx.has_administrator_role is True
    assert multi_role_ctx.has_global_administrator_role is False
    # Parent capabilities are granted along with program admin capabilities
    assert "parent:portal:access" in multi_role_ctx.allowed_capabilities
    assert "parent:family:read" in multi_role_ctx.allowed_capabilities
    assert "admin:portal:access" in multi_role_ctx.allowed_capabilities
    assert "admin:people:read" not in multi_role_ctx.allowed_capabilities
