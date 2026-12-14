"""Database-backed FastAPI integration tests for family, authority, and consent APIs.

Exercises the HTTP contract, authentication/MFA/CSRF boundaries, and PostgreSQL runtime roles
(``lms_api`` and ``lms_portal``) against the isolated ``lms_test`` database.
"""

from __future__ import annotations

import hashlib
import uuid
from contextlib import asynccontextmanager
from datetime import UTC, date, datetime
from typing import Any

import psycopg
from fastapi.testclient import TestClient
from support.database_target import DatabaseTarget
from support.fixture_ledger import FixtureLedger

from app.bootstrap import create_app
from app.config import Settings
from app.infrastructure.database.connection import AsyncConnectionFactory
from app.modules.identity.infrastructure.in_memory import (
    FakeIdentityProvider,
    FakeProviderUser,
    ReversibleTestCipher,
)
from app.modules.identity.infrastructure.postgres import (
    PostgresAuthRateLimiter,
    PostgresIdentityRepository,
)
from app.modules.people.infrastructure.postgres import (
    PostgresFamilyPortalRepository,
    PostgresPublicLegalDocumentRepository,
)
from app.modules.programs.infrastructure.postgres import (
    PostgresApplicationRepository,
    PostgresProgramRepository,
)

ORIGIN = "http://localhost:3000"


def _build_db_backed_app(
    database_target: DatabaseTarget,
    api_factory: AsyncConnectionFactory,
    portal_factory: AsyncConnectionFactory,
    provider: FakeIdentityProvider,
) -> TestClient:
    _ = database_target
    settings = Settings(
        _env_file=None,
        environment="test",
        public_app_url=ORIGIN,
        cors_origins=[ORIGIN],
    )
    app = create_app(
        settings=settings,
        program_repository=PostgresProgramRepository(api_factory),
        application_repository=PostgresApplicationRepository(api_factory),
        identity_provider=provider,
        identity_repository=PostgresIdentityRepository(portal_factory),
        token_cipher=ReversibleTestCipher(),
        auth_rate_limiter=PostgresAuthRateLimiter(portal_factory),
        public_legal_document_repository=PostgresPublicLegalDocumentRepository(api_factory),
        family_portal_repository=PostgresFamilyPortalRepository(portal_factory),
    )
    return TestClient(app)


def _sign_in_session(
    client: TestClient,
    *,
    email: str,
    password: str = "CorrectHorseBatteryStaple!99",
    verify_totp_code: str | None = None,
) -> dict[str, str]:
    csrf_res = client.get("/api/v1/auth/csrf")
    assert csrf_res.status_code == 200
    pre_csrf = csrf_res.json()["csrf_token"]

    sign_in_res = client.post(
        "/api/v1/auth/sign-in",
        json={"email": email, "password": password},
        headers={"Origin": ORIGIN, "X-CSRF-Token": pre_csrf},
    )
    assert sign_in_res.status_code == 200, sign_in_res.text
    csrf_token = sign_in_res.json()["csrf_token"]

    if verify_totp_code is not None:
        enrol_res = client.post(
            "/api/v1/auth/mfa/totp/enrol",
            json={"friendly_name": "Admin Authenticator"},
            headers={"Origin": ORIGIN, "X-CSRF-Token": csrf_token},
        )
        assert enrol_res.status_code == 200, enrol_res.text
        factor_id = enrol_res.json()["factor_id"]
        mfa_res = client.post(
            "/api/v1/auth/mfa/totp/verify",
            json={"factor_id": factor_id, "code": verify_totp_code},
            headers={"Origin": ORIGIN, "X-CSRF-Token": csrf_token},
        )
        assert mfa_res.status_code == 200, mfa_res.text
        csrf_token = mfa_res.json()["csrf_token"]

    return {"Origin": ORIGIN, "X-CSRF-Token": csrf_token}


def test_public_legal_documents_and_unpublished_draft_protection(
    database_target: DatabaseTarget,
    api_factory: AsyncConnectionFactory,
    portal_factory: AsyncConnectionFactory,
) -> None:
    """Public legal document endpoints expose published versions and return 503 for drafts."""
    provider = FakeIdentityProvider()
    with _build_db_backed_app(database_target, api_factory, portal_factory, provider) as client:
        list_res = client.get("/api/v1/documents")
        assert list_res.status_code == 200
        items = list_res.json()["items"]
        slugs = [item["slug"] for item in items]
        assert "learner-enrolment-declaration" in slugs
        # Unpublished drafts must never appear in the public list
        for draft_slug in (
            "terms-of-service",
            "privacy-notice",
            "promotional-photography-consent",
            "medical-authorization",
        ):
            assert draft_slug not in slugs

        decl_res = client.get("/api/v1/documents/learner-enrolment-declaration")
        assert decl_res.status_code == 200
        decl_body = decl_res.json()
        assert decl_body["active_version"]["version_number"] == 1
        assert len(decl_body["active_version"]["content_sha256"]) == 64
        purpose_codes = {p["code"] for p in decl_body["consent_purposes"]}
        assert {"app_processing", "learning_feedback"}.issubset(purpose_codes)

        # Required document whose only version is an unpublished draft returns 503
        terms_res = client.get("/api/v1/documents/terms-of-service")
        assert terms_res.status_code == 503
        assert terms_res.headers["content-type"].startswith("application/problem+json")

        # Unknown slug returns 404
        missing_res = client.get("/api/v1/documents/nonexistent-legal-doc")
        assert missing_res.status_code == 404


def test_transactional_consent_aware_application_submission_rollback_and_idempotency(
    ledger: FixtureLedger,
    database_target: DatabaseTarget,
    api_factory: AsyncConnectionFactory,
    portal_factory: AsyncConnectionFactory,
) -> None:
    """Application submission persists acceptances/consents atomically and honours idempotency."""
    program_id = ledger.create_program("consent-app", "open")
    slug = str(ledger.scalar("SELECT slug FROM lms.programs WHERE id = %s", (program_id,)))
    provider = FakeIdentityProvider()

    with _build_db_backed_app(database_target, api_factory, portal_factory, provider) as client:
        decl_doc = client.get("/api/v1/documents/learner-enrolment-declaration").json()
        decl_version_id = decl_doc["active_version"]["id"]

        # 1. Legacy public contract without optional acceptances/consents continues to work
        #    and does NOT fabricate extra consent rows.
        legacy_key = str(uuid.uuid4())
        legacy_res = client.post(
            f"/api/v1/programs/{slug}/applications",
            json={
                "idempotency_key": legacy_key,
                "guardian_name": "Legacy Parent",
                "guardian_email": "legacy@example.test",
                "guardian_phone": "+254711000111",
                "guardian_relationship": "parent",
                "learner_name": "Legacy Learner",
                "learner_age_years": 11,
                "declaration_accepted": True,
                "declaration_version": 1,
            },
        )
        assert legacy_res.status_code == 201, legacy_res.text
        legacy_app_id = uuid.UUID(legacy_res.json()["id"])
        assert (
            ledger.scalar(
                "SELECT count(*) FROM lms.guardian_consents WHERE application_id = %s",
                (legacy_app_id,),
            )
            == 0
        )

        # 2. Failed consent/acceptance validation rolls back the ENTIRE submission transaction
        rollback_key = uuid.uuid4()
        failed_res = client.post(
            f"/api/v1/programs/{slug}/applications",
            json={
                "idempotency_key": str(rollback_key),
                "guardian_name": "Rollback Parent",
                "guardian_email": "rollback@example.test",
                "guardian_relationship": "parent",
                "learner_name": "Rollback Learner",
                "learner_age_years": 12,
                "declaration_accepted": True,
                "declaration_version": 1,
                "document_acceptances": [
                    {
                        "document_version_id": decl_version_id,
                        "document_slug": "terms-of-service",
                    }
                ],
            },
        )
        assert failed_res.status_code == 503
        assert (
            ledger.scalar(
                "SELECT count(*) FROM lms.enrolment_applications WHERE idempotency_key = %s",
                (rollback_key,),
            )
            == 0
        )

        # 3. Valid submission with explicit document acceptance and consent decisions
        consent_key = uuid.uuid4()
        payload: dict[str, Any] = {
            "idempotency_key": str(consent_key),
            "guardian_name": "Njeri Mwangi",
            "guardian_email": "njeri@example.test",
            "guardian_phone": "+254722334455",
            "guardian_relationship": "parent",
            "learner_name": "Kiprop Mwangi",
            "learner_age_years": 12,
            "notes": "Keen on Python",
            "declaration_accepted": True,
            "declaration_version": 1,
            "document_acceptances": [
                {
                    "document_version_id": decl_version_id,
                    "document_slug": "learner-enrolment-declaration",
                    "acceptance_context": {"form": "enrolment_v1"},
                }
            ],
            "consent_decisions": [
                {
                    "purpose_code": "app_processing",
                    "document_version_id": decl_version_id,
                    "status": "granted",
                },
                {
                    "purpose_code": "learning_feedback",
                    "document_version_id": decl_version_id,
                    "status": "denied",
                },
            ],
        }
        sub_res = client.post(f"/api/v1/programs/{slug}/applications", json=payload)
        assert sub_res.status_code == 201, sub_res.text
        app_id = uuid.UUID(sub_res.json()["id"])

        assert (
            ledger.scalar(
                "SELECT count(*) FROM lms.document_acceptances WHERE application_id = %s",
                (app_id,),
            )
            == 1
        )
        assert (
            ledger.scalar(
                "SELECT count(*) FROM lms.guardian_consents WHERE application_id = %s",
                (app_id,),
            )
            == 2
        )
        assert (
            ledger.scalar(
                "SELECT count(*) FROM lms.consent_events ce "
                "JOIN lms.guardian_consents gc ON gc.id = ce.consent_id "
                "WHERE gc.application_id = %s",
                (app_id,),
            )
            == 2
        )

        # 4. Idempotent replay with identical payload returns 200 without duplicating evidence
        replay_res = client.post(f"/api/v1/programs/{slug}/applications", json=payload)
        assert replay_res.status_code == 200
        assert replay_res.json()["is_retry"] is True
        assert replay_res.json()["id"] == str(app_id)
        assert (
            ledger.scalar(
                "SELECT count(*) FROM lms.guardian_consents WHERE application_id = %s",
                (app_id,),
            )
            == 2
        )

        # 5. Replay with altered consent decision under same key returns 409 Conflict
        conflicting_payload = {
            **payload,
            "consent_decisions": [
                {
                    "purpose_code": "app_processing",
                    "document_version_id": decl_version_id,
                    "status": "granted",
                },
                {
                    "purpose_code": "learning_feedback",
                    "document_version_id": decl_version_id,
                    "status": "granted",
                },
            ],
        }
        conflict_res = client.post(
            f"/api/v1/programs/{slug}/applications",
            json=conflicting_payload,
        )
        assert conflict_res.status_code == 409

        # 6. Safe replay even after application window closes
        program_id = uuid.UUID(sub_res.json()["program_id"])
        ledger.close_applications(program_id)
        closed_replay_res = client.post(f"/api/v1/programs/{slug}/applications", json=payload)
        assert closed_replay_res.status_code == 200
        assert closed_replay_res.json()["is_retry"] is True


