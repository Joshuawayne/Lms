"""Narrow server-side adapter for the Supabase Auth HTTP API.

Avoids shared mutable authenticated clients that could mix users across
concurrent requests. Uses the publishable key via the documented `apikey`
header for normal operations and validates all issued access tokens through
SupabaseJwtVerifier. Never includes provider secrets or raw error payloads
in exceptions or logs.
"""

from __future__ import annotations

import uuid
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Any

import httpx2
from pydantic import SecretStr

from app.modules.identity.application.errors import (
    AuthRateLimitExceededError,
    AuthServiceUnavailableError,
    IdentityEmailTakenError,
    IdentityPasswordRejectedError,
    InvalidCredentialsError,
    JwtClaimsError,
    MfaVerificationFailedError,
)
from app.modules.identity.application.ports import (
    IdentityProviderPort,
    ProviderAuthenticatedSession,
    ProviderTotpEnrolment,
)
from app.modules.identity.domain.values import SignOutScope
from app.modules.identity.infrastructure.jwt_verifier import SupabaseJwtVerifier


@dataclass(frozen=True)
class AdminVerifiedUser:
    """Trusted user record fetched from the Supabase Auth Admin API for bootstrap."""

    supabase_user_id: uuid.UUID
    email: str
    email_verified: bool
    display_name: str | None


def _parse_user_metadata_name(user_obj: dict[str, Any]) -> str | None:
    meta = user_obj.get("user_metadata")
    if isinstance(meta, dict):
        for field in ("display_name", "full_name", "name"):
            val = meta.get(field)
            if isinstance(val, str) and val.strip():
                return val.strip()[:200]
    return None


def _extract_totp_factor(user_obj: dict[str, Any]) -> tuple[bool, str | None]:
    """Inspect user.factors for a verified TOTP factor."""
    factors = user_obj.get("factors")
    if not isinstance(factors, list):
        return False, None
    for factor in factors:
        if (
            isinstance(factor, dict)
            and factor.get("factor_type") == "totp"
            and factor.get("status") == "verified"
            and isinstance(factor.get("id"), str)
        ):
            return True, factor["id"]
    return False, None


def _is_user_banned(user_obj: dict[str, Any]) -> bool:
    banned_until = user_obj.get("banned_until")
    if not isinstance(banned_until, str) or not banned_until.strip():
        return False
    if banned_until.startswith("0001-01-01"):
        return False
    try:
        parsed = datetime.fromisoformat(banned_until.replace("Z", "+00:00"))
        return parsed > datetime.now(tz=UTC)
    except ValueError:
        return True


