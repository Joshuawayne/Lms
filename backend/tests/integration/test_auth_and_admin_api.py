"""Integration tests for authentication, CSRF, MFA, current-user context, and admin portal entry."""

from __future__ import annotations

import uuid
from dataclasses import replace
from datetime import UTC, datetime, timedelta

import pytest
from fastapi.testclient import TestClient

from app.bootstrap import create_app
from app.config import Settings
from app.modules.identity.domain.values import AccountStatus, PortalRole
from app.modules.identity.infrastructure.in_memory import (
    FakeIdentityProvider,
    FakeProviderUser,
    InMemoryAuthRateLimiter,
    InMemoryIdentityRepository,
    ReversibleTestCipher,
)


class MutableClock:
    """Controllable clock for deterministic session timeout and rate-limit tests."""

    def __init__(self, initial: datetime) -> None:
        self.now = initial

    def __call__(self) -> datetime:
        return self.now

    def advance(self, **kwargs: int) -> datetime:
        self.now = self.now + timedelta(**kwargs)
        return self.now


@pytest.fixture
def clock() -> MutableClock:
    return MutableClock(datetime(2026, 11, 2, 10, 0, tzinfo=UTC))


@pytest.fixture
def provider() -> FakeIdentityProvider:
    return FakeIdentityProvider()


@pytest.fixture
def identity_repo(clock: MutableClock) -> InMemoryIdentityRepository:
    return InMemoryIdentityRepository(clock=clock)


@pytest.fixture
def rate_limiter(clock: MutableClock) -> InMemoryAuthRateLimiter:
    return InMemoryAuthRateLimiter(clock=clock)


@pytest.fixture
def auth_client(
    provider: FakeIdentityProvider,
    identity_repo: InMemoryIdentityRepository,
    rate_limiter: InMemoryAuthRateLimiter,
) -> TestClient:
    settings = Settings(
        _env_file=None,
        environment="test",
        public_app_url="http://localhost:3000",
        cors_origins=["http://localhost:3000"],
        session_idle_timeout_seconds=1800,
        session_absolute_timeout_seconds=28800,
        auth_rate_limit=5,
        auth_rate_window_seconds=60,
    )
    app = create_app(
        settings=settings,
        identity_provider=provider,
        identity_repository=identity_repo,
        token_cipher=ReversibleTestCipher(),
        auth_rate_limiter=rate_limiter,
    )
    return TestClient(app)


def _fetch_csrf(client: TestClient) -> str:
    resp = client.get("/api/v1/auth/csrf")
    assert resp.status_code == 200
    assert resp.headers.get("cache-control") == "no-store, private"
    assert "jjenga_csrf" in resp.cookies
    token = resp.json()["csrf_token"]
    assert isinstance(token, str)
    assert len(token) > 20
    return token


def test_sign_in_enforces_csrf_and_origin_validation(
    auth_client: TestClient,
    provider: FakeIdentityProvider,
) -> None:
    provider.register_user(
        FakeProviderUser(
            supabase_user_id=uuid.uuid4(),
            email="applicant@example.org",
            password="SecretPassword123!",
        )
    )

    # 1. Missing CSRF token -> 403 Problem Details
    no_csrf_resp = auth_client.post(
        "/api/v1/auth/sign-in",
        json={"email": "applicant@example.org", "password": "SecretPassword123!"},
    )
    assert no_csrf_resp.status_code == 403
    assert no_csrf_resp.headers["content-type"].startswith("application/problem+json")

    # 2. Disallowed Origin header -> 403 Problem Details
    csrf = _fetch_csrf(auth_client)
    bad_origin_resp = auth_client.post(
        "/api/v1/auth/sign-in",
        headers={"X-CSRF-Token": csrf, "Origin": "https://evil.example.org"},
        json={"email": "applicant@example.org", "password": "SecretPassword123!"},
    )
    assert bad_origin_resp.status_code == 403