def test_admin_and_parent_portal_end_to_end_family_authority_and_consent_workflows(
    ledger: FixtureLedger,
    database_target: DatabaseTarget,
    api_factory: AsyncConnectionFactory,
    portal_factory: AsyncConnectionFactory,
) -> None:
    """Full database-backed workflow for admin family management and parent/learner self-service."""
    provider = FakeIdentityProvider()

    # Create accounts in PostgreSQL and register matching FakeProviderUsers
    admin_email = f"admin-{uuid.uuid4().hex[:8]}@jjengacode.test"
    _, admin_supa_id = ledger.create_account(
        email=admin_email,
        status="active",
        roles=("administrator",),
    )
    provider.register_user(
        FakeProviderUser(
            supabase_user_id=admin_supa_id,
            email=admin_email,
            password="CorrectHorseBatteryStaple!99",
            mfa_enrolled=True,
            totp_factor_id="factor-admin-1",
            valid_totp_code="654321",
        )
    )

    parent_email = f"parent-{uuid.uuid4().hex[:8]}@example.test"
    parent_account_id, parent_supa_id = ledger.create_account(
        email=parent_email,
        status="active",
        guardian_verified=True,
        roles=("parent",),
    )
    provider.register_user(
        FakeProviderUser(
            supabase_user_id=parent_supa_id,
            email=parent_email,
            password="CorrectHorseBatteryStaple!99",
        )
    )

    other_parent_email = f"other-parent-{uuid.uuid4().hex[:8]}@example.test"
    other_parent_account_id, other_parent_supa_id = ledger.create_account(
        email=other_parent_email,
        status="active",
        guardian_verified=True,
        roles=("parent",),
    )
    provider.register_user(
        FakeProviderUser(
            supabase_user_id=other_parent_supa_id,
            email=other_parent_email,
            password="CorrectHorseBatteryStaple!99",
        )
    )

    learner_email = f"learner-{uuid.uuid4().hex[:8]}@example.test"
    learner_account_id, learner_supa_id = ledger.create_account(
        email=learner_email,
        status="active",
        roles=("learner",),
    )
    provider.register_user(
        FakeProviderUser(
            supabase_user_id=learner_supa_id,
            email=learner_email,
            password="CorrectHorseBatteryStaple!99",
        )
    )

    program_id = ledger.create_program("lifecycle-app", "open")
    prog_slug = str(ledger.scalar("SELECT slug FROM lms.programs WHERE id = %s", (program_id,)))

    with (
        _build_db_backed_app(
            database_target, api_factory, portal_factory, provider
        ) as admin_client,
        _build_db_backed_app(
            database_target, api_factory, portal_factory, provider
        ) as parent_client,
        _build_db_backed_app(
            database_target, api_factory, portal_factory, provider
        ) as other_parent_client,
        _build_db_backed_app(
            database_target, api_factory, portal_factory, provider
        ) as learner_client,
    ):
        # 1. Unauthenticated access to admin/portal routes is rejected with 401 and no-store header
        unauth_res = admin_client.get("/api/v1/admin/guardians")
        assert unauth_res.status_code == 401
        assert "no-store" in unauth_res.headers.get("cache-control", "")

        # 2. Admin with only AAL1 (before MFA verification) is rejected with 403 on admin routes
        aal1_headers = _sign_in_session(admin_client, email=admin_email)
        aal1_admin_res = admin_client.get("/api/v1/admin/guardians", headers=aal1_headers)
        assert aal1_admin_res.status_code == 403

        # 3. Complete Admin AAL2 MFA
        admin_headers = _sign_in_session(
            admin_client,
            email=admin_email,
            verify_totp_code="654321",
        )
        parent_headers = _sign_in_session(parent_client, email=parent_email)
        other_parent_headers = _sign_in_session(other_parent_client, email=other_parent_email)
        learner_headers = _sign_in_session(learner_client, email=learner_email)

        # Parent cannot access admin routes
        assert (
            parent_client.get("/api/v1/admin/guardians", headers=parent_headers).status_code == 403
        )

        # State-changing request without CSRF token is rejected with 403
        no_csrf_res = admin_client.post(
            "/api/v1/admin/guardians",
            json={
                "first_name": "Amina",
                "last_name": "Ochieng",
                "email": parent_email,
            },
            headers={"Origin": ORIGIN},
        )
        assert no_csrf_res.status_code == 403

        # 4. Submit an application with pre-account acceptance and consent
        decl_version_id = admin_client.get(
            "/api/v1/documents/learner-enrolment-declaration"
        ).json()["active_version"]["id"]
        app_res = admin_client.post(
            f"/api/v1/programs/{prog_slug}/applications",
            json={
                "idempotency_key": str(uuid.uuid4()),
                "guardian_name": "Amina Ochieng",
                "guardian_email": parent_email,
                "guardian_phone": "+254712000999",
                "guardian_relationship": "parent",
                "learner_name": "Zuri Ochieng",
                "learner_age_years": 11,
                "declaration_accepted": True,
                "declaration_version": 1,
                "document_acceptances": [
                    {
                        "document_version_id": decl_version_id,
                        "document_slug": "learner-enrolment-declaration",
                    }
                ],
                "consent_decisions": [
                    {
                        "purpose_code": "app_processing",
                        "document_version_id": decl_version_id,
                        "status": "granted",
                    }
                ],
            },
        )
        assert app_res.status_code == 201, app_res.text
        application_id = app_res.json()["id"]

        # 5. Admin creates guardian profile without account and updates allowlisted fields
        create_g_res = admin_client.post(
            "/api/v1/admin/guardians",
            json={
                "first_name": "Amina",
                "last_name": "Ochieng",
                "email": parent_email,
                "phone": "+254712000999",
                "preferred_contact_channel": "whatsapp",
                "identity_verified": True,
                "notes": "National ID verified in person",
            },
            headers=admin_headers,
        )
        assert create_g_res.status_code == 201, create_g_res.text
        assert "no-store" in create_g_res.headers.get("cache-control", "")
        guardian_id = uuid.UUID(create_g_res.json()["id"])
        ledger.register_guardian_profile(guardian_id)

        patch_g_res = admin_client.patch(
            f"/api/v1/admin/guardians/{guardian_id}",
            json={
                "audit_notes": "Added secondary emergency phone number",
                "alternative_phone": "+254733111222",
            },
            headers=admin_headers,
        )
        assert patch_g_res.status_code == 200, patch_g_res.text
        assert patch_g_res.json()["alternative_phone"] == "+254733111222"

        # 6. Admin creates learner profile (initially without date_of_birth) and updates it
        create_l_res = admin_client.post(
            "/api/v1/admin/learners",
            json={
                "first_name": "Zuri",
                "last_name": "Ochieng",
                "preferred_name": "Zuzu",
                "gender": "female",
            },
            headers=admin_headers,
        )
        assert create_l_res.status_code == 201, create_l_res.text
        learner_id = uuid.UUID(create_l_res.json()["id"])
        ledger.register_learner_profile(learner_id)

        patch_l_res = admin_client.patch(
            f"/api/v1/admin/learners/{learner_id}",
            json={
                "audit_notes": "Recorded allergy note from guardian call",
                "support_needs_notes": "No nuts during camp snacks",
            },
            headers=admin_headers,
        )
        assert patch_l_res.status_code == 200, patch_l_res.text
        assert patch_l_res.json()["support_needs_notes"] == "No nuts during camp snacks"

        # 7. Admin creates pending guardian-learner relationship
        link_res = admin_client.post(
            "/api/v1/admin/guardian-learner-links",
            json={
                "guardian_profile_id": str(guardian_id),
                "learner_profile_id": str(learner_id),
                "relationship": "parent",
                "authority_scope": "full_legal_guardian",
                "is_primary_contact": True,
            },
            headers=admin_headers,
        )
        assert link_res.status_code == 201, link_res.text
        link_body = link_res.json()
        assert link_body["status"] == "pending_verification"
        assert link_body["can_access_records"] is False
        link_id = link_body["id"]

        # 8a. Decision granting authority with omitted permissions returns 422
        omitted_perms_res = admin_client.post(
            f"/api/v1/admin/guardian-learner-links/{link_id}/decisions",
            json={
                "decision": "verified",
                "verification_method": "birth_certificate",
                "evidence_summary": "Attempt without permissions",
            },
            headers=admin_headers,
        )
        assert omitted_perms_res.status_code == 422
        assert "explicit choices" in omitted_perms_res.text

        # 8b. Verifying childhood scope when learner date_of_birth is unknown is rejected (422)
        unknown_age_verify = admin_client.post(
            f"/api/v1/admin/guardian-learner-links/{link_id}/decisions",
            json={
                "decision": "verified",
                "verification_method": "birth_certificate",
                "evidence_summary": "Birth certificate inspected without recording DOB",
                "can_access_records": True,
                "can_pickup": True,
                "can_authorize_medical": True,
            },
            headers=admin_headers,
        )
        assert unknown_age_verify.status_code == 422

        # 9. Admin matches application to guardian and learner profiles and attaches parent account
        match_res = admin_client.post(
            f"/api/v1/admin/applications/{application_id}/profile-match",
            json={
                "guardian_profile_id": str(guardian_id),
                "learner_profile_id": str(learner_id),
                "matching_notes": "Matched application to verified guardian and learner profiles",
            },
            headers=admin_headers,
        )
        assert match_res.status_code == 200, match_res.text
        assert match_res.json()["admitted_at"] is None

        attach_g_res = admin_client.post(
            f"/api/v1/admin/guardians/{guardian_id}/account-attachment",
            json={
                "account_id": str(parent_account_id),
                "assignment_notes": "Attached approved parent portal account",
            },
            headers=admin_headers,
        )
        assert attach_g_res.status_code == 200, attach_g_res.text
        assert attach_g_res.json()["account_id"] == str(parent_account_id)

        # Parent and linked child cannot share the same account
        same_acct_res = admin_client.post(
            f"/api/v1/admin/learners/{learner_id}/account-attachment",
            json={
                "account_id": str(parent_account_id),
                "assignment_notes": "Attempt to attach parent account to child profile",
            },
            headers=admin_headers,
        )
        assert same_acct_res.status_code == 422

        # Attach distinct learner account to learner profile
        attach_l_res = admin_client.post(
            f"/api/v1/admin/learners/{learner_id}/account-attachment",
            json={
                "account_id": str(learner_account_id),
                "assignment_notes": "Attached approved learner portal account",
            },
            headers=admin_headers,
        )
        assert attach_l_res.status_code == 200, attach_l_res.text
        assert attach_l_res.json()["account_id"] == str(learner_account_id)

        # 10. Before link verification, parent can see own guardian profile and pending
        #     relationship, but CANNOT read learner records or grant consents for the learner.
        pending_family_res = parent_client.get("/api/v1/me/family", headers=parent_headers)
        assert pending_family_res.status_code == 200
        assert pending_family_res.json()["guardian_profile"]["id"] == str(guardian_id)
        assert pending_family_res.json()["authorized_learners"] == []
        assert (
            parent_client.get(
                f"/api/v1/me/learners/{learner_id}",
                headers=parent_headers,
            ).status_code
            == 404
        )

        # 11. Admin verifies guardian authority with minor date_of_birth
        verify_res = admin_client.post(
            f"/api/v1/admin/guardian-learner-links/{link_id}/decisions",
            json={
                "decision": "verified",
                "verification_method": "birth_certificate",
                "evidence_summary": "Verified original birth certificate showing minor DOB",
                "learner_date_of_birth": "2015-04-12",
                "can_access_records": True,
                "can_pickup": True,
                "can_authorize_medical": False,
            },
            headers=admin_headers,
        )
        assert verify_res.status_code == 200, verify_res.text
        assert verify_res.json()["relationship"]["status"] == "verified"
        assert verify_res.json()["relationship"]["can_access_records"] is True
        assert verify_res.json()["latest_check"]["decision"] == "verified"

        # 12. Now parent can access authorized learner and manage consents
        family_res = parent_client.get("/api/v1/me/family", headers=parent_headers)
        assert family_res.status_code == 200
        assert len(family_res.json()["authorized_learners"]) == 1
        assert family_res.json()["authorized_learners"][0]["id"] == str(learner_id)

        learner_detail_res = parent_client.get(
            f"/api/v1/me/learners/{learner_id}",
            headers=parent_headers,
        )
        assert learner_detail_res.status_code == 200
        assert len(learner_detail_res.json()["consents"]) == 1

        # Cross-family isolation: another authenticated parent cannot view or consent
        # for this learner.
        other_g_id = ledger.create_guardian_profile(
            account_id=other_parent_account_id,
            first_name="Other",
            last_name="Parent",
            email=other_parent_email,
            identity_verified=True,
        )
        assert other_g_id is not None
        assert (
            other_parent_client.get(
                f"/api/v1/me/learners/{learner_id}",
                headers=other_parent_headers,
            ).status_code
            == 404
        )
        assert (
            other_parent_client.post(
                "/api/v1/me/consents",
                json={
                    "learner_profile_id": str(learner_id),
                    "purpose_code": "learning_feedback",
                    "document_version_id": decl_version_id,
                    "status": "granted",
                },
                headers=other_parent_headers,
            ).status_code
            == 403
        )

        # 13. Parent records explicit consent decision, withdraws without reason, and re-grants
        deny_feedback_res = parent_client.post(
            "/api/v1/me/consents",
            json={
                "learner_profile_id": str(learner_id),
                "purpose_code": "learning_feedback",
                "document_version_id": decl_version_id,
                "status": "denied",
            },
            headers=parent_headers,
        )
        assert deny_feedback_res.status_code == 201, deny_feedback_res.text
        assert deny_feedback_res.json()["status"] == "denied"

        # Withdraw the application-matched granted consent (app_processing) without a reason
        matched_consent_id = learner_detail_res.json()["consents"][0]["id"]
        withdraw_res = parent_client.post(
            f"/api/v1/me/consents/{matched_consent_id}/withdraw",
            json={},
            headers=parent_headers,
        )
        assert withdraw_res.status_code == 200, withdraw_res.text
        assert withdraw_res.json()["status"] == "withdrawn"
        assert withdraw_res.json()["withdrawn_at"] is not None
        assert withdraw_res.json()["withdrawal_reason"] is None
        event_types = [e["event_type"] for e in withdraw_res.json()["events"]]
        assert event_types == ["consent_granted", "profile_linked", "consent_withdrawn"]

        # Renewed grant after withdrawal succeeds as a distinct consent record
        regrant_res = parent_client.post(
            "/api/v1/me/consents",
            json={
                "learner_profile_id": str(learner_id),
                "purpose_code": "app_processing",
                "document_version_id": decl_version_id,
                "status": "granted",
            },
            headers=parent_headers,
        )
        assert regrant_res.status_code == 201, regrant_res.text
        assert regrant_res.json()["id"] != matched_consent_id
        assert regrant_res.json()["status"] == "granted"

        # Required document without published version returns 503 on acceptance or consent
        unavail_acc_res = parent_client.post(
            "/api/v1/me/document-acceptances",
            json={
                "document_version_id": str(decl_version_id),
                "document_slug": "terms-of-service",
            },
            headers=parent_headers,
        )
        assert unavail_acc_res.status_code == 503

        unavail_consent_res = parent_client.post(
            "/api/v1/me/consents",
            json={
                "learner_profile_id": str(learner_id),
                "purpose_code": "terms_compliance",
                "document_version_id": decl_version_id,
                "status": "granted",
            },
            headers=parent_headers,
        )
        assert unavail_consent_res.status_code == 503

        # 14. Historical accepted document version remains accessible after retirement;
        #     unpublished drafts stay private (404).
        hist_text = "Historical Photography Consent v99 accepted prior to retirement."
        hist_sha = hashlib.sha256(hist_text.encode("utf-8")).hexdigest()
        photo_doc_id = ledger.scalar(
            "SELECT id FROM lms.legal_documents WHERE slug = 'promotional-photography-consent'"
        )
        hist_ver_id = ledger.create_document_version(
            document_id=photo_doc_id,
            version_number=99,
            content_text=hist_text,
            is_active=True,
            published=True,
        )
        acc_hist_res = parent_client.post(
            "/api/v1/me/document-acceptances",
            json={
                "document_version_id": str(hist_ver_id),
                "document_slug": "promotional-photography-consent",
            },
            headers=parent_headers,
        )
        assert acc_hist_res.status_code == 201, acc_hist_res.text

        # Retire v99 in the database
        with ledger.connect() as conn:
            conn.execute(
                "UPDATE lms.legal_document_versions SET is_active = false WHERE id = %s",
                (hist_ver_id,),
            )

        # Parent who accepted v99 can still retrieve its exact historical wording
        hist_get_res = parent_client.get(
            f"/api/v1/me/document-versions/{hist_ver_id}",
            headers=parent_headers,
        )
        assert hist_get_res.status_code == 200, hist_get_res.text
        assert hist_get_res.json()["version"]["content_text"] == hist_text
        assert hist_get_res.json()["version"]["content_sha256"] == hist_sha

        # Other parent who never accepted v99 cannot retrieve it after retirement
        assert (
            other_parent_client.get(
                f"/api/v1/me/document-versions/{hist_ver_id}",
                headers=other_parent_headers,
            ).status_code
            == 404
        )

        # Unpublished draft version ID is never exposed on /api/v1/me/document-versions/{id}
        draft_ver_id = ledger.scalar(
            "SELECT v.id FROM lms.legal_document_versions v "
            "JOIN lms.legal_documents d ON d.id = v.document_id "
            "WHERE d.slug = 'terms-of-service' AND v.published_at IS NULL LIMIT 1"
        )
        assert (
            parent_client.get(
                f"/api/v1/me/document-versions/{draft_ver_id}",
                headers=parent_headers,
            ).status_code
            == 404
        )
        assert (
            admin_client.get(
                f"/api/v1/me/document-versions/{draft_ver_id}",
                headers=admin_headers,
            ).status_code
            == 404
        )

        # 15. Learner self-access works for own profile and consent history,
        #     but learner cannot call guardian consent mutation endpoints.
        learner_self_res = learner_client.get(
            f"/api/v1/me/learners/{learner_id}",
            headers=learner_headers,
        )
        assert learner_self_res.status_code == 200
        assert learner_self_res.json()["profile"]["id"] == str(learner_id)

        learner_consents_res = learner_client.get("/api/v1/me/consents", headers=learner_headers)
        assert learner_consents_res.status_code == 200
        assert len(learner_consents_res.json()["consents"]) >= 2

        learner_write_res = learner_client.post(
            "/api/v1/me/consents",
            json={
                "learner_profile_id": str(learner_id),
                "purpose_code": "learning_feedback",
                "document_version_id": decl_version_id,
                "status": "granted",
            },
            headers=learner_headers,
        )
        assert learner_write_res.status_code == 403

        # 16. Admin list and detail inspection endpoints
        g_list = admin_client.get(
            "/api/v1/admin/guardians",
            params={"search": "Ochieng", "identity_verified": True, "has_account": True},
            headers=admin_headers,
        )
        assert g_list.status_code == 200
        assert any(g["id"] == str(guardian_id) for g in g_list.json()["items"])

        g_detail = admin_client.get(
            f"/api/v1/admin/guardians/{guardian_id}",
            headers=admin_headers,
        )
        assert g_detail.status_code == 200
        assert len(g_detail.json()["relationships"]) == 1
        assert len(g_detail.json()["document_acceptances"]) >= 2

        l_list = admin_client.get(
            "/api/v1/admin/learners",
            params={"search": "Zuri", "has_account": True},
            headers=admin_headers,
        )
        assert l_list.status_code == 200
        assert any(item["id"] == str(learner_id) for item in l_list.json()["items"])

        admin_consents = admin_client.get(
            "/api/v1/admin/consents",
            params={"learner_profile_id": str(learner_id)},
            headers=admin_headers,
        )
        assert admin_consents.status_code == 200
        assert admin_consents.json()["total"] >= 3

        admin_acceptances = admin_client.get(
            "/api/v1/admin/document-acceptances",
            params={"guardian_profile_id": str(guardian_id)},
            headers=admin_headers,
        )
        assert admin_acceptances.status_code == 200
        assert admin_acceptances.json()["total"] >= 2

        # 17. Adult learner (>= 18) boundary via API: childhood scope fails (422),
        #     explicit adult_learner_authorized with evidence succeeds (200).
        adult_res = admin_client.post(
            "/api/v1/admin/learners",
            json={
                "first_name": "Baraka",
                "last_name": "Ochieng",
                "date_of_birth": str(date(2005, 1, 15)),
            },
            headers=admin_headers,
        )
        assert adult_res.status_code == 201
        adult_id = uuid.UUID(adult_res.json()["id"])
        ledger.register_learner_profile(adult_id)

        adult_link_res = admin_client.post(
            "/api/v1/admin/guardian-learner-links",
            json={
                "guardian_profile_id": str(guardian_id),
                "learner_profile_id": str(adult_id),
                "relationship": "parent",
                "authority_scope": "full_legal_guardian",
            },
            headers=admin_headers,
        )
        assert adult_link_res.status_code == 201
        adult_link_id = adult_link_res.json()["id"]

        adult_childhood_verify = admin_client.post(
            f"/api/v1/admin/guardian-learner-links/{adult_link_id}/decisions",
            json={
                "decision": "verified",
                "verification_method": "national_id",
                "evidence_summary": "Attempt to verify adult with childhood authority scope",
                "can_access_records": True,
                "can_pickup": False,
                "can_authorize_medical": False,
            },
            headers=admin_headers,
        )
        assert adult_childhood_verify.status_code == 422

        adult_authorized_verify = admin_client.post(
            f"/api/v1/admin/guardian-learner-links/{adult_link_id}/decisions",
            json={
                "decision": "verified",
                "verification_method": "signed_adult_learner_mandate",
                "evidence_summary": "Signed authorization from adult learner on file",
                "authority_scope": "adult_learner_authorized",
                "adult_authorization_evidence": (
                    "Signed adult learner authorization form #AL-2026-09"
                ),
                "can_access_records": True,
                "can_pickup": False,
                "can_authorize_medical": False,
            },
            headers=admin_headers,
        )
        assert adult_authorized_verify.status_code == 200, adult_authorized_verify.text
        assert (
            adult_authorized_verify.json()["relationship"]["authority_scope"]
            == "adult_learner_authorized"
        )
        assert (
            parent_client.get(
                f"/api/v1/me/learners/{adult_id}",
                headers=parent_headers,
            ).status_code
            == 200
        )


