"""Supabase JWT verification using project JWKS (ES256/RS256) or explicit legacy HS256.

Never trusts unverified decoded claims. Validates cryptographic signature,
fixed project issuer, 'authenticated' audience, expiration, subject UUID, and
authenticator assurance level (aal1 / aal2).
"""

from __future__ import annotations

import time
import uuid
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Any
from urllib.parse import urlsplit

import httpx2
import jwt
from jwt import PyJWK, PyJWKSet
from pydantic import SecretStr

from app.modules.identity.application.errors import (
    AuthServiceUnavailableError,
    JwtClaimsError,
    JwtClockError,
    JwtIssuerAudienceError,
    JwtKeyConversionError,
    JwtKeyResolutionError,
    JwtSignatureError,
    JwtVerificationError,
)
from app.modules.identity.domain.values import MfaAssuranceLevel

_ASYMMETRIC_ALGORITHMS = frozenset({"ES256", "RS256"})
_JWKS_CACHE_TTL_SECONDS = 300.0


@dataclass(frozen=True)
class VerifiedJwtClaims:
    """Validated claims extracted from a signed Supabase access JWT."""

    supabase_user_id: uuid.UUID
    email: str | None
    aal: MfaAssuranceLevel
    expires_at: datetime
    session_id: str | None


class SupabaseJwtVerifier:
    """Verifies Supabase Auth access tokens against the configured project's keys."""

    def __init__(
        self,
        *,
        issuer: str,
        jwks_url: str,
        publishable_key: SecretStr | None = None,
        legacy_hs256_secret: SecretStr | None = None,
        audience: str = "authenticated",
        leeway_seconds: float = 10.0,
        http_transport: httpx2.AsyncBaseTransport | None = None,
    ) -> None:
        self._issuer = issuer.rstrip("/")
        self._jwks_url = jwks_url
        self._publishable_key = publishable_key
        self._legacy_hs256_secret = legacy_hs256_secret
        self._audience = audience
        self._leeway_seconds = leeway_seconds
        self._http_transport = http_transport
        self._cached_jwk_set: PyJWKSet | None = None
        self._cached_at: float = 0.0

        # Derive trusted project issuers strictly from server configuration
        parsed_issuer = urlsplit(self._issuer)
        origin = (
            f"{parsed_issuer.scheme}://{parsed_issuer.netloc}"
            if parsed_issuer.scheme and parsed_issuer.netloc
            else self._issuer
        )
        self._trusted_issuers: set[str] = {
            self._issuer,
            f"{self._issuer}/",
            origin,
            f"{origin}/",
        }

    async def verify_access_token(self, token: str) -> VerifiedJwtClaims:
        """Verify signature and required claims of a Supabase access JWT."""
        if not token or not token.strip():
            raise JwtClaimsError("Access token is missing or empty.")

        try:
            # Inspection of unverified header is strictly limited to extracting 'kid' and 'alg'
            # for JWKS key lookup against the trusted Supabase endpoint.
            # No authentication or authorization decisions trust unverified headers or claims.
            header = jwt.get_unverified_header(token)  # NOSONAR python:S5659
        except jwt.PyJWTError as err:
            raise JwtClaimsError("Token header could not be decoded.") from err

        alg = header.get("alg")
        kid = header.get("kid")

        if alg in _ASYMMETRIC_ALGORITHMS:
            signing_key = await self._resolve_asymmetric_key(kid, alg)
            algorithms = [alg]
        elif alg == "HS256" and self._legacy_hs256_secret is not None:
            signing_key = self._legacy_hs256_secret.get_secret_value()
            algorithms = ["HS256"]
        elif alg == "HS256":
            raise JwtSignatureError(
                "HS256 token rejected: legacy symmetric secret is not configured."
            )
        else:
            raise JwtSignatureError(f"Token algorithm '{alg}' is not in configured allowlist.")

        try:
            payload: dict[str, Any] = jwt.decode(
                token,
                signing_key,
                algorithms=algorithms,
                issuer=self._trusted_issuers,
                audience=self._audience,
                leeway=self._leeway_seconds,
                options={
                    "require": ["sub", "exp", "iss", "aud"],
                    "verify_signature": True,
                    "verify_exp": True,
                    "verify_iss": True,
                    "verify_aud": True,
                },
            )
        except jwt.InvalidIssuerError as err:
            raise JwtIssuerAudienceError(
                "Token issuer does not match trusted project issuer."
            ) from err
        except jwt.InvalidAudienceError as err:
            raise JwtIssuerAudienceError(
                "Token audience does not match configured audience."
            ) from err
        except (
            jwt.ExpiredSignatureError,
            jwt.ImmatureSignatureError,
            jwt.InvalidIssuedAtError,
        ) as err:
            raise JwtClockError("Token timing or expiration validation failed.") from err
        except jwt.InvalidSignatureError as err:
            raise JwtSignatureError("Token cryptographic signature verification failed.") from err
        except jwt.InvalidAlgorithmError as err:
            raise JwtSignatureError("Token algorithm is not permitted.") from err
        except jwt.MissingRequiredClaimError as err:
            raise JwtClaimsError("Required token claim (sub, exp, iss, aud) is missing.") from err
        except (jwt.DecodeError, jwt.InvalidTokenError) as err:
            raise JwtClaimsError("Token payload could not be decoded.") from err
        except jwt.PyJWTError as err:
            raise JwtVerificationError("Token verification failed.") from err

        try:
            raw_sub = payload["sub"]
            sub_uuid = uuid.UUID(raw_sub) if isinstance(raw_sub, str) else uuid.UUID(str(raw_sub))
            exp_ts = int(payload["exp"])
            expires_at = datetime.fromtimestamp(exp_ts, tz=UTC)
        except (ValueError, TypeError, KeyError) as err:
            raise JwtClaimsError("Token 'sub' or 'exp' claim is malformed.") from err

        raw_aal = str(payload.get("aal", "aal1")).lower()
        aal = (
            MfaAssuranceLevel.AAL2
            if raw_aal == MfaAssuranceLevel.AAL2.value
            else MfaAssuranceLevel.AAL1
        )
        raw_email = payload.get("email")
        email = raw_email.strip().lower() if isinstance(raw_email, str) and raw_email else None
        raw_session_id = payload.get("session_id")
        session_id = raw_session_id if isinstance(raw_session_id, str) else None

        return VerifiedJwtClaims(
            supabase_user_id=sub_uuid,
            email=email,
            aal=aal,
            expires_at=expires_at,
            session_id=session_id,
        )

    async def _resolve_asymmetric_key(self, kid: object, alg: str) -> Any:
        jwk_set = await self._get_jwk_set(force_refresh=False)
        key = self._find_key(jwk_set, kid)
        if key is None:
            # Key rotation may have occurred; refresh JWKS once before rejecting.
            jwk_set = await self._get_jwk_set(force_refresh=True)
            key = self._find_key(jwk_set, kid)
        if key is None:
            raise JwtKeyResolutionError(f"No key matching key ID '{kid}' found in trusted JWKS.")
        key_alg = getattr(key, "algorithm_name", None)
        if isinstance(key_alg, str) and key_alg and key_alg != alg:
            raise JwtSignatureError(
                f"Key algorithm '{key_alg}' does not match token algorithm '{alg}'."
            )
        key_use = getattr(key, "public_key_use", None)
        if isinstance(key_use, str) and key_use and key_use != "sig":
            raise JwtKeyResolutionError(f"JWK public_key_use '{key_use}' is not 'sig'.")
        signing_key = getattr(key, "key", None)
        if signing_key is None:
            raise JwtKeyConversionError("Failed to convert JWK to cryptographic key object.")
        return signing_key

    @staticmethod
    def _find_key(jwk_set: PyJWKSet, kid: object) -> PyJWK | None:
        if isinstance(kid, str) and kid:
            for jwk_key in jwk_set.keys:
                if jwk_key.key_id == kid:
                    return jwk_key
            return None
        return jwk_set.keys[0] if len(jwk_set.keys) == 1 else None

    async def _get_jwk_set(self, *, force_refresh: bool) -> PyJWKSet:
        now = time.monotonic()
        if (
            not force_refresh
            and self._cached_jwk_set is not None
            and (now - self._cached_at) < _JWKS_CACHE_TTL_SECONDS
        ):
            return self._cached_jwk_set

        headers = {"Accept": "application/json"}
        if self._publishable_key is not None:
            headers["apikey"] = self._publishable_key.get_secret_value()

        try:
            async with httpx2.AsyncClient(
                timeout=5.0,
                transport=self._http_transport,
            ) as client:
                response = await client.get(self._jwks_url, headers=headers)
        except (httpx2.HTTPError, OSError) as err:
            raise AuthServiceUnavailableError(
                "Could not connect to trusted JWKS endpoint."
            ) from err

        if response.status_code >= 500:
            raise AuthServiceUnavailableError(
                f"Trusted JWKS endpoint returned HTTP {response.status_code}."
            )
        if response.status_code != 200:
            raise JwtKeyResolutionError(
                f"Trusted JWKS endpoint returned HTTP {response.status_code}."
            )

        try:
            data = response.json()
            jwk_set = PyJWKSet.from_dict(data)
        except (ValueError, KeyError, jwt.PyJWTError) as err:
            raise JwtKeyConversionError("Failed to parse JWKS data into usable keys.") from err

        if not jwk_set.keys:
            raise JwtKeyResolutionError("Trusted JWKS contained no usable keys.")

        self._cached_jwk_set = jwk_set
        self._cached_at = now
        return jwk_set