def test_invalid_credentials_return_401_without_echoing_password_and_rate_limit_429(
    auth_client: TestClient,
    provider: FakeIdentityProvider,
) -> None:
    provider.register_user(
        FakeProviderUser(
            supabase_user_id=uuid.uuid4(),
            email="user@example.org",
            password="RealPassword123!",
        )
    )
    csrf = _fetch_csrf(auth_client)

    for _ in range(5):
        resp = auth_client.post(
            "/api/v1/auth/sign-in",
            headers={"X-CSRF-Token": csrf, "Origin": "http://localhost:3000"},
            json={"email": "user@example.org", "password": "WrongPasswordSecretValue"},
        )
        assert resp.status_code == 401
        assert "WrongPasswordSecretValue" not in resp.text

    # 6th attempt within window -> 429 Too Many Requests with Retry-After header
    rate_limited = auth_client.post(
        "/api/v1/auth/sign-in",
        headers={"X-CSRF-Token": csrf, "Origin": "http://localhost:3000"},
        json={"email": "user@example.org", "password": "WrongPasswordSecretValue"},
    )
    assert rate_limited.status_code == 429
    assert "Retry-After" in rate_limited.headers


def test_unapproved_authenticated_account_is_pending_and_denied_admin_entry(
    auth_client: TestClient,
    provider: FakeIdentityProvider,
) -> None:
    provider.register_user(
        FakeProviderUser(
            supabase_user_id=uuid.uuid4(),
            email="guardian@example.org",
            password="GuardianPassword123!",
            email_verified=True,
            display_name="Grace Guardian",
        )
    )

    csrf = _fetch_csrf(auth_client)
    sign_in_resp = auth_client.post(
        "/api/v1/auth/sign-in",
        headers={"X-CSRF-Token": csrf, "Origin": "http://localhost:3000"},
        json={"email": "guardian@example.org", "password": "GuardianPassword123!"},
    )
    assert sign_in_resp.status_code == 200
    assert "jjenga_session" in sign_in_resp.cookies
    set_cookie_header = sign_in_resp.headers.get("set-cookie", "").lower()
    assert "httponly" in set_cookie_header
    assert "samesite=lax" in set_cookie_header

    body = sign_in_resp.json()
    assert body["account_status"] == "pending_approval"
    assert body["access_state"] == "pending_approval"
    assert body["email_verified"] is True
    assert body["guardian_verified"] is False
    assert body["allowed_capabilities"] == []
    assert body["roles"] == []

    # Attempting to enter /api/v1/admin/entry fails closed with 403 Account Pending Approval
    admin_resp = auth_client.get("/api/v1/admin/entry")
    assert admin_resp.status_code == 403
    assert admin_resp.json()["title"] == "Account Pending Approval"