def test_database_error_classification_connectivity_outage_returns_503_problem_details(
    ledger: FixtureLedger,
    database_target: DatabaseTarget,
    api_factory: AsyncConnectionFactory,
    portal_factory: AsyncConnectionFactory,
) -> None:
    """Connectivity/operational outages raise PeopleServiceUnavailableError
    returning 503 Problem Details."""
    provider = FakeIdentityProvider()
    admin_email = f"admin-outage-{uuid.uuid4().hex[:8]}@jjengacode.test"
    _, admin_supa_id = ledger.create_account(
        email=admin_email,
        status="active",
        roles=("administrator",),
    )
    provider.register_user(
        FakeProviderUser(
            supabase_user_id=admin_supa_id,
            email=admin_email,
            password="CorrectHorseBatteryStaple!99",
            mfa_enrolled=True,
            totp_factor_id="factor-admin-outage",
            valid_totp_code="654321",
        )
    )

    @asynccontextmanager
    async def broken_portal_factory():  # type: ignore[no-untyped-def]
        raise psycopg.OperationalError(
            "connection to server on 127.0.0.1:5433 failed: Connection refused"
        )
        yield  # type: ignore

    settings = Settings(
        _env_file=None,
        environment="test",
        public_app_url=ORIGIN,
        cors_origins=[ORIGIN],
    )
    app = create_app(
        settings=settings,
        program_repository=PostgresProgramRepository(api_factory),
        application_repository=PostgresApplicationRepository(api_factory),
        identity_provider=provider,
        identity_repository=PostgresIdentityRepository(portal_factory),
        token_cipher=ReversibleTestCipher(),
        auth_rate_limiter=PostgresAuthRateLimiter(portal_factory),
        public_legal_document_repository=PostgresPublicLegalDocumentRepository(api_factory),
        family_portal_repository=PostgresFamilyPortalRepository(broken_portal_factory),
    )
    with TestClient(app) as client:
        admin_headers = _sign_in_session(client, email=admin_email, verify_totp_code="654321")

        # 1. Read outage -> 503 Problem Details
        read_res = client.get("/api/v1/admin/guardians", headers=admin_headers)
        assert read_res.status_code == 503
        assert read_res.headers.get("retry-after") == "5"
        assert "no-store" in read_res.headers.get("cache-control", "")
        problem = read_res.json()
        assert problem["title"] == "Service Unavailable"
        assert "driver" not in read_res.text.lower()
        assert "connection to server" not in read_res.text.lower()

        # 2. Mutation outage -> 503 Problem Details
        mut_res = client.post(
            "/api/v1/admin/guardians",
            json={
                "first_name": "Test",
                "last_name": "Outage",
                "email": "outage@example.test",
                "preferred_contact_channel": "email",
            },
            headers=admin_headers,
        )
        assert mut_res.status_code == 503
        assert mut_res.headers.get("retry-after") == "5"
        assert "no-store" in mut_res.headers.get("cache-control", "")
        assert "connection to server" not in mut_res.text.lower()


