"""Unit tests for SupabaseJwtVerifier and SupabaseAuthAdapter HTTP flows."""

from __future__ import annotations

import json
import uuid
from datetime import UTC, datetime, timedelta
from typing import Any

import httpx2
import jwt
import pytest
from cryptography.hazmat.primitives.asymmetric import ec
from jwt.algorithms import ECAlgorithm
from pydantic import SecretStr

from app.modules.identity.application.errors import (
    AuthRateLimitExceededError,
    AuthServiceUnavailableError,
    InvalidCredentialsError,
    JwtClaimsError,
    JwtClockError,
    JwtIssuerAudienceError,
    JwtKeyResolutionError,
    JwtSignatureError,
    JwtVerificationError,
    MfaVerificationFailedError,
)
from app.modules.identity.domain.values import MfaAssuranceLevel, SignOutScope
from app.modules.identity.infrastructure.jwt_verifier import SupabaseJwtVerifier
from app.modules.identity.infrastructure.supabase_auth import SupabaseAuthAdapter

ISSUER = "https://example.supabase.co/auth/v1"
JWKS_URL = f"{ISSUER}/.well-known/jwks.json"


def _generate_ec_keypair() -> tuple[ec.EllipticCurvePrivateKey, dict[str, Any]]:
    private_key = ec.generate_private_key(ec.SECP256R1())
    jwk_dict = json.loads(ECAlgorithm.to_jwk(private_key.public_key()))
    jwk_dict["kid"] = "test-ec-kid-1"
    jwk_dict["use"] = "sig"
    jwk_dict["alg"] = "ES256"
    return private_key, jwk_dict


def _mint_es256_token(
    private_key: ec.EllipticCurvePrivateKey,
    *,
    sub: uuid.UUID,
    email: str = "admin@jengacode.tech",
    aal: str = "aal1",
    iss: str = ISSUER,
    aud: str = "authenticated",
    exp_offset_seconds: int = 3600,
    kid: str = "test-ec-kid-1",
) -> str:
    now = datetime.now(tz=UTC)
    payload = {
        "sub": str(sub),
        "email": email,
        "aal": aal,
        "iss": iss,
        "aud": aud,
        "iat": int(now.timestamp()),
        "exp": int((now + timedelta(seconds=exp_offset_seconds)).timestamp()),
        "session_id": str(uuid.uuid4()),
    }
    return jwt.encode(payload, private_key, algorithm="ES256", headers={"kid": kid})


@pytest.mark.anyio
async def test_jwt_verifier_validates_es256_token_against_jwks() -> None:
    private_key, jwk_dict = _generate_ec_keypair()
    user_id = uuid.uuid4()

    def handler(request: httpx2.Request) -> httpx2.Response:
        assert str(request.url) == JWKS_URL
        return httpx2.Response(200, json={"keys": [jwk_dict]})

    verifier = SupabaseJwtVerifier(
        issuer=ISSUER,
        jwks_url=JWKS_URL,
        publishable_key=SecretStr("sb_publishable_test"),
        http_transport=httpx2.MockTransport(handler),
    )

    token = _mint_es256_token(private_key, sub=user_id, aal="aal2")
    claims = await verifier.verify_access_token(token)
    assert claims.supabase_user_id == user_id
    assert claims.aal == MfaAssuranceLevel.AAL2
    assert claims.email == "admin@jengacode.tech"