def test_full_admin_mfa_enrol_verify_session_rotation_entry_and_expiry(
    auth_client: TestClient,
    provider: FakeIdentityProvider,
    identity_repo: InMemoryIdentityRepository,
    clock: MutableClock,
) -> None:
    admin_uid = uuid.uuid4()
    provider.register_user(
        FakeProviderUser(
            supabase_user_id=admin_uid,
            email="admin@jengacode.tech",
            password="AdminStrongPassword!2026",
            email_verified=True,
            display_name="Lead Administrator",
            valid_totp_code="654321",
        )
    )
    admin_account = identity_repo.seed_account(
        supabase_user_id=admin_uid,
        email="admin@jengacode.tech",
        status=AccountStatus.ACTIVE,
        email_verified=True,
        display_name="Lead Administrator",
        roles=(PortalRole.ADMINISTRATOR,),
    )

    # 1. Sign in with password -> AAL1 session, access_state == mfa_required
    pre_csrf = _fetch_csrf(auth_client)
    login_resp = auth_client.post(
        "/api/v1/auth/sign-in",
        headers={"X-CSRF-Token": pre_csrf, "Origin": "http://localhost:3000"},
        json={"email": "admin@jengacode.tech", "password": "AdminStrongPassword!2026"},
    )
    assert login_resp.status_code == 200
    aal1_cookie = login_resp.cookies["jjenga_session"]
    aal1_data = login_resp.json()
    aal1_csrf = aal1_data["csrf_token"]
    assert aal1_data["access_state"] == "mfa_required"
    assert aal1_data["mfa"]["required"] is True
    assert aal1_data["mfa"]["assurance_level"] == "aal1"

    # 2. Admin entry is denied while still at AAL1
    denied_aal1 = auth_client.get("/api/v1/admin/entry")
    assert denied_aal1.status_code == 403
    assert denied_aal1.json()["title"] == "MFA Verification Required"

    # 3. Enrol TOTP factor
    enrol_resp = auth_client.post(
        "/api/v1/auth/mfa/totp/enrol",
        headers={"X-CSRF-Token": aal1_csrf, "Origin": "http://localhost:3000"},
        json={"friendly_name": "Admin Hardware Key"},
    )
    assert enrol_resp.status_code == 200
    enrol_data = enrol_resp.json()
    factor_id = enrol_data["factor_id"]
    assert enrol_data["secret"] == "JBSWY3DPEHPK3PXP"

    # 4. Verify TOTP code -> elevates to AAL2 and rotates session cookie + CSRF token
    verify_resp = auth_client.post(
        "/api/v1/auth/mfa/totp/verify",
        headers={"X-CSRF-Token": aal1_csrf, "Origin": "http://localhost:3000"},
        json={"factor_id": factor_id, "code": "654321"},
    )
    assert verify_resp.status_code == 200
    aal2_cookie = verify_resp.cookies["jjenga_session"]
    aal2_data = verify_resp.json()
    aal2_csrf = aal2_data["csrf_token"]

    assert aal2_cookie != aal1_cookie
    assert aal2_csrf != aal1_csrf
    assert aal2_data["access_state"] == "active"
    assert aal2_data["mfa"]["assurance_level"] == "aal2"
    assert "admin:portal:access" in aal2_data["allowed_capabilities"]

    # 5. Access /api/v1/admin/entry succeeds with 200 OK
    entry_resp = auth_client.get("/api/v1/admin/entry")
    assert entry_resp.status_code == 200
    entry_data = entry_resp.json()
    assert entry_data["portal_status"] == "ready"
    assert entry_data["account_id"] == str(admin_account.id)
    assert entry_data["mfa_assurance"] == "aal2"
    assert "admin:portal:access" in entry_data["granted_permissions"]

    # 6. Replaying the old pre-MFA AAL1 cookie is rejected with 401
    auth_client.cookies.clear()
    auth_client.cookies.set("jjenga_session", aal1_cookie)
    stale_resp = auth_client.get("/api/v1/me")
    assert stale_resp.status_code == 401
    assert stale_resp.json()["title"] == "Authentication Required"

    # Restore valid AAL2 cookie
    auth_client.cookies.clear()
    auth_client.cookies.set("jjenga_session", aal2_cookie)
    assert auth_client.get("/api/v1/me").status_code == 200

    # 7. Advance clock beyond 30-minute idle timeout -> session expires (401)
    clock.advance(minutes=31)
    expired_resp = auth_client.get("/api/v1/admin/entry")
    assert expired_resp.status_code == 401
    assert expired_resp.json()["title"] == "Authentication Required"