def test_authoritative_application_matching_lifecycle(
    ledger: FixtureLedger,
    database_target: DatabaseTarget,
    api_factory: AsyncConnectionFactory,
    portal_factory: AsyncConnectionFactory,
) -> None:
    """Application matching returns authoritative admitted_at and populates all
    profile references."""
    provider = FakeIdentityProvider()
    admin_email = f"admin-match-{uuid.uuid4().hex[:8]}@jjengacode.test"
    _, admin_supa_id = ledger.create_account(
        email=admin_email,
        status="active",
        roles=("administrator",),
    )
    provider.register_user(
        FakeProviderUser(
            supabase_user_id=admin_supa_id,
            email=admin_email,
            password="CorrectHorseBatteryStaple!99",
            mfa_enrolled=True,
            totp_factor_id="factor-admin-match",
            valid_totp_code="654321",
        )
    )

    prog_id = ledger.create_program("match-prog", "open")
    prog_slug = str(ledger.scalar("SELECT slug FROM lms.programs WHERE id = %s", (prog_id,)))

    with _build_db_backed_app(database_target, api_factory, portal_factory, provider) as client:
        admin_headers = _sign_in_session(client, email=admin_email, verify_totp_code="654321")
        decl_ver_id = client.get("/api/v1/documents/learner-enrolment-declaration").json()[
            "active_version"
        ]["id"]

        # Submit application with acceptances and consents
        app_res = client.post(
            f"/api/v1/programs/{prog_slug}/applications",
            json={
                "idempotency_key": str(uuid.uuid4()),
                "guardian_name": "Mama Grace",
                "guardian_email": "grace@example.test",
                "guardian_relationship": "parent",
                "learner_name": "Faith Grace",
                "learner_age_years": 10,
                "declaration_accepted": True,
                "declaration_version": 1,
                "document_acceptances": [
                    {
                        "document_version_id": decl_ver_id,
                        "document_slug": "learner-enrolment-declaration",
                    }
                ],
                "consent_decisions": [
                    {
                        "purpose_code": "app_processing",
                        "document_version_id": decl_ver_id,
                        "status": "granted",
                    }
                ],
            },
        )
        assert app_res.status_code == 201
        app_id = uuid.UUID(app_res.json()["id"])

        # Check DB before match: matched_guardian_profile_id is NULL
        assert (
            ledger.scalar(
                "SELECT matched_guardian_profile_id FROM lms.enrolment_applications WHERE id = %s",
                (app_id,),
            )
            is None
        )
        assert (
            ledger.scalar(
                "SELECT guardian_profile_id FROM lms.guardian_consents WHERE application_id = %s",
                (app_id,),
            )
            is None
        )

        # Admin creates guardian, learner, and link
        g_res = client.post(
            "/api/v1/admin/guardians",
            json={
                "first_name": "Mama",
                "last_name": "Grace",
                "email": "grace@example.test",
                "preferred_contact_channel": "email",
            },
            headers=admin_headers,
        )
        g_id = uuid.UUID(g_res.json()["id"])
        ledger.register_guardian_profile(g_id)

        l_res = client.post(
            "/api/v1/admin/learners",
            json={"first_name": "Faith", "last_name": "Grace", "date_of_birth": "2016-01-01"},
            headers=admin_headers,
        )
        l_id = uuid.UUID(l_res.json()["id"])
        ledger.register_learner_profile(l_id)

        client.post(
            "/api/v1/admin/guardian-learner-links",
            json={
                "guardian_profile_id": str(g_id),
                "learner_profile_id": str(l_id),
                "relationship": "parent",
                "authority_scope": "full_legal_guardian",
            },
            headers=admin_headers,
        )

        # Match application to profiles
        m_res = client.post(
            f"/api/v1/admin/applications/{app_id}/profile-match",
            json={
                "guardian_profile_id": str(g_id),
                "learner_profile_id": str(l_id),
                "matching_notes": "Matched applicant",
            },
            headers=admin_headers,
        )
        assert m_res.status_code == 200
        assert m_res.json()["admitted_at"] is None

        # Check DB after match: matched_guardian_profile_id and matched_learner_profile_id populated
        assert (
            ledger.scalar(
                "SELECT matched_guardian_profile_id FROM lms.enrolment_applications WHERE id = %s",
                (app_id,),
            )
            == g_id
        )
        assert (
            ledger.scalar(
                "SELECT matched_learner_profile_id FROM lms.enrolment_applications WHERE id = %s",
                (app_id,),
            )
            == l_id
        )
        assert (
            ledger.scalar(
                "SELECT guardian_profile_id FROM lms.guardian_consents WHERE application_id = %s",
                (app_id,),
            )
            == g_id
        )
        assert (
            ledger.scalar(
                "SELECT learner_profile_id FROM lms.guardian_consents WHERE application_id = %s",
                (app_id,),
            )
            == l_id
        )
        # Consent events have profile_linked
        assert (
            ledger.scalar(
                "SELECT count(*) FROM lms.consent_events ce "
                "JOIN lms.guardian_consents gc ON gc.id = ce.consent_id "
                "WHERE gc.application_id = %s AND ce.event_type = 'profile_linked'",
                (app_id,),
            )
            == 1
        )

        # Idempotent re-matching succeeds
        m_replay = client.post(
            f"/api/v1/admin/applications/{app_id}/profile-match",
            json={
                "guardian_profile_id": str(g_id),
                "learner_profile_id": str(l_id),
                "matching_notes": "Re-match",
            },
            headers=admin_headers,
        )
        assert m_replay.status_code == 200

        # Now test matching an application that is already admitted
        with ledger.connect() as conn:
            conn.execute(
                "UPDATE lms.enrolment_applications "
                "SET status = 'approved', admitted_at = now() WHERE id = %s",
                (app_id,),
            )

        m_admitted = client.post(
            f"/api/v1/admin/applications/{app_id}/profile-match",
            json={
                "guardian_profile_id": str(g_id),
                "learner_profile_id": str(l_id),
                "matching_notes": "Admitted check",
            },
            headers=admin_headers,
        )
        assert m_admitted.status_code == 200
        assert m_admitted.json()["admitted_at"] is not None


