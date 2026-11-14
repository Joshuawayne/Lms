"""Operator CLI tools for Auth configuration checks, local key generation, and first-admin bootstrap.

Never prints secret values, connection strings, tokens, or passwords.
All commands run outside public HTTP routes and never execute automatically at startup.

Commands:
  check-config              Report CONFIGURED / MISSING / INVALID status for each setting in backend/.env.
  generate-encryption-key   Generate LMS_AUTH_TOKEN_ENCRYPTION_KEY locally using cryptography.fernet.Fernet
                            and store it in backend/.env without printing it or overwriting existing settings.
  bootstrap-first-admin     Verify an explicitly specified Supabase Auth user against trusted provider data
                            and map that identity to the initial approved LMS administrator atomically.

Run from the repository root:
  uv run --project backend python scripts/auth_tools.py <command> [options]
"""

from __future__ import annotations

import argparse
import asyncio
import getpass
import json
import os
import re
import sys
import uuid
from pathlib import Path
from typing import Any

import httpx2
import psycopg
from cryptography.fernet import Fernet
from dotenv import dotenv_values
from psycopg.rows import dict_row
from pydantic import ValidationError

REPO_ROOT = Path(__file__).resolve().parents[1]
BACKEND_ROOT = REPO_ROOT / "backend"
ENV_FILE = BACKEND_ROOT / ".env"

sys.path.insert(0, str(BACKEND_ROOT))

from app.config import Settings
from app.infrastructure.database.connection import create_portal_connection_factory
from app.modules.identity.application.errors import JwtVerificationError
from app.modules.identity.domain.values import SignOutScope
from app.modules.identity.infrastructure.jwt_verifier import SupabaseJwtVerifier
from app.modules.identity.infrastructure.supabase_auth import (
    AdminVerifiedUser,
    SupabaseAuthAdapter,
)

_EXPECTED_KEYS: tuple[tuple[str, bool], ...] = (
    ("LMS_ENVIRONMENT", True),
    ("LMS_CORS_ORIGINS", True),
    ("LMS_PUBLIC_APP_URL", True),
    ("LMS_DATABASE_URL", True),
    ("LMS_PORTAL_DATABASE_URL", True),
    ("LMS_DATABASE_SSLROOTCERT", False),
    ("LMS_SUPABASE_URL", True),
    ("LMS_SUPABASE_PUBLISHABLE_KEY", True),
    ("LMS_SUPABASE_SECRET_KEY", False),
    ("LMS_AUTH_TOKEN_ENCRYPTION_KEY", True),
    ("LMS_MIGRATION_DATABASE_URL", False),
    ("LMS_TEST_DATABASE_URL", False),
    ("LMS_TEST_MAINTENANCE_DATABASE_URL", False),
)


def cmd_check_config(_: argparse.Namespace) -> int:
    """Inspect backend/.env presence and typed validation without printing any values."""
    if not ENV_FILE.exists():
        print("backend/.env: MISSING (copy backend/.env.example to backend/.env first)")
        return 1

    raw_values = dotenv_values(ENV_FILE)
    print("# Configuration presence check (values redacted)")
    for key, required_for_auth in _EXPECTED_KEYS:
        val = raw_values.get(key)
        is_set = bool(val and val.strip())
        tag = "required" if required_for_auth else "optional"
        status_label = "CONFIGURED" if is_set else f"MISSING ({tag})"
        print(f"- {key}: {status_label}")

    try:
        settings = Settings(_env_file=ENV_FILE)
    except ValidationError as exc:
        print("\nTyped validation: INVALID")
        for err in exc.errors():
            loc = ".".join(str(part) for part in err.get("loc", ()))
            msg = err.get("msg", "invalid value")
            print(f"  * {loc}: {msg}")
        return 1

    print("\nTyped validation: VALID")
    print(f"Public database configured: {'YES' if settings.database_url else 'NO'}")
    print(f"Portal Auth slice ready:    {'YES' if settings.auth_configured else 'NO'}")
    return 0