@pytest.mark.anyio
async def test_jwt_verifier_rejects_expired_wrong_claims_and_unconfigured_hs256() -> None:
    private_key, jwk_dict = _generate_ec_keypair()
    user_id = uuid.uuid4()

    transport = httpx2.MockTransport(lambda _req: httpx2.Response(200, json={"keys": [jwk_dict]}))
    verifier = SupabaseJwtVerifier(
        issuer=ISSUER,
        jwks_url=JWKS_URL,
        http_transport=transport,
    )

    # Expired token
    expired_token = _mint_es256_token(private_key, sub=user_id, exp_offset_seconds=-120)
    with pytest.raises(JwtClockError) as exc_info:
        await verifier.verify_access_token(expired_token)
    assert isinstance(exc_info.value, JwtVerificationError)
    assert exc_info.value.diagnostic_category == "Expiry, issued-at or system-clock validation"
    assert exc_info.value.__cause__.__class__.__name__ == "ExpiredSignatureError"

    # Wrong issuer
    bad_iss = _mint_es256_token(private_key, sub=user_id, iss="https://evil.example/auth/v1")
    with pytest.raises(JwtIssuerAudienceError) as exc_info:
        await verifier.verify_access_token(bad_iss)
    assert exc_info.value.diagnostic_category == "Issuer or audience mismatch"
    assert exc_info.value.__cause__.__class__.__name__ == "InvalidIssuerError"

    # Wrong audience
    bad_aud = _mint_es256_token(private_key, sub=user_id, aud="anon")
    with pytest.raises(JwtIssuerAudienceError) as exc_info:
        await verifier.verify_access_token(bad_aud)
    assert exc_info.value.diagnostic_category == "Issuer or audience mismatch"
    assert exc_info.value.__cause__.__class__.__name__ == "InvalidAudienceError"

    # HS256 rejected when legacy secret is not configured
    hs256_token = jwt.encode(
        {
            "sub": str(user_id),
            "iss": ISSUER,
            "aud": "authenticated",
            "exp": int((datetime.now(tz=UTC) + timedelta(hours=1)).timestamp()),
        },
        "some-legacy-secret-at-least-32-bytes-long",
        algorithm="HS256",
    )
    with pytest.raises(JwtSignatureError) as exc_info:
        await verifier.verify_access_token(hs256_token)
    assert exc_info.value.diagnostic_category == "Signature or algorithm validation"

    # HS256 accepted only when legacy_hs256_secret is explicitly configured
    legacy_verifier = SupabaseJwtVerifier(
        issuer=ISSUER,
        jwks_url=JWKS_URL,
        legacy_hs256_secret=SecretStr("some-legacy-secret-at-least-32-bytes-long"),
        http_transport=transport,
    )
    verified_legacy = await legacy_verifier.verify_access_token(hs256_token)
    assert verified_legacy.supabase_user_id == user_id

    # Tampered signature rejected
    valid_token = _mint_es256_token(private_key, sub=user_id)
    tampered_sig = valid_token[:-4] + ("AAAA" if valid_token[-4:] != "AAAA" else "BBBB")
    with pytest.raises(JwtSignatureError) as exc_info:
        await verifier.verify_access_token(tampered_sig)
    assert exc_info.value.diagnostic_category == "Signature or algorithm validation"
    assert exc_info.value.__cause__.__class__.__name__ == "InvalidSignatureError"

    # Tampered payload rejected
    parts = valid_token.split(".")
    tampered_payload = f"{parts[0]}.eyJuZXciOiAidmFsdWUifQ.{parts[2]}"
    with pytest.raises(JwtSignatureError):
        await verifier.verify_access_token(tampered_payload)

    # Unsigned token / algorithm "none" rejected
    unsigned_token = jwt.encode(
        {
            "sub": str(user_id),
            "iss": ISSUER,
            "aud": "authenticated",
            "exp": int((datetime.now(tz=UTC) + timedelta(hours=1)).timestamp()),
        },
        key="",
        algorithm="none",
    )
    with pytest.raises(JwtSignatureError):
        await verifier.verify_access_token(unsigned_token)

    # Disallowed algorithm rejected
    disallowed_alg_token = jwt.encode(
        {
            "sub": str(user_id),
            "iss": ISSUER,
            "aud": "authenticated",
            "exp": int((datetime.now(tz=UTC) + timedelta(hours=1)).timestamp()),
        },
        "disallowed-algorithm-test-secret-at-least-sixty-four-bytes-in-length!",
        algorithm="HS512",
    )
    with pytest.raises(JwtSignatureError):
        await verifier.verify_access_token(disallowed_alg_token)

    # Untrusted external key not present in JWKS rejected
    untrusted_key, _ = _generate_ec_keypair()
    untrusted_token = _mint_es256_token(untrusted_key, sub=user_id, kid="untrusted-kid")
    with pytest.raises(JwtKeyResolutionError) as exc_info:
        await verifier.verify_access_token(untrusted_token)
    assert exc_info.value.diagnostic_category == "JWKS retrieval or signing-key selection"

    # Missing sub claim rejected
    now = datetime.now(tz=UTC)
    no_sub_payload = {
        "iss": ISSUER,
        "aud": "authenticated",
        "exp": int((now + timedelta(hours=1)).timestamp()),
    }
    no_sub_token = jwt.encode(
        no_sub_payload, private_key, algorithm="ES256", headers={"kid": "test-ec-kid-1"}
    )
    with pytest.raises(JwtClaimsError) as exc_info:
        await verifier.verify_access_token(no_sub_token)
    assert exc_info.value.diagnostic_category == "Required-claim or claim-parsing failures"

    # Invalid UUID sub claim rejected
    bad_uuid_payload = {
        "sub": "not-a-valid-uuid",
        "iss": ISSUER,
        "aud": "authenticated",
        "exp": int((now + timedelta(hours=1)).timestamp()),
    }
    bad_uuid_token = jwt.encode(
        bad_uuid_payload, private_key, algorithm="ES256", headers={"kid": "test-ec-kid-1"}
    )
    with pytest.raises(JwtClaimsError) as exc_info:
        await verifier.verify_access_token(bad_uuid_token)
    assert exc_info.value.diagnostic_category == "Required-claim or claim-parsing failures"