def test_application_review_decision_records_audit_and_never_enrols(
    ledger: FixtureLedger,
    database_target: DatabaseTarget,
    api_factory: AsyncConnectionFactory,
    portal_factory: AsyncConnectionFactory,
) -> None:
    """Admissions review is a human decision: approval needs matched profiles, stamps
    admitted_at and reviewed_at, writes an audit event, and never creates an enrolment."""
    provider = FakeIdentityProvider()
    admin_email = f"admin-review-{uuid.uuid4().hex[:8]}@jjengacode.test"
    _, admin_supa_id = ledger.create_account(
        email=admin_email,
        status="active",
        roles=("administrator",),
    )
    provider.register_user(
        FakeProviderUser(
            supabase_user_id=admin_supa_id,
            email=admin_email,
            password="CorrectHorseBatteryStaple!99",
            mfa_enrolled=True,
            totp_factor_id="factor-admin-review",
            valid_totp_code="246810",
        )
    )

    prog_id = ledger.create_program("review-prog", "open")
    prog_slug = str(ledger.scalar("SELECT slug FROM lms.programs WHERE id = %s", (prog_id,)))

    def _submit(client: TestClient, learner_name: str) -> uuid.UUID:
        res = client.post(
            f"/api/v1/programs/{prog_slug}/applications",
            json={
                "idempotency_key": str(uuid.uuid4()),
                "guardian_name": "Baba Otieno",
                "guardian_email": "otieno@example.test",
                "guardian_relationship": "parent",
                "learner_name": learner_name,
                "learner_age_years": 11,
                "declaration_accepted": True,
                "declaration_version": 1,
            },
        )
        assert res.status_code == 201, res.text
        return uuid.UUID(res.json()["id"])

    def _status(app_id: uuid.UUID) -> str:
        return str(
            ledger.scalar(
                "SELECT status::text FROM lms.enrolment_applications WHERE id = %s", (app_id,)
            )
        )

    with _build_db_backed_app(database_target, api_factory, portal_factory, provider) as client:
        admin_headers = _sign_in_session(client, email=admin_email, verify_totp_code="246810")
        app_id = _submit(client, "Achieng Otieno")
        url = f"/api/v1/admin/applications/{app_id}/review-decision"

        # CSRF/session boundary: no headers -> refused before any write.
        unauth = client.post(
            url,
            json={
                "decision": "under_review",
                "expected_status": "submitted",
                "decision_notes": "No CSRF token supplied",
            },
        )
        assert unauth.status_code in (401, 403)
        assert _status(app_id) == "submitted"

        # Short notes are rejected by the API contract.
        short = client.post(
            url,
            json={
                "decision": "under_review",
                "expected_status": "submitted",
                "decision_notes": "ok",
            },
            headers=admin_headers,
        )
        assert short.status_code == 422

        # submitted -> under_review
        r1 = client.post(
            url,
            json={
                "decision": "under_review",
                "expected_status": "submitted",
                "decision_notes": "Picked up for panel review",
            },
            headers=admin_headers,
        )
        assert r1.status_code == 200, r1.text
        body1 = r1.json()
        assert body1["status"] == "under_review"
        assert body1["admitted_at"] is None
        assert body1["creates_enrolment"] is False
        assert (
            ledger.scalar(
                "SELECT reviewed_at IS NOT NULL FROM lms.enrolment_applications WHERE id = %s",
                (app_id,),
            )
            is True
        )

        # Stale expected status -> 409 and no change.
        stale = client.post(
            url,
            json={
                "decision": "rejected",
                "expected_status": "submitted",
                "decision_notes": "Stale reviewer tab",
            },
            headers=admin_headers,
        )
        assert stale.status_code == 409
        assert _status(app_id) == "under_review"

        # Approval without matched profiles -> 422, matching does not imply approval.
        unmatched = client.post(
            url,
            json={
                "decision": "approved",
                "expected_status": "under_review",
                "decision_notes": "Trying to approve unmatched",
            },
            headers=admin_headers,
        )
        assert unmatched.status_code == 422
        assert _status(app_id) == "under_review"

        # Create and match profiles, then approve.
        g_res = client.post(
            "/api/v1/admin/guardians",
            json={
                "first_name": "Baba",
                "last_name": "Otieno",
                "email": "otieno@example.test",
                "preferred_contact_channel": "email",
            },
            headers=admin_headers,
        )
        g_id = uuid.UUID(g_res.json()["id"])
        ledger.register_guardian_profile(g_id)
        l_res = client.post(
            "/api/v1/admin/learners",
            json={"first_name": "Achieng", "last_name": "Otieno", "date_of_birth": "2015-02-02"},
            headers=admin_headers,
        )
        l_id = uuid.UUID(l_res.json()["id"])
        ledger.register_learner_profile(l_id)
        link_res = client.post(
            "/api/v1/admin/guardian-learner-links",
            json={
                "guardian_profile_id": str(g_id),
                "learner_profile_id": str(l_id),
                "relationship": "parent",
                "authority_scope": "full_legal_guardian",
            },
            headers=admin_headers,
        )
        assert link_res.status_code in (200, 201), link_res.text
        match_res = client.post(
            f"/api/v1/admin/applications/{app_id}/profile-match",
            json={
                "guardian_profile_id": str(g_id),
                "learner_profile_id": str(l_id),
                "matching_notes": "Matched before approval",
            },
            headers=admin_headers,
        )
        assert match_res.status_code == 200, match_res.text
        assert _status(app_id) == "under_review"

        approve = client.post(
            url,
            json={
                "decision": "approved",
                "expected_status": "under_review",
                "decision_notes": "Panel approved placement",
            },
            headers=admin_headers,
        )
        assert approve.status_code == 200, approve.text
        approved_body = approve.json()
        assert approved_body["status"] == "approved"
        assert approved_body["admitted_at"] is not None
        assert approved_body["creates_enrolment"] is False

        # Safe replay of the same decision writes no extra audit event.
        replay = client.post(
            url,
            json={
                "decision": "approved",
                "expected_status": "approved",
                "decision_notes": "Double click on approve",
            },
            headers=admin_headers,
        )
        assert replay.status_code == 200
        assert replay.json()["admitted_at"] == approved_body["admitted_at"]

        review_events = ledger.scalar(
            "SELECT count(*) FROM lms.application_audit_events "
            "WHERE application_id = %s AND detail->>'action' = 'review_decision'",
            (app_id,),
        )
        assert review_events == 2
        assert (
            ledger.scalar(
                "SELECT bool_and((detail->>'creates_enrolment')::boolean = false) "
                "FROM lms.application_audit_events "
                "WHERE application_id = %s AND detail->>'action' = 'review_decision'",
                (app_id,),
            )
            is True
        )
        # Approval is an admissions decision only: no enrolment row is created.
        assert (
            ledger.scalar(
                "SELECT count(*) FROM lms.enrolments WHERE application_id = %s", (app_id,)
            )
            == 0
        )

        # Detail exposes admission timestamps and newest-first review history.
        detail = client.get(f"/api/v1/admin/applications/{app_id}", headers=admin_headers)
        assert detail.status_code == 200
        detail_body = detail.json()
        assert detail_body["status"] == "approved"
        assert detail_body["admitted_at"] == approved_body["admitted_at"]
        assert detail_body["reviewed_at"] is not None
        assert [(e["from_status"], e["to_status"]) for e in detail_body["review_history"]] == [
            ("under_review", "approved"),
            ("submitted", "under_review"),
        ]
        assert detail_body["review_history"][0]["notes"] == "Panel approved placement"

        # Revoking an approval clears the admission stamp.
        reject = client.post(
            url,
            json={
                "decision": "rejected",
                "expected_status": "approved",
                "decision_notes": "Family declined the offer",
            },
            headers=admin_headers,
        )
        assert reject.status_code == 200, reject.text
        assert reject.json()["admitted_at"] is None
        assert (
            ledger.scalar(
                "SELECT admitted_at IS NULL AND admitted_by_account_id IS NULL "
                "FROM lms.enrolment_applications WHERE id = %s",
                (app_id,),
            )
            is True
        )

        # Withdrawn applications are closed.
        other_id = _submit(client, "Baraka Otieno")
        other_url = f"/api/v1/admin/applications/{other_id}/review-decision"
        withdraw = client.post(
            other_url,
            json={
                "decision": "withdrawn",
                "expected_status": "submitted",
                "decision_notes": "Family withdrew by phone",
            },
            headers=admin_headers,
        )
        assert withdraw.status_code == 200, withdraw.text
        reopen = client.post(
            other_url,
            json={
                "decision": "under_review",
                "expected_status": "withdrawn",
                "decision_notes": "Attempt to reopen",
            },
            headers=admin_headers,
        )
        assert reopen.status_code == 422
        assert _status(other_id) == "withdrawn"