def cmd_generate_encryption_key(args: argparse.Namespace) -> int:
    """Generate a Fernet key locally and write it to backend/.env without printing the key."""
    if not ENV_FILE.exists():
        example = BACKEND_ROOT / ".env.example"
        if example.exists():
            ENV_FILE.write_text(example.read_text(encoding="utf-8"), encoding="utf-8")
        else:
            ENV_FILE.write_text("", encoding="utf-8")

    current_values = dotenv_values(ENV_FILE)
    existing = (current_values.get("LMS_AUTH_TOKEN_ENCRYPTION_KEY") or "").strip()
    if existing and not args.rotate:
        try:
            Fernet(existing.encode("ascii"))
            print(
                "LMS_AUTH_TOKEN_ENCRYPTION_KEY is already configured and valid in backend/.env. "
                "Pass --rotate to replace it."
            )
            return 0
        except (ValueError, TypeError):
            print(
                "Existing LMS_AUTH_TOKEN_ENCRYPTION_KEY in backend/.env is invalid; "
                "replacing with a new key."
            )

    new_key = Fernet.generate_key().decode("ascii")
    content = ENV_FILE.read_text(encoding="utf-8")
    pattern = re.compile(r"^LMS_AUTH_TOKEN_ENCRYPTION_KEY=.*$", re.MULTILINE)
    replacement_line = f'LMS_AUTH_TOKEN_ENCRYPTION_KEY="{new_key}"'

    if pattern.search(content):
        updated = pattern.sub(replacement_line, content, count=1)
    else:
        separator = "" if content.endswith("\n") or not content else "\n"
        updated = f"{content}{separator}{replacement_line}\n"

    ENV_FILE.write_text(updated, encoding="utf-8")
    print(
        "Generated and saved LMS_AUTH_TOKEN_ENCRYPTION_KEY in backend/.env (value redacted)."
    )
    return 0


async def _verify_bootstrap_identity(
    settings: Settings,
    *,
    supabase_user_id: uuid.UUID,
    expected_email: str,
) -> AdminVerifiedUser:
    """Verify the target Supabase identity using trusted provider data."""
    if (
        not settings.supabase_url
        or not settings.supabase_publishable_key
        or not settings.supabase_auth_base_url
        or not settings.supabase_jwks_url
        or not settings.supabase_jwt_issuer
    ):
        raise SystemExit(
            "LMS_SUPABASE_URL and LMS_SUPABASE_PUBLISHABLE_KEY must be configured in backend/.env."
        )
    if not settings.supabase_secret_key:
        raise SystemExit(
            "LMS_SUPABASE_SECRET_KEY is required in backend/.env to verify the target identity "
            "against the Supabase Auth Admin API during bootstrap."
        )

    verifier = SupabaseJwtVerifier(
        issuer=settings.supabase_jwt_issuer,
        jwks_url=settings.supabase_jwks_url,
        publishable_key=settings.supabase_publishable_key,
        legacy_hs256_secret=settings.supabase_jwt_legacy_secret,
    )
    adapter = SupabaseAuthAdapter(
        auth_base_url=settings.supabase_auth_base_url,
        publishable_key=settings.supabase_publishable_key,
        jwt_verifier=verifier,
        secret_key=settings.supabase_secret_key,
    )
    verified = await adapter.fetch_admin_user_by_id(supabase_user_id)
    if verified.email.lower() != expected_email.strip().lower():
        raise SystemExit(
            "Refusing bootstrap: Supabase user email does not match the specified --email."
        )
    if not verified.email_verified:
        raise SystemExit(
            "Refusing bootstrap: Target Supabase user email is not verified."
        )
    return verified


