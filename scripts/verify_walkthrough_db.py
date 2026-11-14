"""Database query helpers for the live walkthrough.

Reuses the isolated test database configuration and target safety guards.
"""

from __future__ import annotations

import json
import sys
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


def touch_learner(learner_id: str) -> None:
    db_url = _get_db_url()
    with psycopg.connect(db_url, autocommit=True) as conn:
        with conn.cursor() as cur:
            cur.execute(
                "UPDATE lms.learner_profiles SET support_needs_notes = 'concurrent out-of-band edit', updated_at = now() WHERE id = %s",
                (learner_id,),
            )
    print("touched")


def verify_all(guardian_id: str, learner_id: str, application_id: str) -> None:
    db_url = _get_db_url()
    with psycopg.connect(db_url, autocommit=True) as conn:
        with conn.cursor() as cur:
            # 1. Guardian
            cur.execute(
                "SELECT id, first_name, last_name, email FROM lms.guardian_profiles WHERE id = %s",
                (guardian_id,),
            )
            g = cur.fetchone()

            # 2. Learner
            cur.execute(
                "SELECT id, first_name, last_name, date_of_birth, emergency_contact_notes FROM lms.learner_profiles WHERE id = %s",
                (learner_id,),
            )
            l = cur.fetchone()

            # 3. Link
            cur.execute(
                "SELECT id, status, authority_scope, is_primary_contact FROM lms.guardian_learner_links WHERE guardian_profile_id = %s AND learner_profile_id = %s",
                (guardian_id, learner_id),
            )
            link = cur.fetchone()

            # 4. Application
            cur.execute(
                "SELECT id, reference, status, admitted_at, matched_guardian_profile_id, matched_learner_profile_id FROM lms.enrolment_applications WHERE id = %s",
                (application_id,),
            )
            app = cur.fetchone()

    res = {
        "guardian": {"id": str(g[0]), "name": f"{g[1]} {g[2]}", "email": g[3]} if g else None,
        "learner": {"id": str(l[0]), "name": f"{l[1]} {l[2]}", "dob": str(l[3])} if l else None,
        "link": {"id": str(link[0]), "status": link[1], "scope": link[2]} if link else None,
        "application": {
            "id": str(app[0]),
            "ref": app[1],
            "status": app[2],
            "admitted_at": str(app[3]) if app[3] else None,
            "matched_guardian_id": str(app[4]) if app[4] else None,
            "matched_learner_id": str(app[5]) if app[5] else None,
        }
        if app
        else None,
    }
    print(json.dumps(res))


if __name__ == "__main__":
    action = sys.argv[1]
    if action == "touch":
        touch_learner(sys.argv[2])
    elif action == "verify":
        verify_all(sys.argv[2], sys.argv[3], sys.argv[4])