def test_mutation_idempotency_conflicts_and_concurrent_precondition_failures(
    ledger: FixtureLedger,
    database_target: DatabaseTarget,
    api_factory: AsyncConnectionFactory,
    portal_factory: AsyncConnectionFactory,
) -> None:
    """Mutations honour idempotency keys and reject concurrent precondition violations with 409."""
    provider = FakeIdentityProvider()
    admin_email = f"admin-idem-{uuid.uuid4().hex[:8]}@jjengacode.test"
    _, admin_supa_id = ledger.create_account(
        email=admin_email,
        status="active",
        roles=("administrator",),
    )
    provider.register_user(
        FakeProviderUser(
            supabase_user_id=admin_supa_id,
            email=admin_email,
            password="CorrectHorseBatteryStaple!99",
            mfa_enrolled=True,
            totp_factor_id="factor-admin-idem",
            valid_totp_code="654321",
        )
    )

    with (
        _build_db_backed_app(database_target, api_factory, portal_factory, provider) as client,
        _build_db_backed_app(database_target, api_factory, portal_factory, provider) as client2,
    ):
        admin_headers = _sign_in_session(client, email=admin_email, verify_totp_code="654321")
        key = str(uuid.uuid4())

        payload = {
            "first_name": "Idem",
            "last_name": "Guardian",
            "email": "idem@example.test",
            "preferred_contact_channel": "email",
            "idempotency_key": key,
        }
        r1 = client.post("/api/v1/admin/guardians", json=payload, headers=admin_headers)
        assert r1.status_code == 201, r1.text
        g_id = r1.json()["id"]
        ledger.register_guardian_profile(uuid.UUID(g_id))

        # Replay with same payload succeeds and returns same ID
        r_replay = client.post("/api/v1/admin/guardians", json=payload, headers=admin_headers)
        assert r_replay.status_code == 201
        assert r_replay.json()["id"] == g_id

        # Distinct administrator account using the same idempotency key gets an isolated receipt
        admin2_email = f"admin2-idem-{uuid.uuid4().hex[:8]}@jjengacode.test"
        _, admin2_supa_id = ledger.create_account(
            email=admin2_email,
            status="active",
            roles=("administrator",),
        )
        provider.register_user(
            FakeProviderUser(
                supabase_user_id=admin2_supa_id,
                email=admin2_email,
                password="CorrectHorseBatteryStaple!99",
                mfa_enrolled=True,
                totp_factor_id="factor-admin2-idem",
                valid_totp_code="654321",
            )
        )
        admin2_headers = _sign_in_session(client2, email=admin2_email, verify_totp_code="654321")

        # Admin 2 creates a guardian using the exact same idempotency key
        admin2_payload = {
            "first_name": "Admin2Idem",
            "last_name": "Guardian",
            "email": "admin2idem@example.test",
            "preferred_contact_channel": "email",
            "idempotency_key": key,
        }
        r_admin2 = client2.post(
            "/api/v1/admin/guardians", json=admin2_payload, headers=admin2_headers
        )
        assert r_admin2.status_code == 201, r_admin2.text
        g2_id = r_admin2.json()["id"]
        ledger.register_guardian_profile(uuid.UUID(g2_id))
        assert g2_id != g_id

        # Admin 1 replays key -> still gets g_id
        r1_replay_again = client.post(
            "/api/v1/admin/guardians", json=payload, headers=admin_headers
        )
        assert r1_replay_again.status_code == 201
        assert r1_replay_again.json()["id"] == g_id

        # Admin 2 replays key -> still gets g2_id
        r2_replay = client2.post(
            "/api/v1/admin/guardians", json=admin2_payload, headers=admin2_headers
        )
        assert r2_replay.status_code == 201
        assert r2_replay.json()["id"] == g2_id

        # Conflict with altered payload and same idempotency_key returns 409
        conflicting_payload = {**payload, "first_name": "ChangedName"}
        r_conflict = client.post(
            "/api/v1/admin/guardians", json=conflicting_payload, headers=admin_headers
        )
        assert r_conflict.status_code == 409
        assert "application/problem+json" in r_conflict.headers.get("content-type", "")

        # Stale expected_updated_at on guardian patch returns 409
        stale_patch = client.patch(
            f"/api/v1/admin/guardians/{g_id}",
            json={
                "audit_notes": "Stale update attempt",
                "first_name": "NewName",
                "expected_updated_at": "2020-01-01T00:00:00Z",
            },
            headers=admin_headers,
        )
        assert stale_patch.status_code == 409

        # Stale expected_status on authority decision returns 409
        l_res = client.post(
            "/api/v1/admin/learners",
            json={"first_name": "Test", "last_name": "Child", "date_of_birth": "2016-01-01"},
            headers=admin_headers,
        )
        l_id = l_res.json()["id"]
        ledger.register_learner_profile(uuid.UUID(l_id))

        link_res = client.post(
            "/api/v1/admin/guardian-learner-links",
            json={
                "guardian_profile_id": g_id,
                "learner_profile_id": l_id,
                "relationship": "parent",
                "authority_scope": "full_legal_guardian",
            },
            headers=admin_headers,
        )
        link_id = link_res.json()["id"]

        stale_dec = client.post(
            f"/api/v1/admin/guardian-learner-links/{link_id}/decisions",
            json={
                "decision": "verified",
                "verification_method": "birth_certificate",
                "evidence_summary": "Inspecting valid birth certificate",
                "expected_status": "verified",  # Actually pending_verification!
                "can_access_records": True,
                "can_pickup": True,
                "can_authorize_medical": True,
            },
            headers=admin_headers,
        )
        assert stale_dec.status_code == 409