def bootstrap_admin_in_database(
    conn: psycopg.Connection[dict[str, Any]],
    *,
    verified_user: AdminVerifiedUser,
    display_name_override: str | None = None,
    allow_additional_admin: bool = False,
) -> uuid.UUID:
    """Atomically approve the account, assign the administrator role, and record audit events.

    Callable directly in isolated database tests as well as from the operator CLI.
    Never creates a learner record or guardian link.
    """
    with conn.transaction():
        existing_admins = conn.execute(
            "SELECT a.id, a.supabase_user_id FROM lms.accounts a "
            "JOIN lms.account_role_assignments r ON r.account_id = a.id "
            "WHERE r.role = 'administrator' AND r.status = 'active' AND a.status = 'active'"
        ).fetchall()

        already_this_user = any(
            row["supabase_user_id"] == verified_user.supabase_user_id
            for row in existing_admins
        )
        if existing_admins and not already_this_user and not allow_additional_admin:
            raise RuntimeError(
                "An active administrator already exists. Pass --allow-additional-admin if intended."
            )

        display_name = (
            display_name_override.strip()
            if display_name_override and display_name_override.strip()
            else verified_user.display_name
        )

        account_row = conn.execute(
            """
            INSERT INTO lms.accounts (
                supabase_user_id,
                email,
                email_verified,
                guardian_verified,
                display_name,
                status,
                approved_at
            ) VALUES (
                %(supabase_user_id)s,
                %(email)s,
                true,
                false,
                %(display_name)s,
                'active',
                now()
            )
            ON CONFLICT (supabase_user_id) DO UPDATE SET
                email = EXCLUDED.email,
                email_verified = true,
                display_name = COALESCE(EXCLUDED.display_name, lms.accounts.display_name),
                status = 'active',
                approved_at = COALESCE(lms.accounts.approved_at, now())
            RETURNING id
            """,
            {
                "supabase_user_id": verified_user.supabase_user_id,
                "email": verified_user.email.strip().lower(),
                "display_name": display_name,
            },
        ).fetchone()
        assert account_row is not None
        account_id: uuid.UUID = account_row["id"]

        conn.execute(
            """
            INSERT INTO lms.account_role_assignments (
                account_id,
                role,
                program_id,
                status,
                assigned_by_account_id
            ) VALUES (
                %(account_id)s,
                'administrator',
                NULL,
                'active',
                %(account_id)s
            )
            ON CONFLICT (
                account_id,
                role,
                COALESCE(program_id, '00000000-0000-0000-0000-000000000000'::uuid)
            ) WHERE status = 'active'
            DO NOTHING
            """,
            {"account_id": account_id},
        )

        conn.execute(
            """
            INSERT INTO lms.identity_audit_events (
                event_type,
                actor_account_id,
                target_account_id,
                session_id,
                request_id,
                detail
            ) VALUES (
                'account_bootstrapped_admin',
                %(account_id)s,
                %(account_id)s,
                NULL,
                'operator-cli-bootstrap',
                %(detail)s::jsonb
            )
            """,
            {
                "account_id": account_id,
                "detail": json.dumps(
                    {
                        "method": "operator_cli",
                        "role": "administrator",
                        "guardian_verified": False,
                    }
                ),
            },
        )
        return account_id


def cmd_bootstrap_first_admin(args: argparse.Namespace) -> int:
    """Verify the target Supabase user and promote it to the initial LMS administrator."""
    if sys.platform == "win32":
        asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())

    try:
        supabase_user_id = uuid.UUID(args.supabase_user_id.strip())
    except ValueError as exc:
        raise SystemExit("--supabase-user-id must be a valid UUID.") from exc

    raw_env = dotenv_values(ENV_FILE)
    migration_url = (raw_env.get("LMS_MIGRATION_DATABASE_URL") or "").strip()
    if not migration_url:
        raise SystemExit(
            "LMS_MIGRATION_DATABASE_URL must be configured in backend/.env to run bootstrap-first-admin."
        )

    settings = Settings(_env_file=ENV_FILE)
    verified_user = asyncio.run(
        _verify_bootstrap_identity(
            settings,
            supabase_user_id=supabase_user_id,
            expected_email=args.email,
        )
    )

    conninfo_dict = psycopg.conninfo.conninfo_to_dict(migration_url)
    sslmode = conninfo_dict.get("sslmode") or (
        "verify-full"
        if settings.database_sslrootcert
        or (conninfo_dict.get("host") not in ("127.0.0.1", "localhost", None))
        else "prefer"
    )
    conninfo_str = psycopg.conninfo.make_conninfo(
        migration_url,
        connect_timeout=5,
        sslmode=sslmode,
        sslrootcert=str(settings.database_sslrootcert)
        if settings.database_sslrootcert
        else None,
    )

    with psycopg.connect(conninfo_str, autocommit=True, row_factory=dict_row) as conn:
        account_id = bootstrap_admin_in_database(
            conn,
            verified_user=verified_user,
            display_name_override=args.display_name,
            allow_additional_admin=args.allow_additional_admin,
        )

    print(
        f"Bootstrapped LMS administrator account {account_id} for Supabase user {supabase_user_id}."
    )
    return 0