@pytest.mark.anyio
async def test_supabase_auth_adapter_sign_in_totp_verify_and_error_translation() -> None:
    private_key, jwk_dict = _generate_ec_keypair()
    user_id = uuid.uuid4()
    factor_id = "factor-totp-123"
    recorded_logout_scopes: list[str | None] = []

    def handler(request: httpx2.Request) -> httpx2.Response:
        path = request.url.path
        query = request.url.query.decode("utf-8")

        if path.endswith("/.well-known/jwks.json"):
            return httpx2.Response(200, json={"keys": [jwk_dict]})

        if path.endswith("/token") and "grant_type=password" in query:
            body = json.loads(request.content.decode("utf-8"))
            if body.get("password") == "outage":
                return httpx2.Response(503, json={"message": "upstream failure"})
            if body.get("password") == "ratelimit":
                return httpx2.Response(429, headers={"Retry-After": "45"})
            if body.get("password") != "ValidPassword!123":
                return httpx2.Response(400, json={"error": "invalid_grant"})
            access_jwt = _mint_es256_token(private_key, sub=user_id, aal="aal1")
            return httpx2.Response(
                200,
                json={
                    "access_token": access_jwt,
                    "refresh_token": "refresh-token-1",
                    "user": {
                        "id": str(user_id),
                        "email": body["email"],
                        "email_confirmed_at": "2026-11-01T10:00:00Z",
                        "user_metadata": {"full_name": "Ada Admin"},
                        "factors": [],
                    },
                },
            )

        if path.endswith("/user") and request.method == "GET":
            return httpx2.Response(
                200,
                json={
                    "id": str(user_id),
                    "email": "admin@jengacode.tech",
                    "email_confirmed_at": "2026-11-01T10:00:00Z",
                    "factors": [
                        {
                            "id": factor_id,
                            "factor_type": "totp",
                            "status": "verified",
                        }
                    ],
                },
            )

        if path.endswith("/factors") and request.method == "POST":
            return httpx2.Response(
                200,
                json={
                    "id": factor_id,
                    "friendly_name": "Jjenga Code Authenticator",
                    "totp": {
                        "qr_code": "<svg></svg>",
                        "secret": "JBSWY3DPEHPK3PXP",
                        "uri": "otpauth://totp/JjengaCode:admin?secret=JBSWY3DPEHPK3PXP",
                    },
                },
            )

        if path.endswith(f"/factors/{factor_id}/challenge") and request.method == "POST":
            return httpx2.Response(200, json={"id": "challenge-999"})

        if path.endswith(f"/factors/{factor_id}/verify") and request.method == "POST":
            body = json.loads(request.content.decode("utf-8"))
            if body.get("code") != "123456":
                return httpx2.Response(422, json={"message": "Invalid TOTP code"})
            aal2_jwt = _mint_es256_token(private_key, sub=user_id, aal="aal2")
            return httpx2.Response(
                200,
                json={
                    "access_token": aal2_jwt,
                    "refresh_token": "refresh-token-2",
                    "user": {
                        "id": str(user_id),
                        "email": "admin@jengacode.tech",
                        "email_confirmed_at": "2026-11-01T10:00:00Z",
                        "factors": [
                            {
                                "id": factor_id,
                                "factor_type": "totp",
                                "status": "verified",
                            }
                        ],
                    },
                },
            )

        if path.endswith("/logout") and request.method == "POST":
            recorded_logout_scopes.append(request.url.params.get("scope"))
            return httpx2.Response(204)

        return httpx2.Response(404)

    transport = httpx2.MockTransport(handler)
    verifier = SupabaseJwtVerifier(
        issuer=ISSUER,
        jwks_url=JWKS_URL,
        publishable_key=SecretStr("sb_publishable_test"),
        http_transport=transport,
    )
    adapter = SupabaseAuthAdapter(
        auth_base_url=ISSUER,
        publishable_key=SecretStr("sb_publishable_test"),
        jwt_verifier=verifier,
        http_transport=transport,
    )

    # 1. Invalid password -> InvalidCredentialsError
    with pytest.raises(InvalidCredentialsError):
        await adapter.sign_in_with_password(email="admin@jengacode.tech", password="WrongPassword")

    # 2. Provider 503 -> AuthServiceUnavailableError
    with pytest.raises(AuthServiceUnavailableError):
        await adapter.sign_in_with_password(email="admin@jengacode.tech", password="outage")

    # 3. Provider 429 -> AuthRateLimitExceededError
    with pytest.raises(AuthRateLimitExceededError) as rate_err:
        await adapter.sign_in_with_password(email="admin@jengacode.tech", password="ratelimit")
    assert rate_err.value.retry_after_seconds == 45

    # 4. Valid sign-in -> returns AAL1 session
    session = await adapter.sign_in_with_password(
        email="admin@jengacode.tech", password="ValidPassword!123"
    )
    assert session.supabase_user_id == user_id
    assert session.aal == MfaAssuranceLevel.AAL1
    assert session.display_name == "Ada Admin"

    # 5. Enrol TOTP factor
    enrolment = await adapter.enrol_totp(
        access_token=session.access_token,
        friendly_name="Jjenga Code Authenticator",
    )
    assert enrolment.factor_id == factor_id
    assert enrolment.secret == "JBSWY3DPEHPK3PXP"

    # 6. Verify TOTP factor (wrong code fails, right code elevates to AAL2)
    with pytest.raises(MfaVerificationFailedError):
        await adapter.verify_totp(
            access_token=session.access_token,
            factor_id=factor_id,
            code="000000",
        )

    aal2_session = await adapter.verify_totp(
        access_token=session.access_token,
        factor_id=factor_id,
        code="123456",
    )
    assert aal2_session.aal == MfaAssuranceLevel.AAL2
    assert aal2_session.mfa_enrolled is True

    # 7. Sign out local and global
    await adapter.sign_out(access_token=aal2_session.access_token, scope=SignOutScope.LOCAL)
    await adapter.sign_out(access_token=aal2_session.access_token, scope=SignOutScope.GLOBAL)
    assert recorded_logout_scopes == ["local", "global"]