def test_account_suspension_and_global_sign_out_revoke_sessions_across_devices(
    provider: FakeIdentityProvider,
    identity_repo: InMemoryIdentityRepository,
    rate_limiter: InMemoryAuthRateLimiter,
) -> None:
    uid = uuid.uuid4()
    provider.register_user(
        FakeProviderUser(
            supabase_user_id=uid,
            email="teacher@jengacode.tech",
            password="TeacherPassword!2026",
            email_verified=True,
        )
    )
    account = identity_repo.seed_account(
        supabase_user_id=uid,
        email="teacher@jengacode.tech",
        status=AccountStatus.ACTIVE,
        email_verified=True,
        roles=(PortalRole.TEACHER,),
    )

    settings = Settings(
        _env_file=None,
        environment="test",
        public_app_url="http://localhost:3000",
        cors_origins=["http://localhost:3000"],
    )
    app = create_app(
        settings=settings,
        identity_provider=provider,
        identity_repository=identity_repo,
        token_cipher=ReversibleTestCipher(),
        auth_rate_limiter=rate_limiter,
    )
    device_a = TestClient(app)
    device_b = TestClient(app)

    csrf_a = _fetch_csrf(device_a)
    login_a = device_a.post(
        "/api/v1/auth/sign-in",
        headers={"X-CSRF-Token": csrf_a, "Origin": "http://localhost:3000"},
        json={"email": "teacher@jengacode.tech", "password": "TeacherPassword!2026"},
    )
    assert login_a.status_code == 200
    session_csrf_a = login_a.json()["csrf_token"]

    csrf_b = _fetch_csrf(device_b)
    login_b = device_b.post(
        "/api/v1/auth/sign-in",
        headers={"X-CSRF-Token": csrf_b, "Origin": "http://localhost:3000"},
        json={"email": "teacher@jengacode.tech", "password": "TeacherPassword!2026"},
    )
    assert login_b.status_code == 200

    # Global sign-out from device A revokes both device A and device B sessions
    sign_out_resp = device_a.post(
        "/api/v1/auth/sign-out",
        headers={"X-CSRF-Token": session_csrf_a, "Origin": "http://localhost:3000"},
        json={"scope": "global"},
    )
    assert sign_out_resp.status_code == 200
    assert sign_out_resp.json()["revoked_session_count"] == 2

    assert device_a.get("/api/v1/me").status_code == 401
    assert device_b.get("/api/v1/me").status_code == 401

    # Suspend account -> sign-in returns AccountAccessState.SUSPENDED with no capabilities
    identity_repo.accounts[account.id] = replace(account, status=AccountStatus.SUSPENDED)
    csrf_c = _fetch_csrf(device_a)
    suspended_login = device_a.post(
        "/api/v1/auth/sign-in",
        headers={"X-CSRF-Token": csrf_c, "Origin": "http://localhost:3000"},
        json={"email": "teacher@jengacode.tech", "password": "TeacherPassword!2026"},
    )
    assert suspended_login.status_code == 200
    assert suspended_login.json()["access_state"] == "suspended"
    assert suspended_login.json()["allowed_capabilities"] == []
    denied_suspended = device_a.get("/api/v1/admin/entry")
    assert denied_suspended.status_code == 403
    assert denied_suspended.json()["title"] == "Account Suspended"