async def _diagnose_sign_in_async(email: str, password: str) -> int:
    settings = Settings(_env_file=ENV_FILE)
    if (
        not settings.supabase_url
        or not settings.supabase_publishable_key
        or not settings.supabase_auth_base_url
        or not settings.supabase_jwks_url
        or not settings.supabase_jwt_issuer
    ):
        print(
            "FAIL: LMS_SUPABASE_URL and LMS_SUPABASE_PUBLISHABLE_KEY are required in backend/.env."
        )
        return 1

    clean_email = email.strip().lower()
    auth_base_url = settings.supabase_auth_base_url.rstrip("/")
    token_url = f"{auth_base_url}/token?grant_type=password"
    headers = {
        "Accept": "application/json",
        "Content-Type": "application/json",
        "apikey": settings.supabase_publishable_key.get_secret_value(),
    }

    # Step 1 & 2: Provider sign-in request
    async with httpx2.AsyncClient(timeout=8.0) as client:
        try:
            resp = await client.post(
                token_url,
                headers=headers,
                json={"email": clean_email, "password": password},
            )
        except (httpx2.HTTPError, OSError) as exc:
            print("Failing stage: Upstream transport failure")
            print("Upstream HTTP status: N/A")
            print("Sanitized Auth error code: connection_error")
            print(f"Exception class: {exc.__class__.__name__}")
            return 1

    upstream_status = resp.status_code
    try:
        body = resp.json() if resp.content else {}
    except ValueError:
        body = {}

    sanitized_code = (
        body.get("error_code")
        or body.get("error")
        or body.get("msg")
        or body.get("message")
        or "unknown"
    )

    if upstream_status in {401, 403} and (
        "apikey" in str(sanitized_code).lower()
        or "invalid api key" in str(sanitized_code).lower()
        or "api key not found" in str(sanitized_code).lower()
    ):
        print("Failing stage: 2 (Supabase rejects configured publishable key)")
        print(f"Upstream HTTP status: {upstream_status}")
        print(f"Sanitized Auth error code: {sanitized_code}")
        print("Exception class: InvalidCredentialsError")
        return 1

    if upstream_status != 200:
        print("Failing stage: 1 (Supabase rejects email/password)")
        print(f"Upstream HTTP status: {upstream_status}")
        print(f"Sanitized Auth error code: {sanitized_code}")
        print("Exception class: InvalidCredentialsError")
        return 1

    # Stage 3: Supabase accepted credentials, verify JWT
    access_token = body.get("access_token")
    if not isinstance(access_token, str) or not access_token:
        print(
            "Failing stage: 3 (Supabase accepts credentials, but backend JWT validation fails)"
        )
        print(f"Upstream HTTP status: {upstream_status}")
        print("Sanitized Auth error code: missing_access_token")
        print("Exception class: InvalidCredentialsError")
        return 1

    verifier = SupabaseJwtVerifier(
        issuer=settings.supabase_jwt_issuer,
        jwks_url=settings.supabase_jwks_url,
        publishable_key=settings.supabase_publishable_key,
        legacy_hs256_secret=settings.supabase_jwt_legacy_secret,
    )
    adapter = SupabaseAuthAdapter(
        auth_base_url=settings.supabase_auth_base_url,
        publishable_key=settings.supabase_publishable_key,
        jwt_verifier=verifier,
        secret_key=settings.supabase_secret_key,
    )

    try:
        await verifier.verify_access_token(access_token)
    except JwtVerificationError as exc:
        print(
            "Failing stage: 3 (Supabase accepts credentials, but backend JWT validation fails)"
        )
        print(f"Upstream HTTP status: {upstream_status}")
        print("Sanitized Auth error code: None")
        print(f"Diagnostic category: {exc.diagnostic_category}")
        underlying = (
            exc.__cause__.__class__.__name__
            if exc.__cause__
            else exc.__class__.__name__
        )
        print(f"Exception class: {underlying}")
        try:
            await adapter.sign_out(access_token=access_token, scope=SignOutScope.LOCAL)
        except Exception:  # noqa: BLE001, S110
            pass
        return 1
    except Exception as exc:  # noqa: BLE001
        print(
            "Failing stage: 3 (Supabase accepts credentials, but backend JWT validation fails)"
        )
        print(f"Upstream HTTP status: {upstream_status}")
        print("Sanitized Auth error code: None")
        print("Diagnostic category: Unexpected error during token verification")
        underlying = (
            exc.__cause__.__class__.__name__
            if exc.__cause__
            else exc.__class__.__name__
        )
        print(f"Exception class: {underlying}")
        try:
            await adapter.sign_out(access_token=access_token, scope=SignOutScope.LOCAL)
        except Exception:  # noqa: BLE001, S110
            pass
        return 1

    print("Stage 3 passed: Backend JWT validation succeeded.")

    # Stage 4: Check later application steps
    try:
        await adapter._build_session_from_token_response(body)
        if settings.portal_database_url is not None:
            portal_factory = create_portal_connection_factory(
                settings.portal_database_url, settings.database_sslrootcert
            )
            async with (
                portal_factory() as conn,
                conn.transaction(),
                conn.cursor(row_factory=dict_row) as cur,
            ):
                raw_uid = body.get("user", {}).get("id")
                await cur.execute(
                    "SELECT set_config('lms.supabase_user_id', %(val)s, true)",
                    {"val": str(raw_uid)},
                )
                await cur.execute(
                    "SELECT id, status, email_verified FROM lms.accounts WHERE supabase_user_id = %(uid)s",
                    {"uid": uuid.UUID(raw_uid)},
                )
                acct_row = await cur.fetchone()
                if acct_row is None:
                    raise RuntimeError(
                        "Account record not found in database for verified provider identity"
                    )
                if acct_row["status"] == "revoked":
                    raise RuntimeError("Account is revoked")
    except Exception as exc:  # noqa: BLE001
        print(
            "Failing stage: 4 (Provider and JWT validation succeed, but a later application step fails)"
        )
        print(f"Upstream HTTP status: {upstream_status}")
        print("Sanitized Auth error code: None")
        print(f"Exception class: {exc.__class__.__name__}")
        try:
            await adapter.sign_out(access_token=access_token, scope=SignOutScope.LOCAL)
        except Exception:  # noqa: BLE001, S110
            pass
        return 1

    # Clean up diagnostic provider session
    try:
        await adapter.sign_out(access_token=access_token, scope=SignOutScope.LOCAL)
        print("Diagnostic provider session cleaned up using local sign-out.")
    except Exception as exc:  # noqa: BLE001
        print(f"Warning: diagnostic sign-out cleanup error: {exc.__class__.__name__}")

    print(
        "Success: Provider authentication, JWT verification, and account mapping passed."
    )
    return 0