def test_parent_onboarding_from_default_unverified_account_and_per_learner_isolation(
    ledger: FixtureLedger,
    database_target: DatabaseTarget,
    api_factory: AsyncConnectionFactory,
    portal_factory: AsyncConnectionFactory,
) -> None:
    """Parent account starts with guardian_verified=false, transitions on
    attachment, and isolates learners."""
    provider = FakeIdentityProvider()
    admin_email = f"admin-onboard-{uuid.uuid4().hex[:8]}@jjengacode.test"
    _, admin_supa_id = ledger.create_account(
        email=admin_email,
        status="active",
        roles=("administrator",),
    )
    provider.register_user(
        FakeProviderUser(
            supabase_user_id=admin_supa_id,
            email=admin_email,
            password="CorrectHorseBatteryStaple!99",
            mfa_enrolled=True,
            totp_factor_id="factor-admin-onboard",
            valid_totp_code="654321",
        )
    )

    parent_email = f"parent-onboard-{uuid.uuid4().hex[:8]}@example.test"
    parent_account_id, parent_supa_id = ledger.create_account(
        email=parent_email,
        status="active",
        guardian_verified=False,  # starts as unverified
        roles=("parent",),
    )
    provider.register_user(
        FakeProviderUser(
            supabase_user_id=parent_supa_id,
            email=parent_email,
            password="CorrectHorseBatteryStaple!99",
        )
    )

    with (
        _build_db_backed_app(
            database_target, api_factory, portal_factory, provider
        ) as admin_client,
        _build_db_backed_app(
            database_target, api_factory, portal_factory, provider
        ) as parent_client,
    ):
        admin_headers = _sign_in_session(admin_client, email=admin_email, verify_totp_code="654321")

        # Admin creates verified guardian profile
        g_res = admin_client.post(
            "/api/v1/admin/guardians",
            json={
                "first_name": "Onboarding",
                "last_name": "Parent",
                "email": parent_email,
                "preferred_contact_channel": "email",
                "identity_verified": True,
            },
            headers=admin_headers,
        )
        g_id = uuid.UUID(g_res.json()["id"])
        ledger.register_guardian_profile(g_id)

        # Admin attaches account
        att_res = admin_client.post(
            f"/api/v1/admin/guardians/{g_id}/account-attachment",
            json={
                "account_id": str(parent_account_id),
                "assignment_notes": "Onboarding verification",
            },
            headers=admin_headers,
        )
        assert att_res.status_code == 200

        # Assert guardian_verified is now true on lms.accounts
        assert (
            ledger.scalar(
                "SELECT guardian_verified FROM lms.accounts WHERE id = %s", (parent_account_id,)
            )
            is True
        )

        # Create two learners
        l1_res = admin_client.post(
            "/api/v1/admin/learners",
            json={"first_name": "ChildOne", "last_name": "Parent", "date_of_birth": "2015-01-01"},
            headers=admin_headers,
        )
        l1_id = uuid.UUID(l1_res.json()["id"])
        ledger.register_learner_profile(l1_id)

        l2_res = admin_client.post(
            "/api/v1/admin/learners",
            json={"first_name": "ChildTwo", "last_name": "Parent", "date_of_birth": "2017-01-01"},
            headers=admin_headers,
        )
        l2_id = uuid.UUID(l2_res.json()["id"])
        ledger.register_learner_profile(l2_id)

        # Link 1 verified, Link 2 pending
        link1_res = admin_client.post(
            "/api/v1/admin/guardian-learner-links",
            json={
                "guardian_profile_id": str(g_id),
                "learner_profile_id": str(l1_id),
                "relationship": "parent",
                "authority_scope": "full_legal_guardian",
            },
            headers=admin_headers,
        )
        link1_id = link1_res.json()["id"]
        dec_res = admin_client.post(
            f"/api/v1/admin/guardian-learner-links/{link1_id}/decisions",
            json={
                "decision": "verified",
                "verification_method": "birth_cert",
                "evidence_summary": "Verified",
                "can_access_records": True,
                "can_pickup": True,
                "can_authorize_medical": False,
            },
            headers=admin_headers,
        )
        assert dec_res.status_code == 200, dec_res.text

        admin_client.post(
            "/api/v1/admin/guardian-learner-links",
            json={
                "guardian_profile_id": str(g_id),
                "learner_profile_id": str(l2_id),
                "relationship": "parent",
                "authority_scope": "full_legal_guardian",
            },
            headers=admin_headers,
        )

        # Parent signs in
        parent_headers = _sign_in_session(parent_client, email=parent_email)
        fam = parent_client.get("/api/v1/me/family", headers=parent_headers).json()
        assert len(fam["authorized_learners"]) == 1
        assert fam["authorized_learners"][0]["id"] == str(l1_id)

        # Per-learner isolation: parent can read l1 but not l2
        assert (
            parent_client.get(f"/api/v1/me/learners/{l1_id}", headers=parent_headers).status_code
            == 200
        )
        assert (
            parent_client.get(f"/api/v1/me/learners/{l2_id}", headers=parent_headers).status_code
            == 404
        )


def test_deterministic_ordering_with_timestamp_ties(
    ledger: FixtureLedger,
    database_target: DatabaseTarget,
    api_factory: AsyncConnectionFactory,
    portal_factory: AsyncConnectionFactory,
) -> None:
    """Pagination ordering is deterministic across timestamp ties via unique id tie-breaker."""
    provider = FakeIdentityProvider()
    admin_email = f"admin-ties-{uuid.uuid4().hex[:8]}@jjengacode.test"
    _, admin_supa_id = ledger.create_account(
        email=admin_email,
        status="active",
        roles=("administrator",),
    )
    provider.register_user(
        FakeProviderUser(
            supabase_user_id=admin_supa_id,
            email=admin_email,
            password="CorrectHorseBatteryStaple!99",
            mfa_enrolled=True,
            totp_factor_id="factor-admin-ties",
            valid_totp_code="654321",
        )
    )

    with _build_db_backed_app(database_target, api_factory, portal_factory, provider) as client:
        admin_headers = _sign_in_session(client, email=admin_email, verify_totp_code="654321")

        # Insert 3 guardians with identical created_at timestamp
        identical_now = datetime(2026, 3, 1, 10, 0, 0, tzinfo=UTC)
        for i in range(3):
            with ledger.connect() as conn:
                res = conn.execute(
                    "INSERT INTO lms.guardian_profiles ("
                    "first_name, last_name, email, preferred_contact_channel, "
                    "identity_verified, created_at, updated_at"
                    ") VALUES (%s, %s, %s, 'email', false, %s, %s) RETURNING id",
                    (
                        f"Tie{i}",
                        "Guardian",
                        f"tie{i}-{uuid.uuid4().hex[:6]}@example.test",
                        identical_now,
                        identical_now,
                    ),
                )
                g_id = res.fetchone()["id"]
                ledger.register_guardian_profile(g_id)

        # Page 1 (limit 2) and Page 2 (limit 2)
        p1 = client.get(
            "/api/v1/admin/guardians",
            params={"search": "Tie", "page": 1, "page_size": 2},
            headers=admin_headers,
        ).json()
        p2 = client.get(
            "/api/v1/admin/guardians",
            params={"search": "Tie", "page": 2, "page_size": 2},
            headers=admin_headers,
        ).json()

        assert len(p1["items"]) == 2
        assert len(p2["items"]) >= 1
        page1_ids = {item["id"] for item in p1["items"]}
        page2_ids = {item["id"] for item in p2["items"]}
        assert page1_ids.isdisjoint(page2_ids)


