"""SQL projections, parameter preparation, and query construction for PostgreSQL.

Purpose:
Encapsulate SQL string construction, projection lists, and query parameters for family,
authority, and application repositories. Isolating query building from transaction management
simplifies cognitive complexity, preserves strict SQL parameterization, and prevents injection.

Security Invariants:
- Dynamic query filters use parameterized placeholders (`%(param)s`), never string concatenation.
- Runtime transactions execute with role `lms_portal` (or `lms_api`) and transaction-local RLS.
"""

from __future__ import annotations

import uuid
from typing import Any

GUARDIAN_COLUMNS = (
    "id, account_id, first_name, last_name, email, phone, alternative_phone, "
    "preferred_contact_channel, identity_verified, identity_verified_at, "
    "verified_by_account_id, notes, created_at, updated_at"
)

LEARNER_COLUMNS = (
    "id, account_id, first_name, last_name, preferred_name, date_of_birth, gender, "
    "emergency_contact_notes, support_needs_notes, created_at, updated_at"
)

LINK_COLUMNS = (
    "id, guardian_profile_id, learner_profile_id, relationship, authority_scope, status, "
    "is_primary_contact, can_pickup, can_authorize_medical, can_access_records, "
    "verified_at, verified_by_account_id, revoked_at, revoked_by_account_id, expires_at, "
    "adult_authorization_recorded_at, adult_authorization_evidence, notes, created_at, updated_at"
)

CHECK_COLUMNS = (
    "id, link_id, decision, verification_method, reviewer_account_id, "
    "evidence_summary, checked_at, metadata"
)

DOC_COLUMNS = "id, slug, document_type, title, description, is_required, created_at, updated_at"

DOC_VERSION_COLUMNS = (
    "id, document_id, version_number, content_text, content_html, content_sha256, "
    "published_at, effective_from, effective_to, is_active, created_at"
)

PURPOSE_COLUMNS = (
    "id, code, category, document_id, title, description, is_mandatory, "
    "default_opt_in, is_active, created_at"
)


def build_application_filter(
    *,
    status: str | None = None,
    program_id: uuid.UUID | None = None,
    search: str | None = None,
) -> tuple[str, dict[str, Any]]:
    """Build parameterized WHERE conditions for administrative enrolment application queries."""
    conditions = ["1=1"]
    params: dict[str, Any] = {}
    if status:
        conditions.append("a.status = %(status)s::lms.application_status")
        params["status"] = status
    if program_id:
        conditions.append("a.program_id = %(program_id)s")
        params["program_id"] = program_id
    if search and search.strip():
        conditions.append(
            "(lower(a.guardian_name) LIKE %(search)s "
            "OR lower(a.guardian_email) LIKE %(search)s "
            "OR lower(a.learner_name) LIKE %(search)s "
            "OR lower(a.reference) LIKE %(search)s)"
        )
        params["search"] = f"%{search.strip().lower()}%"
    return " AND ".join(conditions), params


def build_programs_filter(
    *,
    program_ids: tuple[uuid.UUID, ...] | None = None,
) -> tuple[str, dict[str, Any]]:
    """Build parameterized WHERE conditions for administrative program queries."""
    conditions = ["1=1"]
    params: dict[str, Any] = {}
    if program_ids is not None:
        conditions.append("p.id = ANY(%(program_ids)s)")
        # In psycopg, Python lists adapt to PostgreSQL arrays ({...});
        # tuples adapt to records ((...)).
        params["program_ids"] = list(program_ids)
    return " AND ".join(conditions), params


def build_metrics_query_and_params(
    *,
    program_ids: tuple[uuid.UUID, ...] | None = None,
) -> tuple[str, dict[str, Any]]:
    """Build dashboard metrics query for applications, admissions, and profiles."""
    app_cond = ""
    app_params: dict[str, Any] = {}
    if program_ids is not None:
        app_cond = "WHERE program_id = ANY(%(pids)s)"
        # In psycopg, Python lists adapt to PostgreSQL arrays ({...});
        # tuples adapt to records ((...)).
        app_params["pids"] = list(program_ids)

    extra_and = f"{app_cond} AND" if app_cond else "WHERE"
    query = (
        "SELECT "
        f"(SELECT count(*) FROM lms.enrolment_applications {app_cond}) "
        " AS app_total, "
        f"(SELECT count(*) FROM lms.enrolment_applications {extra_and} status = 'submitted') "
        " AS app_submitted, "
        f"(SELECT count(*) FROM lms.enrolment_applications {extra_and} status = 'approved') "
        " AS enrolments_total, "
        "(SELECT count(*) FROM lms.learner_profiles) AS learner_total, "
        "(SELECT count(*) FROM lms.guardian_profiles) AS guardian_total, "
        "(SELECT count(*) FROM lms.guardian_learner_links WHERE status = 'pending_verification') "
        " AS pending_links"
    )
    return query, app_params