class SupabaseAuthAdapter(IdentityProviderPort):
    """HTTP adapter implementing IdentityProviderPort against Supabase Auth (/auth/v1)."""

    def __init__(
        self,
        *,
        auth_base_url: str,
        publishable_key: SecretStr,
        jwt_verifier: SupabaseJwtVerifier,
        secret_key: SecretStr | None = None,
        timeout_seconds: float = 8.0,
        http_transport: httpx2.AsyncBaseTransport | None = None,
    ) -> None:
        self._base_url = auth_base_url.rstrip("/")
        self._publishable_key = publishable_key
        self._jwt_verifier = jwt_verifier
        self._secret_key = secret_key
        self._timeout = timeout_seconds
        self._transport = http_transport

    def _base_headers(self, *, access_token: str | None = None) -> dict[str, str]:
        headers = {
            "Accept": "application/json",
            "Content-Type": "application/json",
            "apikey": self._publishable_key.get_secret_value(),
        }
        if access_token is not None:
            headers["Authorization"] = f"Bearer {access_token}"
        return headers

    async def _request(
        self,
        method: str,
        path: str,
        *,
        headers: dict[str, str],
        json_body: dict[str, Any] | None = None,
    ) -> httpx2.Response:
        url = f"{self._base_url}/{path.lstrip('/')}"
        try:
            async with httpx2.AsyncClient(
                timeout=self._timeout,
                transport=self._transport,
            ) as client:
                response = await client.request(
                    method,
                    url,
                    headers=headers,
                    json=json_body,
                )
        except (httpx2.HTTPError, OSError) as err:
            raise AuthServiceUnavailableError() from err

        if response.status_code == 429:
            retry_header = response.headers.get("Retry-After", "60")
            retry_seconds = int(retry_header) if retry_header.isdigit() else 60
            raise AuthRateLimitExceededError(retry_seconds)
        if response.status_code >= 500:
            raise AuthServiceUnavailableError()
        return response

    async def _build_session_from_token_response(
        self, payload: dict[str, Any]
    ) -> ProviderAuthenticatedSession:
        access_token = payload.get("access_token")
        refresh_token = payload.get("refresh_token")
        user_obj = payload.get("user")
        if (
            not isinstance(access_token, str)
            or not access_token.strip()
            or not isinstance(refresh_token, str)
            or not refresh_token.strip()
            or not isinstance(user_obj, dict)
        ):
            raise InvalidCredentialsError()

        if _is_user_banned(user_obj):
            raise InvalidCredentialsError()

        claims = await self._jwt_verifier.verify_access_token(access_token)
        raw_user_id = user_obj.get("id")
        if not isinstance(raw_user_id, str) or uuid.UUID(raw_user_id) != claims.supabase_user_id:
            raise JwtClaimsError("User object ID does not match token sub claim.")

        email = str(user_obj.get("email") or claims.email or "").strip().lower()
        if not email:
            raise InvalidCredentialsError()

        email_confirmed_at = user_obj.get("email_confirmed_at")
        email_verified = isinstance(email_confirmed_at, str) and bool(email_confirmed_at.strip())
        mfa_enrolled, totp_factor_id = _extract_totp_factor(user_obj)

        return ProviderAuthenticatedSession(
            supabase_user_id=claims.supabase_user_id,
            email=email,
            email_verified=email_verified,
            display_name=_parse_user_metadata_name(user_obj),
            access_token=access_token,
            refresh_token=refresh_token,
            expires_at=claims.expires_at,
            aal=claims.aal,
            mfa_enrolled=mfa_enrolled,
            totp_factor_id=totp_factor_id,
        )

    async def sign_in_with_password(
        self, *, email: str, password: str
    ) -> ProviderAuthenticatedSession:
        response = await self._request(
            "POST",
            "/token?grant_type=password",
            headers=self._base_headers(),
            json_body={"email": email.strip().lower(), "password": password},
        )
        if response.status_code != 200:
            raise InvalidCredentialsError()
        try:
            data = response.json()
        except ValueError as err:
            raise AuthServiceUnavailableError() from err
        if not isinstance(data, dict):
            raise AuthServiceUnavailableError()
        return await self._build_session_from_token_response(data)

    async def get_user_and_factors(
        self, *, access_token: str, refresh_token: str
    ) -> ProviderAuthenticatedSession:
        claims = await self._jwt_verifier.verify_access_token(access_token)
        response = await self._request(
            "GET",
            "/user",
            headers=self._base_headers(access_token=access_token),
        )
        if response.status_code != 200:
            raise InvalidCredentialsError()
        try:
            user_obj = response.json()
        except ValueError as err:
            raise AuthServiceUnavailableError() from err
        if not isinstance(user_obj, dict) or _is_user_banned(user_obj):
            raise InvalidCredentialsError()

        raw_user_id = user_obj.get("id")
        if not isinstance(raw_user_id, str) or uuid.UUID(raw_user_id) != claims.supabase_user_id:
            raise JwtClaimsError("User object ID does not match token sub claim.")

        email = str(user_obj.get("email") or claims.email or "").strip().lower()
        if not email:
            raise InvalidCredentialsError()

        email_confirmed_at = user_obj.get("email_confirmed_at")
        email_verified = isinstance(email_confirmed_at, str) and bool(email_confirmed_at.strip())
        mfa_enrolled, totp_factor_id = _extract_totp_factor(user_obj)

        return ProviderAuthenticatedSession(
            supabase_user_id=claims.supabase_user_id,
            email=email,
            email_verified=email_verified,
            display_name=_parse_user_metadata_name(user_obj),
            access_token=access_token,
            refresh_token=refresh_token,
            expires_at=claims.expires_at,
            aal=claims.aal,
            mfa_enrolled=mfa_enrolled,
            totp_factor_id=totp_factor_id,
        )

    async def refresh_session(self, *, refresh_token: str) -> ProviderAuthenticatedSession:
        response = await self._request(
            "POST",
            "/token?grant_type=refresh_token",
            headers=self._base_headers(),
            json_body={"refresh_token": refresh_token},
        )
        if response.status_code != 200:
            raise InvalidCredentialsError()
        try:
            data = response.json()
        except ValueError as err:
            raise AuthServiceUnavailableError() from err
        if not isinstance(data, dict):
            raise AuthServiceUnavailableError()
        return await self._build_session_from_token_response(data)

    async def enrol_totp(self, *, access_token: str, friendly_name: str) -> ProviderTotpEnrolment:
        # Clean up any stale unverified TOTP factor with the same friendly name first
        # so interrupted setup attempts can be restarted cleanly.
        user_resp = await self._request(
            "GET",
            "/user",
            headers=self._base_headers(access_token=access_token),
        )
        if user_resp.status_code == 200:
            user_data = user_resp.json()
            factors = user_data.get("factors") if isinstance(user_data, dict) else None
            if isinstance(factors, list):
                for factor in factors:
                    if (
                        isinstance(factor, dict)
                        and factor.get("factor_type") == "totp"
                        and factor.get("status") == "unverified"
                        and isinstance(factor.get("id"), str)
                    ):
                        await self._request(
                            "DELETE",
                            f"/factors/{factor['id']}",
                            headers=self._base_headers(access_token=access_token),
                        )

        response = await self._request(
            "POST",
            "/factors",
            headers=self._base_headers(access_token=access_token),
            json_body={"factor_type": "totp", "friendly_name": friendly_name},
        )
        if response.status_code not in {200, 201}:
            raise MfaVerificationFailedError(
                "Unable to start TOTP authenticator enrolment. Please try again."
            )
        try:
            data = response.json()
        except ValueError as err:
            raise AuthServiceUnavailableError() from err

        totp_info = data.get("totp") if isinstance(data, dict) else None
        factor_id = data.get("id") if isinstance(data, dict) else None
        if (
            not isinstance(factor_id, str)
            or not isinstance(totp_info, dict)
            or not isinstance(totp_info.get("qr_code"), str)
            or not isinstance(totp_info.get("secret"), str)
            or not isinstance(totp_info.get("uri"), str)
        ):
            raise AuthServiceUnavailableError()

        return ProviderTotpEnrolment(
            factor_id=factor_id,
            friendly_name=str(data.get("friendly_name") or friendly_name),
            qr_code=totp_info["qr_code"],
            secret=totp_info["secret"],
            uri=totp_info["uri"],
        )

    async def verify_totp(
        self, *, access_token: str, factor_id: str, code: str
    ) -> ProviderAuthenticatedSession:
        challenge_resp = await self._request(
            "POST",
            f"/factors/{factor_id}/challenge",
            headers=self._base_headers(access_token=access_token),
            json_body={},
        )
        if challenge_resp.status_code not in {200, 201}:
            raise MfaVerificationFailedError()

        challenge_data = challenge_resp.json()
        challenge_id = challenge_data.get("id") if isinstance(challenge_data, dict) else None
        if not isinstance(challenge_id, str) or not challenge_id:
            raise MfaVerificationFailedError()

        verify_resp = await self._request(
            "POST",
            f"/factors/{factor_id}/verify",
            headers=self._base_headers(access_token=access_token),
            json_body={"challenge_id": challenge_id, "code": code},
        )
        if verify_resp.status_code != 200:
            raise MfaVerificationFailedError()

        verify_data = verify_resp.json()
        if not isinstance(verify_data, dict):
            raise AuthServiceUnavailableError()
        return await self._build_session_from_token_response(verify_data)

    async def sign_out(self, *, access_token: str, scope: SignOutScope) -> None:
        response = await self._request(
            "POST",
            f"/logout?scope={scope.value}",
            headers=self._base_headers(access_token=access_token),
        )
        if response.status_code not in {200, 204, 401, 403}:
            raise AuthServiceUnavailableError()

    async def fetch_admin_user_by_id(self, supabase_user_id: uuid.UUID) -> AdminVerifiedUser:
        """Verify an identity using the server secret key for operator bootstrap."""
        if self._secret_key is None:
            raise AuthServiceUnavailableError(
                "LMS_SUPABASE_SECRET_KEY is required to verify users through the Admin API."
            )
        secret_val = self._secret_key.get_secret_value()
        headers = {
            "Accept": "application/json",
            "apikey": secret_val,
            "Authorization": f"Bearer {secret_val}",
        }
        response = await self._request(
            "GET",
            f"/admin/users/{supabase_user_id}",
            headers=headers,
        )
        if response.status_code != 200:
            raise InvalidCredentialsError()
        data = response.json()
        if not isinstance(data, dict) or _is_user_banned(data):
            raise InvalidCredentialsError()
        returned_id = data.get("id")
        if not isinstance(returned_id, str) or uuid.UUID(returned_id) != supabase_user_id:
            raise InvalidCredentialsError()
        email = str(data.get("email") or "").strip().lower()
        email_confirmed_at = data.get("email_confirmed_at")
        email_verified = isinstance(email_confirmed_at, str) and bool(email_confirmed_at.strip())
        return AdminVerifiedUser(
            supabase_user_id=supabase_user_id,
            email=email,
            email_verified=email_verified,
            display_name=_parse_user_metadata_name(data),
        )

    def _admin_headers(self) -> dict[str, str]:
        if self._secret_key is None:
            raise AuthServiceUnavailableError(
                "LMS_SUPABASE_SECRET_KEY is required to create invited accounts."
            )
        secret_val = self._secret_key.get_secret_value()
        return {
            "Accept": "application/json",
            "Content-Type": "application/json",
            "apikey": secret_val,
            "Authorization": f"Bearer {secret_val}",
        }

    async def create_password_user(
        self, *, email: str, password: str, display_name: str
    ) -> uuid.UUID:
        """Create a confirmed email/password identity for an invited parent (Admin API)."""
        response = await self._request(
            "POST",
            "/admin/users",
            headers=self._admin_headers(),
            json_body={
                "email": email,
                "password": password,
                "email_confirm": True,
                "user_metadata": {"full_name": display_name},
            },
        )
        if response.status_code in {200, 201}:
            data = response.json()
            returned = data.get("id") if isinstance(data, dict) else None
            if not isinstance(returned, str):
                raise AuthServiceUnavailableError()
            return uuid.UUID(returned)
        body: dict[str, Any] = {}
        try:
            parsed = response.json()
            body = parsed if isinstance(parsed, dict) else {}
        except ValueError:
            body = {}
        code = str(body.get("error_code") or body.get("code") or "")
        message = str(body.get("msg") or body.get("message") or "")
        if code == "email_exists" or "already" in message.lower():
            raise IdentityEmailTakenError()
        if code == "weak_password" or "password" in message.lower():
            raise IdentityPasswordRejectedError(message or "Choose a stronger password.")
        raise AuthServiceUnavailableError()

    async def delete_user(self, supabase_user_id: uuid.UUID) -> None:
        """Remove an identity created moments ago when the LMS account could not be made."""
        await self._request(
            "DELETE", f"/admin/users/{supabase_user_id}", headers=self._admin_headers()
        )

    async def update_user_password(self, supabase_user_id: uuid.UUID, password: str) -> None:
        """Set a new password for an identity (a parent resetting their child's sign-in)."""
        response = await self._request(
            "PUT",
            f"/admin/users/{supabase_user_id}",
            headers=self._admin_headers(),
            json_body={"password": password},
        )
        if response.status_code in {200, 201}:
            return
        message = ""
        try:
            parsed = response.json()
            if isinstance(parsed, dict):
                message = str(parsed.get("msg") or parsed.get("message") or "")
        except ValueError:
            message = ""
        if response.status_code in {400, 422}:
            raise IdentityPasswordRejectedError(message or "Choose a stronger password.")
        raise AuthServiceUnavailableError()
