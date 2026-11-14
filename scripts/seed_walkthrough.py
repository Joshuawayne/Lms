"""Seed an administrator session and a synthetic enrolment application for the live browser walkthrough.

Reuses the isolated test database configuration and target safety guards.
"""

from __future__ import annotations

import hashlib
import json
import secrets
import sys
import uuid
from datetime import UTC, datetime
from pathlib import Path
import psycopg

REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT / "backend" / "tests" / "support"))

from database_target import (
    load_environment,
    resolve_target,
    verify_target,
)


def _get_db_url() -> str:
    target = resolve_target(load_environment())
    if target is None:
        raise SystemExit("LMS_TEST_DATABASE_URL / LMS_TEST_MAINTENANCE_DATABASE_URL not configured.")
    verify_target(target)
    return target.maintenance_url_for(target.database)


def main() -> None:
    session_token = secrets.token_hex(32)
    from app.modules.identity.application.commands import derive_session_csrf_token

    csrf_token = derive_session_csrf_token(session_token)
    token_hash = hashlib.sha256(session_token.encode("utf-8")).hexdigest()
    csrf_hash = hashlib.sha256(csrf_token.encode("utf-8")).hexdigest()

    supa_id = uuid.uuid4()
    acct_email = f"walkthrough.admin.{supa_id.hex[:6]}@jengacode.tech"

    db_url = _get_db_url()
    with psycopg.connect(db_url, autocommit=True) as conn:
        with conn.cursor() as cur:
            # 1. Create administrator account
            cur.execute(
                """
                INSERT INTO lms.accounts (
                    supabase_user_id, email, email_verified, guardian_verified,
                    display_name, status, approved_at
                ) VALUES (%s, %s, true, true, 'Walkthrough Admin', 'active'::lms.account_status, now())
                RETURNING id
                """,
                (supa_id, acct_email),
            )
            account_id = cur.fetchone()[0]

            # 2. Assign active administrator role
            cur.execute(
                """
                INSERT INTO lms.account_role_assignments (account_id, role, status)
                VALUES (%s, 'administrator'::lms.portal_role, 'active')
                """,
                (account_id,),
            )

            from app.modules.identity.infrastructure.in_memory import ReversibleTestCipher

            cipher = ReversibleTestCipher()
            enc_access = cipher.encrypt(f"access-{supa_id}-aal2-1")
            enc_refresh = cipher.encrypt(f"refresh-{supa_id}-aal2-1")

            # 3. Create active AAL2 session
            cur.execute(
                """
                INSERT INTO lms.application_sessions (
                    token_hash, csrf_token_hash, account_id, supabase_user_id,
                    aal, mfa_verified_at, encrypted_access_token, encrypted_refresh_token,
                    provider_token_expires_at, status, created_at, last_activity_at,
                    idle_expires_at, absolute_expires_at
                ) VALUES (
                    %s, %s, %s, %s,
                    'aal2'::lms.mfa_assurance_level, now(),
                    %s, %s, now() + interval '8 hours',
                    'active'::lms.session_status, now(), now(),
                    now() + interval '2 hours', now() + interval '12 hours'
                ) RETURNING id
                """,
                (
                    token_hash,
                    csrf_hash,
                    account_id,
                    supa_id,
                    enc_access,
                    enc_refresh,
                ),
            )
            session_id = cur.fetchone()[0]

            # 4. Find or create a published program
            cur.execute("SELECT id FROM lms.programs WHERE status = 'published' LIMIT 1")
            prog_row = cur.fetchone()
            if prog_row:
                program_id = prog_row[0]
            else:
                prog_slug = f"prog-walkthrough-{supa_id.hex[:6]}"
                cur.execute(
                    """
                    INSERT INTO lms.programs (
                        slug, title, summary, description, pathway, delivery, status, min_age_years, max_age_years,
                        max_enrolments, applications_enabled
                    ) VALUES (
                        %s, 'Walkthrough Robotics Camp', 'Interactive holiday robotics program',
                        'Detailed description of the walkthrough robotics camp.',
                        'holiday'::lms.program_pathway, 'in_person'::lms.program_delivery,
                        'published'::lms.program_status, 10, 16, 25, true
                    ) RETURNING id
                    """,
                    (prog_slug,),
                )
                program_id = cur.fetchone()[0]

            # 5. Create synthetic enrolment application
            ref = f"APP-WLK-{supa_id.hex[:6].upper()}"
            cur.execute(
                """
                INSERT INTO lms.enrolment_applications (
                    reference, program_id, guardian_name, guardian_email, guardian_phone,
                    guardian_relationship, learner_name, learner_age_years, status,
                    notes, declaration_version, declaration_accepted_at, idempotency_key, request_fingerprint
                ) VALUES (
                    %s, %s, 'Ada Lovelace', 'ada.synthetic@example.org', '+254700123456',
                    'parent', 'Byron Lovelace', 12, 'submitted'::lms.application_status,
                    'Walkthrough candidate application', 1, now(), %s, %s
                ) RETURNING id
                """,
                (ref, program_id, uuid.uuid4(), hashlib.sha256(ref.encode()).hexdigest()),
            )
            application_id = cur.fetchone()[0]

    result = {
        "accountId": str(account_id),
        "accountEmail": acct_email,
        "sessionId": str(session_id),
        "sessionToken": session_token,
        "csrfToken": csrf_token,
        "programId": str(program_id),
        "applicationId": str(application_id),
        "applicationRef": ref,
    }
    print(json.dumps(result))


if __name__ == "__main__":
    main()