def test_program_scoped_administrator_rejected_on_global_admin_endpoints(
    ledger: FixtureLedger,
    database_target: DatabaseTarget,
    api_factory: AsyncConnectionFactory,
    portal_factory: AsyncConnectionFactory,
) -> None:
    """Program-scoped administrators (program_id IS NOT NULL) are rejected
    on global admin routes."""
    provider = FakeIdentityProvider()
    program_id = ledger.create_program("scoped-prog", "open")

    scoped_admin_email = f"scoped-admin-{uuid.uuid4().hex[:8]}@jjengacode.test"
    acct_id, supa_id = ledger.create_account(
        email=scoped_admin_email,
        status="active",
        roles=(),  # will assign program-scoped role directly in DB
    )
    with ledger.connect() as conn:
        conn.execute(
            "INSERT INTO lms.account_role_assignments (account_id, role, program_id) "
            "VALUES (%s, 'administrator', %s)",
            (acct_id, program_id),
        )

    provider.register_user(
        FakeProviderUser(
            supabase_user_id=supa_id,
            email=scoped_admin_email,
            password="CorrectHorseBatteryStaple!99",
            mfa_enrolled=True,
            totp_factor_id="factor-scoped-admin",
            valid_totp_code="654321",
        )
    )

    with _build_db_backed_app(database_target, api_factory, portal_factory, provider) as client:
        scoped_headers = _sign_in_session(
            client, email=scoped_admin_email, verify_totp_code="654321"
        )

        # Global admin endpoints must reject program-scoped admin with 403 Forbidden
        assert client.get("/api/v1/admin/guardians", headers=scoped_headers).status_code == 403
        assert (
            client.post(
                "/api/v1/admin/guardians",
                json={
                    "first_name": "Test",
                    "last_name": "Admin",
                    "email": "test@test.local",
                    "preferred_contact_channel": "email",
                },
                headers=scoped_headers,
            ).status_code
            == 403
        )
        assert client.get("/api/v1/admin/learners", headers=scoped_headers).status_code == 403
        assert (
            client.post(
                "/api/v1/admin/guardian-learner-links",
                json={
                    "guardian_profile_id": str(uuid.uuid4()),
                    "learner_profile_id": str(uuid.uuid4()),
                    "relationship": "parent",
                    "authority_scope": "full_legal_guardian",
                },
                headers=scoped_headers,
            ).status_code
            == 403
        )


def test_admin_portal_inbox_catalogue_and_overview_reads(
    database_target: DatabaseTarget,
    ledger: FixtureLedger,
    api_factory: AsyncConnectionFactory,
    portal_factory: AsyncConnectionFactory,
) -> None:
    """Verifies administrative overview metrics, application inbox, program catalogue,

    and compliance audit reads for both global and program-scoped administrators.
    """
    provider = FakeIdentityProvider()

    # 1. Global administrator
    admin_email = f"global-admin-reads-{uuid.uuid4().hex[:8]}@jjengacode.test"
    _, admin_supa_id = ledger.create_account(
        email=admin_email,
        status="active",
        roles=("administrator",),
    )
    provider.register_user(
        FakeProviderUser(
            supabase_user_id=admin_supa_id,
            email=admin_email,
            password="CorrectHorseBatteryStaple!99",
            mfa_enrolled=True,
            totp_factor_id="factor-global-admin-reads",
            valid_totp_code="123456",
        )
    )

    # 2. Programs
    prog1_id = ledger.create_program("read-prog-1", "open")
    prog2_id = ledger.create_program("read-prog-2", "open")

    # 3. Applications
    app1_ref = f"APP-READ1-{uuid.uuid4().hex[:6].upper()}"
    app1_id = ledger.create_application(prog1_id, reference=app1_ref)
    app2_ref = f"APP-READ2-{uuid.uuid4().hex[:6].upper()}"
    app2_id = ledger.create_application(prog2_id, reference=app2_ref)

    # 4. Program-scoped admin (scoped to prog1_id only)
    scoped_email = f"scoped-admin-reads-{uuid.uuid4().hex[:8]}@jjengacode.test"
    scoped_acct_id, scoped_supa_id = ledger.create_account(
        email=scoped_email,
        status="active",
        roles=(),
    )
    with ledger.connect() as conn:
        conn.execute(
            "INSERT INTO lms.account_role_assignments (account_id, role, program_id) "
            "VALUES (%s, 'administrator', %s)",
            (scoped_acct_id, prog1_id),
        )
    provider.register_user(
        FakeProviderUser(
            supabase_user_id=scoped_supa_id,
            email=scoped_email,
            password="CorrectHorseBatteryStaple!99",
            mfa_enrolled=True,
            totp_factor_id="factor-scoped-admin-reads",
            valid_totp_code="654321",
        )
    )

    with _build_db_backed_app(
        database_target, api_factory, portal_factory, provider
    ) as client:
        # Sign in global admin
        admin_headers = _sign_in_session(client, email=admin_email, verify_totp_code="123456")

        # GET /api/v1/admin/overview
        overview_res = client.get("/api/v1/admin/overview", headers=admin_headers)
        assert overview_res.status_code == 200
        overview = overview_res.json()
        assert overview["applications_count"] >= 2
        assert "recent_applications" in overview
        assert any(a["id"] == str(app1_id) for a in overview["recent_applications"])

        # GET /api/v1/admin/applications
        apps_res = client.get("/api/v1/admin/applications", headers=admin_headers)
        assert apps_res.status_code == 200
        apps_data = apps_res.json()
        assert apps_data["total"] >= 2
        app_ids = [a["id"] for a in apps_data["items"]]
        assert str(app1_id) in app_ids
        assert str(app2_id) in app_ids

        # Search filter on applications
        search_res = client.get(
            "/api/v1/admin/applications",
            params={"search": app1_ref},
            headers=admin_headers,
        )
        assert search_res.status_code == 200
        search_data = search_res.json()
        assert search_data["total"] >= 1
        assert search_data["items"][0]["reference"] == app1_ref

        # GET /api/v1/admin/applications/{app1_id}
        detail_res = client.get(f"/api/v1/admin/applications/{app1_id}", headers=admin_headers)
        assert detail_res.status_code == 200
        detail = detail_res.json()
        assert detail["id"] == str(app1_id)
        assert detail["reference"] == app1_ref

        # GET /api/v1/admin/programs
        programs_res = client.get("/api/v1/admin/programs", headers=admin_headers)
        assert programs_res.status_code == 200
        programs_data = programs_res.json()
        assert programs_data["total"] >= 2
        prog_ids = [p["id"] for p in programs_data["items"]]
        assert str(prog1_id) in prog_ids
        assert str(prog2_id) in prog_ids

        # GET /api/v1/admin/accounts
        accounts_res = client.get("/api/v1/admin/accounts", headers=admin_headers)
        assert accounts_res.status_code == 200
        accounts_data = accounts_res.json()
        assert accounts_data["total"] >= 1

        # GET /api/v1/admin/consents
        consents_res = client.get("/api/v1/admin/consents", headers=admin_headers)
        assert consents_res.status_code == 200

        # GET /api/v1/admin/document-acceptances
        docs_res = client.get("/api/v1/admin/document-acceptances", headers=admin_headers)
        assert docs_res.status_code == 200

        # Sign in scoped admin
        scoped_headers = _sign_in_session(client, email=scoped_email, verify_totp_code="654321")

        # Scoped admin GET /api/v1/admin/programs should only see prog1_id
        scoped_progs = client.get("/api/v1/admin/programs", headers=scoped_headers).json()
        scoped_pids = [p["id"] for p in scoped_progs["items"]]
        assert str(prog1_id) in scoped_pids
        assert str(prog2_id) not in scoped_pids

        # Scoped admin GET /api/v1/admin/applications is forbidden (requires global admin:applications:match)
        assert client.get("/api/v1/admin/applications", headers=scoped_headers).status_code == 403

