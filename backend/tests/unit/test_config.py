"""Check secret handling, origin validation, and auth settings before startup."""

import pytest
from cryptography.fernet import Fernet
from pydantic import SecretStr, ValidationError

from app.config import Settings


def test_blank_database_values_are_unconfigured() -> None:
    settings = Settings(
        _env_file=None,
        database_url="",
        portal_database_url="",
        database_sslrootcert="",
    )
    assert settings.database_url is None
    assert settings.portal_database_url is None
    assert settings.database_sslrootcert is None


def test_secrets_are_masked_in_settings_representation() -> None:
    fernet_key = Fernet.generate_key().decode("ascii")
    settings = Settings(
        _env_file=None,
        database_url=SecretStr("postgresql://example:private-password@db.example/postgres"),
        portal_database_url=SecretStr(
            "postgresql://portal:private-portal-pass@db.example/postgres"
        ),
        supabase_secret_key=SecretStr("sb_secret_super_private_value"),
        supabase_jwt_legacy_secret=SecretStr("legacy-jwt-secret-value"),
        auth_token_encryption_key=SecretStr(fernet_key),
    )
    rendered = repr(settings)
    assert "private-password" not in rendered
    assert "private-portal-pass" not in rendered
    assert "sb_secret_super_private_value" not in rendered
    assert "legacy-jwt-secret-value" not in rendered
    assert fernet_key not in rendered


@pytest.mark.parametrize("origin", ["*", "https://*.example.com", "https://example.com/path"])
def test_wildcard_or_path_origins_are_rejected(origin: str) -> None:
    with pytest.raises(ValidationError):
        Settings(_env_file=None, cors_origins=[origin])


def test_invalid_fernet_encryption_key_is_rejected() -> None:
    with pytest.raises(ValidationError):
        Settings(_env_file=None, auth_token_encryption_key=SecretStr("not-a-valid-fernet-key"))


def test_idle_timeout_exceeding_absolute_timeout_is_rejected() -> None:
    with pytest.raises(ValidationError):
        Settings(
            _env_file=None,
            session_idle_timeout_seconds=7200,
            session_absolute_timeout_seconds=3600,
        )


def test_derived_supabase_and_cookie_properties() -> None:
    fernet_key = Fernet.generate_key().decode("ascii")
    dev_settings = Settings(
        _env_file=None,
        environment="development",
        public_app_url="http://127.0.0.1:3000",
        supabase_url="https://example.supabase.co/",
        supabase_publishable_key="sb_publishable_test",
        portal_database_url=SecretStr("postgresql://portal:pass@localhost:5432/lms"),
        auth_token_encryption_key=SecretStr(fernet_key),
    )
    assert dev_settings.auth_configured is True
    assert dev_settings.supabase_auth_base_url == "https://example.supabase.co/auth/v1"
    assert (
        dev_settings.supabase_jwks_url
        == "https://example.supabase.co/auth/v1/.well-known/jwks.json"
    )
    assert dev_settings.supabase_jwt_issuer == "https://example.supabase.co/auth/v1"
    assert dev_settings.cookie_secure is False
    assert dev_settings.session_cookie_name == "jjenga_session"
    assert dev_settings.csrf_cookie_name == "jjenga_csrf"

    prod_settings = Settings(
        _env_file=None,
        environment="production",
        public_app_url="https://portal.jengacode.tech",
    )
    assert prod_settings.cookie_secure is True
    assert prod_settings.session_cookie_name == "__Host-jjenga_session"
    assert prod_settings.csrf_cookie_name == "__Host-jjenga_csrf"