@pytest.mark.anyio
async def test_jwt_verifier_es256_issuer_origin_and_clock_skew_tolerance() -> None:
    private_key, jwk_dict = _generate_ec_keypair()
    user_id = uuid.uuid4()

    transport = httpx2.MockTransport(lambda _req: httpx2.Response(200, json={"keys": [jwk_dict]}))
    verifier = SupabaseJwtVerifier(
        issuer=ISSUER,
        jwks_url=JWKS_URL,
        leeway_seconds=10.0,
        http_transport=transport,
    )

    # 1. Trailing slash on issuer succeeds
    trailing_slash_token = _mint_es256_token(private_key, sub=user_id, iss=f"{ISSUER}/")
    claims_slash = await verifier.verify_access_token(trailing_slash_token)
    assert claims_slash.supabase_user_id == user_id

    # 2. Bare origin of the configured project succeeds
    bare_origin_token = _mint_es256_token(
        private_key, sub=user_id, iss="https://example.supabase.co"
    )
    claims_bare = await verifier.verify_access_token(bare_origin_token)
    assert claims_bare.supabase_user_id == user_id

    # 3. Slight clock skew (5 seconds past exp) is tolerated by 10s leeway
    skewed_token = _mint_es256_token(private_key, sub=user_id, exp_offset_seconds=-5)
    claims_skewed = await verifier.verify_access_token(skewed_token)
    assert claims_skewed.supabase_user_id == user_id

    # 4. Larger clock skew (30 seconds past exp) is rejected with JwtClockError
    far_expired_token = _mint_es256_token(private_key, sub=user_id, exp_offset_seconds=-30)
    with pytest.raises(JwtClockError) as exc_info:
        await verifier.verify_access_token(far_expired_token)
    assert exc_info.value.diagnostic_category == "Expiry, issued-at or system-clock validation"