def cmd_diagnose_sign_in(args: argparse.Namespace) -> int:
    """Run one controlled sign-in attempt and report failing stage without printing secrets."""
    email = args.email.strip().lower()
    password = os.environ.get("LMS_DIAGNOSTIC_PASSWORD")
    if not password:
        password = getpass.getpass(f"Password for {email}: ")

    if sys.platform == "win32":
        asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())

    return asyncio.run(_diagnose_sign_in_async(email=email, password=password))


def main() -> int:
    parser = argparse.ArgumentParser(
        description=__doc__,
        formatter_class=argparse.RawTextHelpFormatter,
    )
    subparsers = parser.add_subparsers(dest="command", required=True)

    check_p = subparsers.add_parser("check-config")
    check_p.set_defaults(handler=cmd_check_config)

    gen_p = subparsers.add_parser("generate-encryption-key")
    gen_p.add_argument(
        "--rotate",
        action="store_true",
        help="Replace an existing valid key in backend/.env",
    )
    gen_p.set_defaults(handler=cmd_generate_encryption_key)

    boot_p = subparsers.add_parser("bootstrap-first-admin")
    boot_p.add_argument(
        "--supabase-user-id",
        required=True,
        help="UUID of the verified Supabase Auth user to promote",
    )
    boot_p.add_argument(
        "--email",
        required=True,
        help="Expected email address of the Supabase Auth user",
    )
    boot_p.add_argument(
        "--display-name",
        default=None,
        help="Optional administrator display name",
    )
    boot_p.add_argument(
        "--allow-additional-admin",
        action="store_true",
        help="Allow promoting an additional administrator when one already exists",
    )
    boot_p.set_defaults(handler=cmd_bootstrap_first_admin)

    diag_p = subparsers.add_parser("diagnose-sign-in")
    diag_p.add_argument(
        "--email",
        required=True,
        help="Email address of the Supabase Auth user to test",
    )
    diag_p.set_defaults(handler=cmd_diagnose_sign_in)

    args = parser.parse_args()
    return int(args.handler(args))


if __name__ == "__main__":
    raise SystemExit(main())
