"""Committed database fixtures that are always removed afterwards."""

from __future__ import annotations

import hashlib
import uuid
from typing import Any

import psycopg
from psycopg.rows import dict_row

from .database_target import DatabaseTarget

FIXTURE_SLUG_PREFIX = "it-"

# Availability states for program fixtures.  Values are fixed SQL fragments (never user
# input), so interpolating them below cannot inject anything.
_PROGRAM_STATES: dict[str, dict[str, str]] = {
    "open": {
        "status": "published",
        "enabled": "true",
        "opens": "now() - interval '1 hour'",
        "closes": "now() + interval '10 days'",
    },
    "draft": {
        "status": "draft",
        "enabled": "true",
        "opens": "now() - interval '1 day'",
        "closes": "now() + interval '10 days'",
    },
    "disabled": {
        "status": "published",
        "enabled": "false",
        "opens": "now() - interval '1 day'",
        "closes": "now() + interval '10 days'",
    },
    "future": {
        "status": "published",
        "enabled": "true",
        "opens": "now() + interval '5 days'",
        "closes": "now() + interval '20 days'",
    },
    "expired": {
        "status": "published",
        "enabled": "true",
        "opens": "now() - interval '20 days'",
        "closes": "now() - interval '1 day'",
    },
}


class FixtureLedger:
    """Create committed fixtures through the maintenance role and delete them afterwards.

    Everything created here is registered, so ``cleanup`` removes exactly those rows (audit
    events, applications, programs) even when the test failed half-way.
    """

    def __init__(self, target: DatabaseTarget) -> None:
        self._url = target.maintenance_url_for(target.database)
        self._run = uuid.uuid4().hex[:8]
        self._program_ids: list[uuid.UUID] = []
        self._account_ids: list[uuid.UUID] = []
        self._supabase_user_ids: list[uuid.UUID] = []
        self._rate_limit_keys: list[str] = []
        self._guardian_profile_ids: list[uuid.UUID] = []
        self._learner_profile_ids: list[uuid.UUID] = []
        self._guardian_learner_link_ids: list[uuid.UUID] = []
        self._guardian_authority_check_ids: list[uuid.UUID] = []
        self._document_acceptance_ids: list[uuid.UUID] = []
        self._guardian_consent_ids: list[uuid.UUID] = []
        self._consent_event_ids: list[uuid.UUID] = []
        self._document_version_ids: list[uuid.UUID] = []

    def connect(self) -> psycopg.Connection[dict[str, Any]]:
        return psycopg.connect(self._url, autocommit=True, row_factory=dict_row)

    def create_program(self, purpose: str, state: str = "open") -> uuid.UUID:
        spec = _PROGRAM_STATES[state]
        slug = f"{FIXTURE_SLUG_PREFIX}{self._run}-{purpose}-{state}"
        with self.connect() as conn:
            row = conn.execute(
                f"""
                INSERT INTO lms.programs (
                    pathway, title, slug, summary, description, delivery, status,
                    applications_enabled, applications_open_at, applications_close_at,
                    starts_on, ends_on, min_age_years, max_age_years, display_order
                ) VALUES (
                    'saturday_club', %(title)s, %(slug)s, 'Fixture', 'Fixture program',
                    'in_person', '{spec["status"]}', {spec["enabled"]},
                    {spec["opens"]}, {spec["closes"]},
                    '2027-01-01', '2027-04-01', 7, 17, 1
                ) RETURNING id
                """,  # type: ignore[arg-type]
                {"title": f"Fixture {purpose} {state}", "slug": slug},
            ).fetchone()
        assert row is not None
        program_id: uuid.UUID = row["id"]
        self._program_ids.append(program_id)
        return program_id

    def create_application(self, program_id: uuid.UUID, *, reference: str) -> uuid.UUID:
        """Insert an application plus its audit event directly (bypassing the API role)."""
        with self.connect() as conn:
            row = conn.execute(
                """
                INSERT INTO lms.enrolment_applications (
                    idempotency_key, request_fingerprint, program_id, guardian_name,
                    guardian_email, guardian_relationship, learner_name, learner_age_years,
                    declaration_version, reference
                ) VALUES (%s, %s, %s, 'Fixture Guardian', 'fixture@example.test', 'parent',
                          'Fixture Learner', 10, 1, %s)
                RETURNING id
                """,
                (uuid.uuid4(), "c" * 64, program_id, reference),
            ).fetchone()
            assert row is not None
            application_id: uuid.UUID = row["id"]
            conn.execute(
                "INSERT INTO lms.application_audit_events (application_id, event_type) "
                "VALUES (%s, 'submitted')",
                (application_id,),
            )
        return application_id

    def close_applications(self, program_id: uuid.UUID) -> None:
        with self.connect() as conn:
            conn.execute(
                "UPDATE lms.programs SET applications_enabled = false, "
                "applications_close_at = now() - interval '1 hour' WHERE id = %s",
                (program_id,),
            )

    def scalar(self, query: str, params: tuple[object, ...] = ()) -> Any:
        """Run an independent maintenance query and return its single value."""
        with self.connect() as conn:
            row = conn.execute(query, params).fetchone()  # type: ignore[call-overload]
        assert row is not None
        return next(iter(row.values()))

    def register_supabase_user(self, supabase_user_id: uuid.UUID) -> uuid.UUID:
        """Track a synthetic Supabase user UUID so its account/sessions are removed on cleanup."""
        self._supabase_user_ids.append(supabase_user_id)
        return supabase_user_id

    def register_rate_limit_key(self, key: str) -> str:
        """Track a rate-limit bucket key so it is removed on cleanup."""
        self._rate_limit_keys.append(key)
        return key

    def register_guardian_profile(self, guardian_id: uuid.UUID) -> uuid.UUID:
        """Track a guardian profile UUID created via API so it is removed on cleanup."""
        self._guardian_profile_ids.append(guardian_id)
        return guardian_id

    def register_learner_profile(self, learner_id: uuid.UUID) -> uuid.UUID:
        """Track a learner profile UUID created via API so it is removed on cleanup."""
        self._learner_profile_ids.append(learner_id)
        return learner_id

    def create_account(
        self,
        *,
        supabase_user_id: uuid.UUID | None = None,
        email: str | None = None,
        status: str = "pending_approval",
        email_verified: bool = True,
        guardian_verified: bool = False,
        roles: tuple[str, ...] = (),
    ) -> tuple[uuid.UUID, uuid.UUID]:
        """Insert a committed LMS account and optional role assignments via the maintenance role."""
        supa_id = supabase_user_id or uuid.uuid4()
        acct_email = (email or f"it-{self._run}-{supa_id.hex[:8]}@example.test").lower()
        self._supabase_user_ids.append(supa_id)
        with self.connect() as conn:
            row = conn.execute(
                """
                INSERT INTO lms.accounts (
                    supabase_user_id, email, email_verified, guardian_verified,
                    display_name, status, approved_at
                ) VALUES (
                    %s, %s, %s, %s, 'Fixture Account', %s::lms.account_status,
                    CASE WHEN %s = 'active' THEN now() ELSE NULL END
                ) RETURNING id
                """,
                (supa_id, acct_email, email_verified, guardian_verified, status, status),
            ).fetchone()
            assert row is not None
            account_id: uuid.UUID = row["id"]
            self._account_ids.append(account_id)
            for role in roles:
                conn.execute(
                    """
                    INSERT INTO lms.account_role_assignments (
                        account_id, role, status
                    ) VALUES (%s, %s::lms.portal_role, 'active')
                    """,
                    (account_id, role),
                )
        return account_id, supa_id

    def create_session(
        self,
        *,
        account_id: uuid.UUID,
        supabase_user_id: uuid.UUID,
        aal: str = "aal2",
        status: str = "active",
        expired: bool = False,
    ) -> str:
        """Insert an application session and return its 64-character hex token_hash."""
        token_hash = hashlib.sha256(uuid.uuid4().bytes).hexdigest()
        csrf_hash = hashlib.sha256(uuid.uuid4().bytes).hexdigest()
        created_expr = "now() - interval '10 hours'" if expired else "now() - interval '5 minutes'"
        expires_expr = "now() - interval '1 hour'" if expired else "now() + interval '8 hours'"
        with self.connect() as conn:
            conn.execute(
                f"""
                INSERT INTO lms.application_sessions (
                    token_hash, csrf_token_hash, account_id, supabase_user_id,
                    aal, mfa_verified_at, encrypted_access_token, encrypted_refresh_token,
                    provider_token_expires_at, status, created_at, last_activity_at,
                    idle_expires_at, absolute_expires_at
                ) VALUES (
                    %s, %s, %s, %s,
                    %s::lms.mfa_assurance_level,
                    CASE WHEN %s = 'aal2' THEN {created_expr} ELSE NULL END,
                    %s, %s,
                    {expires_expr}, %s::lms.session_status,
                    {created_expr}, {created_expr},
                    {expires_expr}, {expires_expr}
                )
                """,
                (
                    token_hash,
                    csrf_hash,
                    account_id,
                    supabase_user_id,
                    aal,
                    aal,
                    b"encrypted-access",
                    b"encrypted-refresh",
                    status,
                ),
            )
        return token_hash

    def _ensure_reviewer_account(self) -> uuid.UUID:
        """Create or reuse an active administrator account for verified fixture records."""
        if not hasattr(self, "_default_reviewer_id") or self._default_reviewer_id is None:
            reviewer_id, _ = self.create_account(status="active", roles=("administrator",))
            self._default_reviewer_id: uuid.UUID | None = reviewer_id
        return self._default_reviewer_id

    def create_guardian_profile(
        self,
        *,
        account_id: uuid.UUID | None = None,
        first_name: str = "Jane",
        last_name: str = "Wanjiku",
        email: str = "jane@example.com",
        phone: str | None = "+254700000001",
        identity_verified: bool = False,
        verified_by_account_id: uuid.UUID | None = None,
    ) -> uuid.UUID:
        if identity_verified and verified_by_account_id is None:
            verified_by_account_id = self._ensure_reviewer_account()
        with self.connect() as conn:
            row = conn.execute(
                """
                INSERT INTO lms.guardian_profiles (
                    account_id, first_name, last_name, email, phone,
                    identity_verified, identity_verified_at, verified_by_account_id
                ) VALUES (
                    %s, %s, %s, %s, %s,
                    %s, CASE WHEN %s THEN now() ELSE NULL END, %s
                ) RETURNING id
                """,
                (
                    account_id,
                    first_name,
                    last_name,
                    email,
                    phone,
                    identity_verified,
                    identity_verified,
                    verified_by_account_id,
                ),
            ).fetchone()
            assert row is not None
            gid: uuid.UUID = row["id"]
            self._guardian_profile_ids.append(gid)
            return gid

    def create_learner_profile(
        self,
        *,
        account_id: uuid.UUID | None = None,
        first_name: str = "David",
        last_name: str = "Wanjiku",
        date_of_birth: str | None = "2015-05-10",
        support_needs_notes: str | None = None,
    ) -> uuid.UUID:
        with self.connect() as conn:
            row = conn.execute(
                """
                INSERT INTO lms.learner_profiles (
                    account_id, first_name, last_name, date_of_birth, support_needs_notes
                ) VALUES (%s, %s, %s, %s::date, %s)
                RETURNING id
                """,
                (account_id, first_name, last_name, date_of_birth, support_needs_notes),
            ).fetchone()
            assert row is not None
            lid: uuid.UUID = row["id"]
            self._learner_profile_ids.append(lid)
            return lid

    def create_guardian_learner_link(
        self,
        *,
        guardian_profile_id: uuid.UUID,
        learner_profile_id: uuid.UUID,
        relationship: str = "parent",
        authority_scope: str = "full_legal_guardian",
        status: str = "verified",
        verified_by_account_id: uuid.UUID | None = None,
        can_access_records: bool = True,
    ) -> uuid.UUID:
        if status == "verified" and verified_by_account_id is None:
            verified_by_account_id = self._ensure_reviewer_account()
        revoked_by: uuid.UUID | None = None
        if status == "revoked":
            revoked_by = verified_by_account_id or self._ensure_reviewer_account()
            verified_by_account_id = None
            can_access_records = False
        elif status != "verified":
            verified_by_account_id = None
            can_access_records = False
        if authority_scope == "emergency_only":
            can_access_records = False
        with self.connect() as conn:
            row = conn.execute(
                """
                INSERT INTO lms.guardian_learner_links (
                    guardian_profile_id, learner_profile_id, relationship,
                    authority_scope, status, can_access_records,
                    verified_at, verified_by_account_id,
                    revoked_at, revoked_by_account_id
                ) VALUES (
                    %s, %s, %s::lms.guardian_relationship,
                    %s::lms.guardian_authority_scope, %s::lms.guardian_authority_status, %s,
                    CASE WHEN %s = 'verified' THEN now() ELSE NULL END, %s,
                    CASE WHEN %s = 'revoked' THEN now() ELSE NULL END, %s
                ) RETURNING id
                """,
                (
                    guardian_profile_id,
                    learner_profile_id,
                    relationship,
                    authority_scope,
                    status,
                    can_access_records,
                    status,
                    verified_by_account_id,
                    status,
                    revoked_by,
                ),
            ).fetchone()
            assert row is not None
            link_id: uuid.UUID = row["id"]
            self._guardian_learner_link_ids.append(link_id)
        if status == "verified" and verified_by_account_id is not None:
            self.create_guardian_authority_check(
                link_id=link_id,
                reviewer_account_id=verified_by_account_id,
                decision="verified",
            )
        return link_id

    def create_guardian_authority_check(
        self,
        *,
        link_id: uuid.UUID,
        reviewer_account_id: uuid.UUID,
        decision: str = "verified",
        verification_method: str = "government_id_review",
        evidence_summary: str = "Verified national ID against legal custody document.",
    ) -> uuid.UUID:
        with self.connect() as conn:
            row = conn.execute(
                """
                INSERT INTO lms.guardian_authority_checks (
                    link_id, decision, verification_method, reviewer_account_id, evidence_summary
                ) VALUES (%s, %s::lms.authority_check_decision, %s, %s, %s)
                RETURNING id
                """,
                (link_id, decision, verification_method, reviewer_account_id, evidence_summary),
            ).fetchone()
            assert row is not None
            cid: uuid.UUID = row["id"]
            self._guardian_authority_check_ids.append(cid)
            return cid

    def create_document_acceptance(
        self,
        *,
        document_version_id: uuid.UUID,
        application_id: uuid.UUID | None = None,
        account_id: uuid.UUID | None = None,
        guardian_profile_id: uuid.UUID | None = None,
        signer_name: str = "Jane Wanjiku",
        signer_email: str = "jane@example.com",
    ) -> uuid.UUID:
        with self.connect() as conn:
            row = conn.execute(
                """
                INSERT INTO lms.document_acceptances (
                    document_version_id, application_id, account_id, guardian_profile_id,
                    signer_name, signer_email
                ) VALUES (%s, %s, %s, %s, %s, %s)
                RETURNING id
                """,
                (
                    document_version_id,
                    application_id,
                    account_id,
                    guardian_profile_id,
                    signer_name,
                    signer_email,
                ),
            ).fetchone()
            assert row is not None
            aid: uuid.UUID = row["id"]
            self._document_acceptance_ids.append(aid)
            return aid

    def create_document_version(
        self,
        *,
        document_id: uuid.UUID,
        version_number: int | None = None,
        content_text: str = "Published fixture wording for testing.",
        is_active: bool = True,
        published: bool = True,
        effective_from_sql: str | None = None,
        effective_to_sql: str | None = None,
    ) -> uuid.UUID:
        """Insert a legal document version with canonical SHA-256 and register it for cleanup."""
        digest = hashlib.sha256(content_text.encode("utf-8")).hexdigest()
        eff_from_expr = (
            effective_from_sql
            if effective_from_sql is not None
            else ("now() - interval '1 hour'" if published else "NULL")
        )
        eff_to_expr = effective_to_sql if effective_to_sql is not None else "NULL"
        pub_expr = "now() - interval '1 hour'" if published else "NULL"
        with self.connect() as conn:
            if version_number is None:
                max_row = conn.execute(
                    "SELECT COALESCE(MAX(version_number), 0) + 1 AS next_v "
                    "FROM lms.legal_document_versions WHERE document_id = %s",
                    (document_id,),
                ).fetchone()
                assert max_row is not None
                version_number = int(max_row["next_v"])
            row = conn.execute(
                f"""
                INSERT INTO lms.legal_document_versions (
                    document_id, version_number, content_text, content_sha256,
                    published_at, effective_from, effective_to, is_active
                ) VALUES (
                    %s, %s, %s, %s,
                    {pub_expr},
                    {eff_from_expr},
                    {eff_to_expr},
                    %s
                ) RETURNING id
                """,
                (
                    document_id,
                    version_number,
                    content_text,
                    digest,
                    is_active,
                ),
            ).fetchone()
            assert row is not None
            vid: uuid.UUID = row["id"]
            self._document_version_ids.append(vid)
            return vid

    def create_guardian_consent(
        self,
        *,
        purpose_id: uuid.UUID,
        document_version_id: uuid.UUID | None = None,
        application_id: uuid.UUID | None = None,
        guardian_profile_id: uuid.UUID | None = None,
        learner_profile_id: uuid.UUID | None = None,
        status: str = "granted",
        signer_name: str = "Jane Wanjiku",
        signer_email: str = "jane@example.com",
    ) -> uuid.UUID:
        if document_version_id is None:
            with self.connect() as conn:
                v_row = conn.execute(
                    """
                    SELECT v.id
                    FROM lms.legal_document_versions v
                    JOIN lms.consent_purposes p ON p.document_id = v.document_id
                    WHERE p.id = %s AND v.is_active = true AND v.published_at IS NOT NULL
                    ORDER BY v.version_number DESC
                    LIMIT 1
                    """,
                    (purpose_id,),
                ).fetchone()
                if v_row:
                    document_version_id = v_row["id"]
                else:
                    p_row = conn.execute(
                        "SELECT document_id FROM lms.consent_purposes WHERE id = %s",
                        (purpose_id,),
                    ).fetchone()
                    assert p_row is not None
                    document_version_id = self.create_document_version(
                        document_id=p_row["document_id"],
                        is_active=True,
                        published=True,
                    )

        with self.connect() as conn:
            row = conn.execute(
                """
                INSERT INTO lms.guardian_consents (
                    purpose_id, document_version_id, application_id,
                    guardian_profile_id, learner_profile_id, status,
                    signer_name, signer_email
                ) VALUES (%s, %s, %s, %s, %s, %s::lms.consent_decision_status, %s, %s)
                RETURNING id
                """,
                (
                    purpose_id,
                    document_version_id,
                    application_id,
                    guardian_profile_id,
                    learner_profile_id,
                    status,
                    signer_name,
                    signer_email,
                ),
            ).fetchone()
            assert row is not None
            cid: uuid.UUID = row["id"]
            self._guardian_consent_ids.append(cid)
            return cid

    def create_consent_event(
        self,
        *,
        consent_id: uuid.UUID,
        event_type: str = "consent_granted",
        actor_account_id: uuid.UUID | None = None,
        new_status: str = "granted",
        previous_status: str | None = None,
    ) -> uuid.UUID:
        with self.connect() as conn:
            row = conn.execute(
                """
                INSERT INTO lms.consent_events (
                    consent_id, event_type, actor_account_id, previous_status, new_status
                ) VALUES (
                    %s, %s::lms.consent_event_type, %s,
                    %s::lms.consent_decision_status, %s::lms.consent_decision_status
                )
                RETURNING id
                """,
                (consent_id, event_type, actor_account_id, previous_status, new_status),
            ).fetchone()
            assert row is not None
            eid: uuid.UUID = row["id"]
            self._consent_event_ids.append(eid)
            return eid

    def _cleanup_classes_and_enrolments(self, conn: psycopg.Connection[dict[str, Any]]) -> None:
        """Remove class and enrolment rows that reference any fixture program, learner or account.

        Runs first so the program, learner and account deletes below never hit these foreign keys.
        Skipped on a database that predates the classes and enrolments migration.
        """
        row = conn.execute("SELECT to_regclass('lms.enrolments') IS NOT NULL AS present").fetchone()
        if not row or not row["present"]:
            return
        if not (self._program_ids or self._learner_profile_ids or self._account_ids):
            return
        params = {
            "programs": self._program_ids,
            "learners": self._learner_profile_ids,
            "accounts": self._account_ids,
        }
        enrolment_filter = """
            SELECT e.id FROM lms.enrolments e
            WHERE e.program_id = ANY(%(programs)s)
               OR e.learner_profile_id = ANY(%(learners)s)
               OR e.enrolled_by_account_id = ANY(%(accounts)s)
               OR e.withdrawn_by_account_id = ANY(%(accounts)s)
        """
        class_filter = """
            SELECT pc.id FROM lms.program_classes pc
            WHERE pc.program_id = ANY(%(programs)s)
               OR pc.lead_teacher_account_id = ANY(%(accounts)s)
               OR pc.created_by_account_id = ANY(%(accounts)s)
        """
        rooms = conn.execute(
            "SELECT to_regclass('lms.live_rooms') IS NOT NULL AS present"
        ).fetchone()
        if rooms and rooms["present"]:
            room_filter = (
                "SELECT r.id FROM lms.live_rooms r "
                "JOIN lms.class_sessions cs ON cs.id = r.session_id "
                "JOIN lms.program_classes pc ON pc.id = cs.class_id "
                "WHERE pc.program_id = ANY(%(programs)s) "
                "OR r.created_by_account_id = ANY(%(accounts)s)"
            )
            conn.execute(
                f"DELETE FROM lms.live_room_events WHERE room_id IN ({room_filter}) "
                "OR actor_account_id = ANY(%(accounts)s)",
                params,
            )
            conn.execute(f"DELETE FROM lms.live_rooms WHERE id IN ({room_filter})", params)
        skills = conn.execute(
            "SELECT to_regclass('lms.program_skills') IS NOT NULL AS present"
        ).fetchone()
        if skills and skills["present"]:
            program_skills = (
                "SELECT ps.id FROM lms.program_skills ps WHERE ps.program_id = ANY(%(programs)s)"
            )
            conn.execute(
                "DELETE FROM lms.activity_skill_tags "
                f"WHERE skill_id IN ({program_skills}) "
                "OR tagged_by_account_id = ANY(%(accounts)s) "
                "OR activity_id IN (SELECT ac.id FROM lms.activities ac "
                "WHERE ac.owner_account_id = ANY(%(accounts)s))",
                params,
            )
            conn.execute(
                "DELETE FROM lms.skill_changes WHERE program_id = ANY(%(programs)s) "
                "OR proposed_by_account_id = ANY(%(accounts)s) "
                "OR decided_by_account_id = ANY(%(accounts)s)",
                params,
            )
            conn.execute(
                "DELETE FROM lms.skill_meetings WHERE program_id = ANY(%(programs)s) "
                "OR recorded_by_account_id = ANY(%(accounts)s)",
                params,
            )
            conn.execute(
                "DELETE FROM lms.program_skills WHERE program_id = ANY(%(programs)s)", params
            )
        work = conn.execute(
            "SELECT to_regclass('lms.submissions') IS NOT NULL AS present"
        ).fetchone()
        if work and work["present"]:
            assignment_filter = (
                "SELECT a.id FROM lms.assignments a "
                "JOIN lms.program_classes pc ON pc.id = a.class_id "
                "WHERE pc.program_id = ANY(%(programs)s) "
                "OR a.created_by_account_id = ANY(%(accounts)s)"
            )
            activity_filter = (
                "SELECT ac.id FROM lms.activities ac WHERE ac.owner_account_id = ANY(%(accounts)s)"
            )
            conn.execute(
                "DELETE FROM lms.activity_events "
                f"WHERE assignment_id IN ({assignment_filter}) "
                f"OR activity_id IN ({activity_filter}) "
                "OR submission_id IN (SELECT s.id FROM lms.submissions s "
                f"WHERE s.assignment_id IN ({assignment_filter}) "
                f"OR s.enrolment_id IN ({enrolment_filter})) "
                "OR actor_account_id = ANY(%(accounts)s)",
                params,
            )
            core = conn.execute(
                "SELECT to_regclass('lms.learning_events') IS NOT NULL AS present"
            ).fetchone()
            if core and core["present"]:
                for table in ("learning_events", "learner_drafts", "portfolio_items"):
                    column = "assignment_id" if table == "learner_drafts" else None
                    where = (
                        f"assignment_id IN ({assignment_filter}) "
                        f"OR enrolment_id IN ({enrolment_filter})"
                        if column
                        else f"enrolment_id IN ({enrolment_filter}) "
                        f"OR assignment_id IN ({assignment_filter}) "
                        "OR submission_id IN (SELECT s.id FROM lms.submissions s "
                        f"WHERE s.assignment_id IN ({assignment_filter}) "
                        f"OR s.enrolment_id IN ({enrolment_filter}))"
                    )
                    if table == "portfolio_items":
                        where = (
                            "submission_id IN (SELECT s.id FROM lms.submissions s "
                            f"WHERE s.assignment_id IN ({assignment_filter}) "
                            f"OR s.enrolment_id IN ({enrolment_filter}))"
                        )
                    conn.execute(f"DELETE FROM lms.{table} WHERE {where}", params)
                conn.execute(
                    "DELETE FROM lms.learner_goals WHERE learner_profile_id IN "
                    "(SELECT e.learner_profile_id FROM lms.enrolments e "
                    f"WHERE e.id IN ({enrolment_filter}))",
                    params,
                )
            conn.execute(
                f"DELETE FROM lms.submissions WHERE assignment_id IN ({assignment_filter}) "
                f"OR enrolment_id IN ({enrolment_filter})",
                params,
            )
            conn.execute(f"DELETE FROM lms.assignments WHERE id IN ({assignment_filter})", params)
            conn.execute(
                "UPDATE lms.activities SET based_on_version_id = NULL "
                "WHERE based_on_version_id IN (SELECT v.id FROM lms.activity_versions v "
                f"WHERE v.activity_id IN ({activity_filter}))",
                params,
            )
            conn.execute(
                f"DELETE FROM lms.activity_versions WHERE activity_id IN ({activity_filter})",
                params,
            )
            conn.execute(f"DELETE FROM lms.activities WHERE id IN ({activity_filter})", params)
        reports = conn.execute(
            "SELECT to_regclass('lms.learner_reports') IS NOT NULL AS present"
        ).fetchone()
        if reports and reports["present"]:
            report_filter = (
                "SELECT lr.id FROM lms.learner_reports lr "
                f"WHERE lr.enrolment_id IN ({enrolment_filter}) "
                "OR lr.created_by_account_id = ANY(%(accounts)s)"
            )
            conn.execute(
                f"DELETE FROM lms.report_events WHERE report_id IN ({report_filter}) "
                "OR actor_account_id = ANY(%(accounts)s)",
                params,
            )
            # Later versions point at earlier ones: clear the links, then delete.
            conn.execute(
                "UPDATE lms.learner_reports SET previous_report_id = NULL "
                f"WHERE id IN ({report_filter})",
                params,
            )
            conn.execute(f"DELETE FROM lms.learner_reports WHERE id IN ({report_filter})", params)
        reflections = conn.execute(
            "SELECT to_regclass('lms.teacher_reflections') IS NOT NULL AS present"
        ).fetchone()
        if reflections and reflections["present"]:
            conn.execute(
                "DELETE FROM lms.teacher_reflections WHERE author_account_id = ANY(%(accounts)s) "
                f"OR enrolment_id IN ({enrolment_filter})",
                params,
            )
        assessments = conn.execute(
            "SELECT to_regclass('lms.project_assessments') IS NOT NULL AS present"
        ).fetchone()
        if assessments and assessments["present"]:
            assessment_filter = (
                "SELECT pa.id FROM lms.project_assessments pa "
                f"WHERE pa.enrolment_id IN ({enrolment_filter}) "
                "OR pa.recorded_by_account_id = ANY(%(accounts)s) "
                "OR pa.followed_up_by_account_id = ANY(%(accounts)s)"
            )
            rubric_filter = (
                "SELECT r.id FROM lms.rubrics r WHERE r.created_by_account_id = ANY(%(accounts)s)"
            )
            conn.execute(
                "DELETE FROM lms.assessment_events "
                f"WHERE assessment_id IN ({assessment_filter}) "
                f"OR rubric_id IN ({rubric_filter}) "
                "OR actor_account_id = ANY(%(accounts)s)",
                params,
            )
            conn.execute(
                "DELETE FROM lms.project_assessment_ratings "
                f"WHERE assessment_id IN ({assessment_filter})",
                params,
            )
            conn.execute(
                f"DELETE FROM lms.project_assessments WHERE id IN ({assessment_filter})", params
            )
            conn.execute(
                f"DELETE FROM lms.rubric_criteria WHERE rubric_id IN ({rubric_filter})", params
            )
            conn.execute(f"DELETE FROM lms.rubrics WHERE id IN ({rubric_filter})", params)
        observations = conn.execute(
            "SELECT to_regclass('lms.learner_observations') IS NOT NULL AS present"
        ).fetchone()
        if observations and observations["present"]:
            observation_filter = (
                "SELECT lo.id FROM lms.learner_observations lo "
                f"WHERE lo.enrolment_id IN ({enrolment_filter}) "
                "OR lo.recorded_by_account_id = ANY(%(accounts)s) "
                "OR lo.followed_up_by_account_id = ANY(%(accounts)s)"
            )
            conn.execute(
                "DELETE FROM lms.observation_events "
                f"WHERE observation_id IN ({observation_filter}) "
                "OR actor_account_id = ANY(%(accounts)s)",
                params,
            )
            conn.execute(
                f"DELETE FROM lms.learner_observations WHERE id IN ({observation_filter})", params
            )
        attendance = conn.execute(
            "SELECT to_regclass('lms.attendance_records') IS NOT NULL AS present"
        ).fetchone()
        if attendance and attendance["present"]:
            session_filter = (
                f"SELECT cs.id FROM lms.class_sessions cs WHERE cs.class_id IN ({class_filter})"
            )
            record_filter = (
                "SELECT ar.id FROM lms.attendance_records ar "
                f"WHERE ar.session_id IN ({session_filter}) "
                f"OR ar.enrolment_id IN ({enrolment_filter})"
            )
            conn.execute(
                f"DELETE FROM lms.attendance_events WHERE record_id IN ({record_filter}) "
                "OR actor_account_id = ANY(%(accounts)s)",
                params,
            )
            conn.execute(
                f"DELETE FROM lms.attendance_records WHERE id IN ({record_filter})", params
            )
            conn.execute(
                f"DELETE FROM lms.class_sessions WHERE id IN ({session_filter}) "
                "OR created_by_account_id = ANY(%(accounts)s)",
                params,
            )
        conn.execute(
            f"DELETE FROM lms.enrolment_events WHERE enrolment_id IN ({enrolment_filter}) "
            "OR actor_account_id = ANY(%(accounts)s)",
            params,
        )
        conn.execute(
            f"DELETE FROM lms.enrolments WHERE id IN ({enrolment_filter}) "
            f"OR class_id IN ({class_filter})",
            params,
        )
        conn.execute(
            f"DELETE FROM lms.class_events WHERE class_id IN ({class_filter}) "
            "OR actor_account_id = ANY(%(accounts)s)",
            params,
        )
        conn.execute(f"DELETE FROM lms.program_classes WHERE id IN ({class_filter})", params)

    def cleanup(self) -> None:
        with self.connect() as conn:
            self._cleanup_classes_and_enrolments(conn)
            if (
                self._consent_event_ids
                or self._guardian_consent_ids
                or self._guardian_profile_ids
                or self._learner_profile_ids
                or self._program_ids
            ):
                conn.execute(
                    """
                    DELETE FROM lms.consent_events
                    WHERE id = ANY(%s)
                       OR consent_id = ANY(%s)
                       OR consent_id IN (
                           SELECT id FROM lms.guardian_consents
                           WHERE guardian_profile_id = ANY(%s)
                              OR learner_profile_id = ANY(%s)
                              OR application_id IN (
                                  SELECT id
                                  FROM lms.enrolment_applications
                                  WHERE program_id = ANY(%s)
                              )
                       )
                    """,
                    (
                        self._consent_event_ids,
                        self._guardian_consent_ids,
                        self._guardian_profile_ids,
                        self._learner_profile_ids,
                        self._program_ids,
                    ),
                )
                self._consent_event_ids.clear()

            if (
                self._guardian_consent_ids
                or self._guardian_profile_ids
                or self._learner_profile_ids
                or self._program_ids
                or self._document_version_ids
            ):
                conn.execute(
                    """
                    DELETE FROM lms.consent_events
                    WHERE consent_id IN (
                        SELECT id FROM lms.guardian_consents
                        WHERE document_version_id = ANY(%s)
                    )
                    """,
                    (self._document_version_ids,),
                )
                conn.execute(
                    """
                    DELETE FROM lms.guardian_consents
                    WHERE id = ANY(%s)
                       OR guardian_profile_id = ANY(%s)
                       OR learner_profile_id = ANY(%s)
                       OR document_version_id = ANY(%s)
                       OR application_id IN (
                           SELECT id FROM lms.enrolment_applications WHERE program_id = ANY(%s)
                       )
                    """,
                    (
                        self._guardian_consent_ids,
                        self._guardian_profile_ids,
                        self._learner_profile_ids,
                        self._document_version_ids,
                        self._program_ids,
                    ),
                )
                self._guardian_consent_ids.clear()

            if (
                self._document_acceptance_ids
                or self._guardian_profile_ids
                or self._account_ids
                or self._program_ids
                or self._document_version_ids
            ):
                conn.execute(
                    """
                    DELETE FROM lms.document_acceptances
                    WHERE id = ANY(%s)
                       OR guardian_profile_id = ANY(%s)
                       OR account_id = ANY(%s)
                       OR document_version_id = ANY(%s)
                       OR application_id IN (
                           SELECT id FROM lms.enrolment_applications WHERE program_id = ANY(%s)
                       )
                    """,
                    (
                        self._document_acceptance_ids,
                        self._guardian_profile_ids,
                        self._account_ids,
                        self._document_version_ids,
                        self._program_ids,
                    ),
                )
                self._document_acceptance_ids.clear()

            if self._document_version_ids:
                conn.execute(
                    "DELETE FROM lms.legal_document_versions WHERE id = ANY(%s)",
                    (self._document_version_ids,),
                )
                self._document_version_ids.clear()

            if (
                self._guardian_authority_check_ids
                or self._guardian_learner_link_ids
                or self._guardian_profile_ids
                or self._learner_profile_ids
                or self._account_ids
            ):
                conn.execute(
                    """
                    DELETE FROM lms.guardian_authority_checks
                    WHERE id = ANY(%s)
                       OR link_id = ANY(%s)
                       OR reviewer_account_id = ANY(%s)
                       OR link_id IN (
                           SELECT id FROM lms.guardian_learner_links
                           WHERE guardian_profile_id = ANY(%s)
                              OR learner_profile_id = ANY(%s)
                       )
                    """,
                    (
                        self._guardian_authority_check_ids,
                        self._guardian_learner_link_ids,
                        self._account_ids,
                        self._guardian_profile_ids,
                        self._learner_profile_ids,
                    ),
                )
                self._guardian_authority_check_ids.clear()

            if (
                self._guardian_learner_link_ids
                or self._guardian_profile_ids
                or self._learner_profile_ids
            ):
                conn.execute(
                    """
                    DELETE FROM lms.guardian_learner_links
                    WHERE id = ANY(%s)
                       OR guardian_profile_id = ANY(%s)
                       OR learner_profile_id = ANY(%s)
                    """,
                    (
                        self._guardian_learner_link_ids,
                        self._guardian_profile_ids,
                        self._learner_profile_ids,
                    ),
                )
                self._guardian_learner_link_ids.clear()

            if self._program_ids:
                conn.execute(
                    "DELETE FROM lms.application_audit_events WHERE application_id IN "
                    "(SELECT id FROM lms.enrolment_applications WHERE program_id = ANY(%s))",
                    (self._program_ids,),
                )
                conn.execute(
                    "DELETE FROM lms.enrolment_applications WHERE program_id = ANY(%s)",
                    (self._program_ids,),
                )

            if self._guardian_profile_ids:
                invitations = conn.execute(
                    "SELECT to_regclass('lms.guardian_invitations') IS NOT NULL AS present"
                ).fetchone()
                if invitations and invitations["present"]:
                    conn.execute(
                        "DELETE FROM lms.guardian_invitations WHERE guardian_profile_id = ANY(%s)",
                        (self._guardian_profile_ids,),
                    )
                conn.execute(
                    "DELETE FROM lms.guardian_profiles WHERE id = ANY(%s)",
                    (self._guardian_profile_ids,),
                )
                self._guardian_profile_ids.clear()

            if self._learner_profile_ids:
                logins = conn.execute(
                    "SELECT to_regclass('lms.learner_logins') IS NOT NULL AS present"
                ).fetchone()
                if logins and logins["present"]:
                    conn.execute(
                        "DELETE FROM lms.learner_logins WHERE learner_profile_id = ANY(%s)",
                        (self._learner_profile_ids,),
                    )
                conn.execute(
                    "DELETE FROM lms.learner_profiles WHERE id = ANY(%s)",
                    (self._learner_profile_ids,),
                )
                self._learner_profile_ids.clear()

            if self._rate_limit_keys:
                conn.execute(
                    "DELETE FROM lms.auth_rate_limits WHERE bucket_key = ANY(%s)",
                    (self._rate_limit_keys,),
                )
                self._rate_limit_keys.clear()

            if self._account_ids or self._supabase_user_ids:
                conn.execute(
                    """
                    DELETE FROM lms.identity_audit_events
                    WHERE actor_account_id = ANY(%s)
                       OR target_account_id = ANY(%s)
                       OR target_Account_id IN (
                           SELECT id FROM lms.accounts WHERE supabase_user_id = ANY(%s)
                       )
                       OR actor_account_id IN (
                           SELECT id FROM lms.accounts WHERE supabase_user_id = ANY(%s)
                       )
                    """,
                    (
                        self._account_ids,
                        self._account_ids,
                        self._supabase_user_ids,
                        self._supabase_user_ids,
                    ),
                )
                conn.execute(
                    """
                    DELETE FROM lms.application_sessions
                    WHERE account_id = ANY(%s) OR supabase_user_id = ANY(%s)
                    """,
                    (self._account_ids, self._supabase_user_ids),
                )
                conn.execute(
                    """
                    DELETE FROM lms.account_role_assignments
                    WHERE account_id = ANY(%s)
                       OR account_id IN (
                           SELECT id FROM lms.accounts WHERE supabase_user_id = ANY(%s)
                       )
                    """,
                    (self._account_ids, self._supabase_user_ids),
                )
                conn.execute(
                    """
                    DELETE FROM lms.portal_mutation_receipts
                    WHERE account_id = ANY(%s)
                       OR account_id IN (
                           SELECT id FROM lms.accounts WHERE supabase_user_id = ANY(%s)
                       )
                    """,
                    (self._account_ids, self._supabase_user_ids),
                )
                conn.execute(
                    "DELETE FROM lms.accounts WHERE id = ANY(%s) OR supabase_user_id = ANY(%s)",
                    (self._account_ids, self._supabase_user_ids),
                )
                self._account_ids.clear()
                self._supabase_user_ids.clear()

            if self._program_ids:
                conn.execute("DELETE FROM lms.programs WHERE id = ANY(%s)", (self._program_ids,))
                self._program_ids.clear()
