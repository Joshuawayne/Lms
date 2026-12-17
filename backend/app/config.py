"""Load backend-only configuration independently of the working directory.

Validates database, CORS, Supabase Auth, session encryption, and operational
rate-limit settings. Fails closed when required settings are malformed while
allowing health endpoints to start when optional subsystems are unconfigured.
"""

from __future__ import annotations

from pathlib import Path
from typing import Literal, Self
from urllib.parse import urlsplit

from cryptography.fernet import Fernet
from pydantic import Field, SecretStr, field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

BACKEND_ROOT = Path(__file__).resolve().parents[1]


def _validate_explicit_origin(value: str, label: str) -> str:
    parsed = urlsplit(value)
    if (
        parsed.scheme not in {"http", "https"}
        or not parsed.netloc
        or "*" in value
        or parsed.username
        or parsed.password
        or parsed.path not in {"", "/"}
        or parsed.query
        or parsed.fragment
    ):
        raise ValueError(f"{label} requires an explicit HTTP(S) origin")
    return value.rstrip("/")


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_prefix="LMS_",
        env_file=BACKEND_ROOT / ".env",
        env_file_encoding="utf-8",
        extra="ignore",
        hide_input_in_errors=True,
    )

    environment: Literal["development", "test", "production"] = "development"
    cors_origins: list[str] = ["http://localhost:3000", "http://127.0.0.1:3000"]
    public_app_url: str = "http://127.0.0.1:3000"

    # Public runtime connection (executes SET ROLE lms_api).
    database_url: SecretStr | None = None
    # Restricted portal runtime connection (executes SET ROLE lms_portal).
    portal_database_url: SecretStr | None = None
    database_sslrootcert: Path | None = None

    # Supabase Auth configuration. Verification endpoints are derived strictly
    # from supabase_url rather than accepting arbitrary user-supplied issuers.
    supabase_url: str | None = None
    supabase_publishable_key: SecretStr | None = None
    supabase_secret_key: SecretStr | None = None
    supabase_jwt_legacy_secret: SecretStr | None = None

    # Locally generated Fernet key used to encrypt retained provider tokens at rest.
    auth_token_encryption_key: SecretStr | None = None

    # Session lifetime policies (seconds).
    session_idle_timeout_seconds: int = Field(default=1800, ge=60, le=86400)
    session_absolute_timeout_seconds: int = Field(default=43200, ge=300, le=604800)

    # Shared PostgreSQL rate limits for login, MFA and sensitive auth actions.
    auth_rate_limit: int = Field(default=10, ge=0)
    auth_rate_window_seconds: int = Field(default=60, ge=1)
    trusted_proxy_ips: list[str] = Field(default_factory=list)

    # Public submission protections (see docs/operations/public-submission-protection.md).
    # Counters live in one worker process; an edge proxy/WAF must provide the
    # authoritative limit when more than one worker or instance serves traffic.
    # Set submission_rate_limit to 0 to disable the in-process limiter.
    submission_rate_limit: int = Field(default=10, ge=0)
    submission_rate_window_seconds: int = Field(default=60, ge=1)
    max_request_body_bytes: int = Field(default=16384, ge=1024)

    # Children sign in with a username; their sign-in identity uses <username>@<this domain>.
    # Use a subdomain you control (no mailbox needed); nothing is ever emailed to it.
    learner_login_domain: str = Field(
        default="learners.jjengacode.test",
        pattern=r"^[a-z0-9]([a-z0-9-]*[a-z0-9])?(\.[a-z0-9]([a-z0-9-]*[a-z0-9])?)+$",
    )
    # Shorter sessions when someone signs in on a shared device.
    shared_device_idle_timeout_seconds: int = Field(default=900, ge=60, le=86400)
    shared_device_absolute_timeout_seconds: int = Field(default=7200, ge=300, le=604800)

    # Notifications (see docs/operations/notifications.md). "log" records emails without sending
    # them; "resend" sends through the Resend API. "none" queues emails but never sends them.
    email_provider: Literal["none", "log", "resend"] = "log"
    email_from: str = "Jjenga Code <no-reply@jjengacode.test>"
    email_reply_to: str | None = None
    resend_api_key: SecretStr | None = None
    # Signing secret (whsec_...) of the provider webhook that reports delivery, bounces and
    # complaints to POST /api/v1/webhooks/email/resend.
    email_webhook_secret: SecretStr | None = None
    notifications_worker_enabled: bool = True
    notifications_worker_interval_seconds: float = Field(default=10.0, ge=1.0, le=300.0)

    @field_validator(
        "database_url",
        "portal_database_url",
        "database_sslrootcert",
        "supabase_url",
        "supabase_publishable_key",
        "supabase_secret_key",
        "supabase_jwt_legacy_secret",
        "auth_token_encryption_key",
        "resend_api_key",
        "email_webhook_secret",
        "email_reply_to",
        mode="before",
    )
    @classmethod
    def empty_value_is_unconfigured(cls, value: object) -> object:
        return None if isinstance(value, str) and not value.strip() else value

    @field_validator("database_url", "portal_database_url")
    @classmethod
    def require_postgres_url(cls, value: SecretStr | None) -> SecretStr | None:
        if value is not None:
            parsed = urlsplit(value.get_secret_value())
            if parsed.scheme not in {"postgres", "postgresql"} or not parsed.hostname:
                raise ValueError("Use a PostgreSQL connection URL")
        return value

    @field_validator("cors_origins")
    @classmethod
    def require_explicit_origins(cls, values: list[str]) -> list[str]:
        return [_validate_explicit_origin(value, "CORS") for value in values]

    @field_validator("public_app_url")
    @classmethod
    def require_explicit_public_app_url(cls, value: str) -> str:
        return _validate_explicit_origin(value.strip(), "LMS_PUBLIC_APP_URL")

    @field_validator("supabase_url")
    @classmethod
    def validate_supabase_url(cls, value: str | None) -> str | None:
        if value is None:
            return None
        cleaned = value.strip().rstrip("/")
        parsed = urlsplit(cleaned)
        is_local = parsed.hostname in {"127.0.0.1", "localhost"}
        allowed_schemes = {"https", "http"} if is_local else {"https"}
        if (
            parsed.scheme not in allowed_schemes
            or not parsed.hostname
            or "*" in cleaned
            or parsed.username
            or parsed.password
            or parsed.path not in {"", "/"}
            or parsed.query
            or parsed.fragment
        ):
            raise ValueError(
                "LMS_SUPABASE_URL must be an HTTPS project origin without path or credentials"
            )
        return cleaned

    @field_validator("auth_token_encryption_key")
    @classmethod
    def validate_fernet_key(cls, value: SecretStr | None) -> SecretStr | None:
        if value is None:
            return None
        raw = value.get_secret_value().strip()
        try:
            Fernet(raw.encode("ascii"))
        except Exception as error:
            raise ValueError(
                "LMS_AUTH_TOKEN_ENCRYPTION_KEY must be a valid 32-byte URL-safe base64 Fernet key"
            ) from error
        return SecretStr(raw)

    @model_validator(mode="after")
    def validate_timeouts_and_production_urls(self) -> Self:
        if self.session_absolute_timeout_seconds < self.session_idle_timeout_seconds:
            raise ValueError(
                "LMS_SESSION_ABSOLUTE_TIMEOUT_SECONDS must be >= LMS_SESSION_IDLE_TIMEOUT_SECONDS"
            )
        if self.environment == "production" and not self.public_app_url.startswith("https://"):
            raise ValueError("LMS_PUBLIC_APP_URL must use HTTPS in production")
        if self.email_provider == "resend" and self.resend_api_key is None:
            raise ValueError("LMS_RESEND_API_KEY is required when LMS_EMAIL_PROVIDER=resend")
        return self

    @property
    def supabase_auth_base_url(self) -> str | None:
        """Derived Supabase Auth API base URL."""
        return f"{self.supabase_url}/auth/v1" if self.supabase_url else None

    @property
    def supabase_jwks_url(self) -> str | None:
        """Derived JWKS endpoint for asymmetric JWT signature verification."""
        return f"{self.supabase_url}/auth/v1/.well-known/jwks.json" if self.supabase_url else None

    @property
    def supabase_jwt_issuer(self) -> str | None:
        """Trusted JWT issuer URL derived strictly from the configured project origin."""
        return f"{self.supabase_url}/auth/v1" if self.supabase_url else None

    @property
    def auth_configured(self) -> bool:
        """True when all required settings for real Supabase Auth and portal sessions exist."""
        return bool(
            self.supabase_url
            and self.supabase_publishable_key
            and self.portal_database_url
            and self.auth_token_encryption_key
        )

    @property
    def cookie_secure(self) -> bool:
        """Use Secure and __Host- cookies in production or whenever public_app_url is HTTPS."""
        return self.environment == "production" or self.public_app_url.startswith("https://")

    @property
    def session_cookie_name(self) -> str:
        """Cookie name carrying the opaque browser session identifier."""
        return "__Host-jjenga_session" if self.cookie_secure else "jjenga_session"

    @property
    def csrf_cookie_name(self) -> str:
        """Cookie name carrying the SHA-256 digest of the pre-session CSRF token."""
        return "__Host-jjenga_csrf" if self.cookie_secure else "jjenga_csrf"

    @property
    def allowed_state_change_origins(self) -> set[str]:
        """Set of explicit origins allowed to initiate credentialed state changes."""
        return {*self.cors_origins, self.public_app_url}