def test_two_api_instances_share_sessions_refresh_and_revocation(
    clock: MutableClock,
) -> None:
    """Verify two separate FastAPI app instances share session state, refresh, and revocation."""
    provider = FakeIdentityProvider(clock=clock)
    identity_repo = InMemoryIdentityRepository(clock=clock)
    rate_limiter = InMemoryAuthRateLimiter(clock=clock)
    cipher = ReversibleTestCipher()

    uid = uuid.uuid4()
    provider.register_user(
        FakeProviderUser(
            supabase_user_id=uid,
            email="multi@jengacode.tech",
            password="MultiInstancePassword!2026",
            email_verified=True,
        )
    )
    identity_repo.seed_account(
        supabase_user_id=uid,
        email="multi@jengacode.tech",
        status=AccountStatus.ACTIVE,
        email_verified=True,
        roles=(PortalRole.TEACHER,),
    )

    settings = Settings(
        _env_file=None,
        environment="test",
        public_app_url="http://localhost:3000",
        cors_origins=["http://localhost:3000"],
        session_idle_timeout_seconds=7200,
        session_absolute_timeout_seconds=28800,
    )
    app_instance_1 = create_app(
        settings=settings,
        identity_provider=provider,
        identity_repository=identity_repo,
        token_cipher=cipher,
        auth_rate_limiter=rate_limiter,
    )
    app_instance_2 = create_app(
        settings=settings,
        identity_provider=provider,
        identity_repository=identity_repo,
        token_cipher=cipher,
        auth_rate_limiter=rate_limiter,
    )
    client_1 = TestClient(app_instance_1)
    client_2 = TestClient(app_instance_2)

    csrf = _fetch_csrf(client_1)
    login = client_1.post(
        "/api/v1/auth/sign-in",
        headers={"X-CSRF-Token": csrf, "Origin": "http://localhost:3000"},
        json={"email": "multi@jengacode.tech", "password": "MultiInstancePassword!2026"},
    )
    assert login.status_code == 200
    session_cookie = login.cookies["jjenga_session"]
    session_csrf = login.json()["csrf_token"]

    # Instance 2 recognizes the session created on Instance 1 and coordinates provider refresh
    client_2.cookies.set("jjenga_session", session_cookie)
    clock.advance(minutes=65)
    me_on_2 = client_2.get("/api/v1/me")
    assert me_on_2.status_code == 200
    assert provider.refresh_call_count == 1

    # Subsequent call on Instance 1 reuses the refreshed provider token without refreshing again
    me_on_1 = client_1.get("/api/v1/me")
    assert me_on_1.status_code == 200
    assert provider.refresh_call_count == 1

    # Sign-out on Instance 2 immediately revokes access on Instance 1
    out_resp = client_2.post(
        "/api/v1/auth/sign-out",
        headers={"X-CSRF-Token": session_csrf, "Origin": "http://localhost:3000"},
        json={"scope": "local"},
    )
    assert out_resp.status_code == 200
    assert client_1.get("/api/v1/me").status_code == 401


def test_sign_out_succeeds_and_revokes_locally_when_provider_fails(
    auth_client: TestClient,
    provider: FakeIdentityProvider,
    identity_repo: InMemoryIdentityRepository,
) -> None:
    """When upstream Supabase is down, sign-out must still revoke locally and clear cookies."""
    uid = uuid.uuid4()
    provider.register_user(
        FakeProviderUser(
            supabase_user_id=uid,
            email="resilient-logout@example.test",
            password="LogoutPassword123!",
            email_verified=True,
        )
    )
    identity_repo.seed_account(
        supabase_user_id=uid,
        email="resilient-logout@example.test",
        status=AccountStatus.ACTIVE,
        email_verified=True,
        roles=(PortalRole.TEACHER,),
    )

    csrf = _fetch_csrf(auth_client)
    login_resp = auth_client.post(
        "/api/v1/auth/sign-in",
        headers={"X-CSRF-Token": csrf, "Origin": "http://localhost:3000"},
        json={"email": "resilient-logout@example.test", "password": "LogoutPassword123!"},
    )
    assert login_resp.status_code == 200
    session_csrf = login_resp.json()["csrf_token"]
    old_cookie = auth_client.cookies.get("jjenga_session")
    assert old_cookie is not None

    # Simulate provider failure during sign-out
    provider.simulate_sign_out_failure = True

    logout_resp = auth_client.post(
        "/api/v1/auth/sign-out",
        headers={"X-CSRF-Token": session_csrf, "Origin": "http://localhost:3000"},
        json={"scope": "local"},
    )
    assert logout_resp.status_code == 200
    assert logout_resp.json() == {
        "status": "signed_out",
        "scope": "local",
        "revoked_session_count": 1,
    }
    # Cookies cleared in response headers
    assert "jjenga_session" in logout_resp.headers.get("set-cookie", "")

    # Replay old session cookie -> must be rejected with 401
    auth_client.cookies.set("jjenga_session", old_cookie)
    me_resp = auth_client.get("/api/v1/me")
    assert me_resp.status_code == 401


def test_sign_out_fails_with_503_and_retains_cookie_when_database_fails(
    auth_client: TestClient,
    provider: FakeIdentityProvider,
    identity_repo: InMemoryIdentityRepository,
) -> None:
    """When local database is offline during sign-out, fail with 503 and do not clear cookies."""
    uid = uuid.uuid4()
    provider.register_user(
        FakeProviderUser(
            supabase_user_id=uid,
            email="db-fail-logout@example.test",
            password="LogoutPassword123!",
            email_verified=True,
        )
    )
    identity_repo.seed_account(
        supabase_user_id=uid,
        email="db-fail-logout@example.test",
        status=AccountStatus.ACTIVE,
        email_verified=True,
        roles=(PortalRole.TEACHER,),
    )

    csrf = _fetch_csrf(auth_client)
    login_resp = auth_client.post(
        "/api/v1/auth/sign-in",
        headers={"X-CSRF-Token": csrf, "Origin": "http://localhost:3000"},
        json={"email": "db-fail-logout@example.test", "password": "LogoutPassword123!"},
    )
    assert login_resp.status_code == 200
    session_csrf = login_resp.json()["csrf_token"]
    old_cookie = auth_client.cookies.get("jjenga_session")

    # Simulate database failure during revocation
    identity_repo.simulate_db_failure = True

    logout_resp = auth_client.post(
        "/api/v1/auth/sign-out",
        headers={"X-CSRF-Token": session_csrf, "Origin": "http://localhost:3000"},
        json={"scope": "local"},
    )
    assert logout_resp.status_code == 503
    # When DB fails, cookie is not cleared with Max-Age=0
    set_cookie_header = logout_resp.headers.get("set-cookie", "")
    assert "Max-Age=0" not in set_cookie_header

    # Reset failure and verify session is still intact (browser reload after failed logout)
    identity_repo.simulate_db_failure = False
    auth_client.cookies.set("jjenga_session", old_cookie)
    me_resp = auth_client.get("/api/v1/me")
    assert me_resp.status_code == 200


def test_logout_racing_with_mfa_completion_blocks_elevation(
    auth_client: TestClient,
    provider: FakeIdentityProvider,
    identity_repo: InMemoryIdentityRepository,
) -> None:
    """A session revoked before MFA completion cannot be elevated to AAL2."""
    uid = uuid.uuid4()
    user = provider.register_user(
        FakeProviderUser(
            supabase_user_id=uid,
            email="mfa-race@example.test",
            password="AdminPassword123!",
            email_verified=True,
        )
    )
    identity_repo.seed_account(
        supabase_user_id=uid,
        email="mfa-race@example.test",
        status=AccountStatus.ACTIVE,
        email_verified=True,
        roles=(PortalRole.ADMINISTRATOR,),
    )

    csrf = _fetch_csrf(auth_client)
    login_resp = auth_client.post(
        "/api/v1/auth/sign-in",
        headers={"X-CSRF-Token": csrf, "Origin": "http://localhost:3000"},
        json={"email": "mfa-race@example.test", "password": "AdminPassword123!"},
    )
    assert login_resp.status_code == 200
    session_csrf = login_resp.json()["csrf_token"]
    old_cookie = auth_client.cookies.get("jjenga_session")

    # Enrol MFA
    enrol_resp = auth_client.post(
        "/api/v1/auth/mfa/totp/enrol",
        headers={"X-CSRF-Token": session_csrf, "Origin": "http://localhost:3000"},
        json={"friendly_name": "Admin Hardware Key"},
    )
    assert enrol_resp.status_code == 200
    factor_id = enrol_resp.json()["factor_id"]
    code = user.valid_totp_code

    # Logout occurs before verification completes
    logout_resp = auth_client.post(
        "/api/v1/auth/sign-out",
        headers={"X-CSRF-Token": session_csrf, "Origin": "http://localhost:3000"},
        json={"scope": "local"},
    )
    assert logout_resp.status_code == 200

    # Verification attempt with the revoked session's credentials
    auth_client.cookies.set("jjenga_session", old_cookie)
    verify_resp = auth_client.post(
        "/api/v1/auth/mfa/totp/verify",
        headers={"X-CSRF-Token": session_csrf, "Origin": "http://localhost:3000"},
        json={"factor_id": factor_id, "code": code},
    )
    assert verify_resp.status_code == 401
    assert "authentication required" in verify_resp.text.lower()
