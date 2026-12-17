"""Shared helpers for database-backed administrator portal tests.

Builds the real FastAPI app on the isolated test database, signs in an administrator through the
fake identity provider (password + TOTP, AAL2) and prepares admitted applications.
"""

from __future__ import annotations

import uuid

from fastapi.testclient import TestClient

from app.bootstrap import create_app
from app.config import Settings
from app.infrastructure.database.connection import AsyncConnectionFactory
from app.modules.activities.infrastructure.postgres import PostgresActivityRepository
from app.modules.assessments.infrastructure.postgres import PostgresObservationRepository
from app.modules.attendance.infrastructure.postgres import PostgresAttendanceRepository
from app.modules.guidance.infrastructure.postgres import PostgresReflectionRepository
from app.modules.identity.infrastructure.in_memory import (
    FakeIdentityProvider,
    FakeProviderUser,
    ReversibleTestCipher,
)
from app.modules.identity.infrastructure.postgres import (
    PostgresAuthRateLimiter,
    PostgresIdentityRepository,
)
from app.modules.live_classes.infrastructure.postgres import PostgresLiveClassRepository
from app.modules.notifications.infrastructure.postgres import PostgresNotificationRepository
from app.modules.people.infrastructure.parent_postgres import PostgresParentPortalRepository
from app.modules.people.infrastructure.postgres import (
    PostgresFamilyPortalRepository,
    PostgresPublicLegalDocumentRepository,
)
from app.modules.programs.infrastructure.enrolment_postgres import (
    PostgresClassEnrolmentRepository,
)
from app.modules.programs.infrastructure.postgres import (
    PostgresApplicationRepository,
    PostgresProgramRepository,
)
from app.modules.reports.infrastructure.postgres import PostgresReportRepository
from app.modules.skills.infrastructure.postgres import PostgresSkillRepository
from app.modules.submissions.infrastructure.postgres import PostgresSubmissionRepository

from .fixture_ledger import FixtureLedger

ORIGIN = "http://localhost:3000"
PASSWORD = "CorrectHorseBatteryStaple!99"


def build_admin_app(
    api_factory: AsyncConnectionFactory,
    portal_factory: AsyncConnectionFactory,
    provider: FakeIdentityProvider,
    *,
    email_webhook_secret: str | None = None,
) -> TestClient:
    # These workflow suites sign in many times within a minute; the sign-in rate limit itself is
    # covered by the identity tests, so it is raised here to keep suites independent of timing.
    settings = Settings(
        _env_file=None,
        environment="test",
        public_app_url=ORIGIN,
        cors_origins=[ORIGIN],
        auth_rate_limit=10_000,
        email_provider="none",
        email_webhook_secret=email_webhook_secret,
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
        class_enrolment_repository=PostgresClassEnrolmentRepository(portal_factory),
        attendance_repository=PostgresAttendanceRepository(portal_factory),
        observation_repository=PostgresObservationRepository(portal_factory),
        reflection_repository=PostgresReflectionRepository(portal_factory),
        report_repository=PostgresReportRepository(portal_factory),
        activity_repository=PostgresActivityRepository(portal_factory),
        submission_repository=PostgresSubmissionRepository(portal_factory),
        live_class_repository=PostgresLiveClassRepository(portal_factory),
        parent_portal_repository=PostgresParentPortalRepository(portal_factory, api_factory),
        notification_repository=PostgresNotificationRepository(portal_factory),
        skill_repository=PostgresSkillRepository(portal_factory),
    )
    return TestClient(app)


def register_admin(ledger: FixtureLedger, provider: FakeIdentityProvider, code: str) -> str:
    email = f"admin-classes-{uuid.uuid4().hex[:8]}@jjengacode.test"
    _, supa_id = ledger.create_account(email=email, status="active", roles=("administrator",))
    provider.register_user(
        FakeProviderUser(
            supabase_user_id=supa_id,
            email=email,
            password=PASSWORD,
            mfa_enrolled=True,
            totp_factor_id=f"factor-{code}",
            valid_totp_code=code,
        )
    )
    return email


def sign_in_admin(client: TestClient, email: str, code: str) -> dict[str, str]:
    csrf = client.get("/api/v1/auth/csrf").json()["csrf_token"]
    res = client.post(
        "/api/v1/auth/sign-in",
        json={"email": email, "password": PASSWORD},
        headers={"Origin": ORIGIN, "X-CSRF-Token": csrf},
    )
    assert res.status_code == 200, res.text
    csrf = res.json()["csrf_token"]
    enrol = client.post(
        "/api/v1/auth/mfa/totp/enrol",
        json={"friendly_name": "Admin Authenticator"},
        headers={"Origin": ORIGIN, "X-CSRF-Token": csrf},
    )
    assert enrol.status_code == 200, enrol.text
    verify = client.post(
        "/api/v1/auth/mfa/totp/verify",
        json={"factor_id": enrol.json()["factor_id"], "code": code},
        headers={"Origin": ORIGIN, "X-CSRF-Token": csrf},
    )
    assert verify.status_code == 200, verify.text
    return {"Origin": ORIGIN, "X-CSRF-Token": verify.json()["csrf_token"]}


def admitted_application(
    client: TestClient,
    ledger: FixtureLedger,
    headers: dict[str, str],
    prog_slug: str,
    first_name: str,
    *,
    approve: bool = True,
) -> uuid.UUID:
    """Submit, match to new profiles and (optionally) approve an application."""
    res = client.post(
        f"/api/v1/programs/{prog_slug}/applications",
        json={
            "idempotency_key": str(uuid.uuid4()),
            "guardian_name": f"Parent of {first_name}",
            "guardian_email": f"{first_name.lower()}-parent@example.test",
            "guardian_relationship": "parent",
            "learner_name": f"{first_name} Wanjiru",
            "learner_age_years": 10,
            "declaration_accepted": True,
            "declaration_version": 1,
        },
    )
    assert res.status_code == 201, res.text
    app_id = uuid.UUID(res.json()["id"])

    g = client.post(
        "/api/v1/admin/guardians",
        json={
            "first_name": "Parent",
            "last_name": first_name,
            "email": f"{first_name.lower()}-parent@example.test",
            "preferred_contact_channel": "email",
        },
        headers=headers,
    )
    assert g.status_code == 201, g.text
    g_id = uuid.UUID(g.json()["id"])
    ledger.register_guardian_profile(g_id)
    learner = client.post(
        "/api/v1/admin/learners",
        json={"first_name": first_name, "last_name": "Wanjiru", "date_of_birth": "2016-03-03"},
        headers=headers,
    )
    assert learner.status_code == 201, learner.text
    l_id = uuid.UUID(learner.json()["id"])
    ledger.register_learner_profile(l_id)
    link = client.post(
        "/api/v1/admin/guardian-learner-links",
        json={
            "guardian_profile_id": str(g_id),
            "learner_profile_id": str(l_id),
            "relationship": "parent",
            "authority_scope": "full_legal_guardian",
        },
        headers=headers,
    )
    assert link.status_code in (200, 201), link.text
    match = client.post(
        f"/api/v1/admin/applications/{app_id}/profile-match",
        json={
            "guardian_profile_id": str(g_id),
            "learner_profile_id": str(l_id),
            "matching_notes": "Matched for class placement",
        },
        headers=headers,
    )
    assert match.status_code == 200, match.text
    if approve:
        decision = client.post(
            f"/api/v1/admin/applications/{app_id}/review-decision",
            json={
                "decision": "approved",
                "expected_status": "submitted",
                "decision_notes": "Approved for placement",
            },
            headers=headers,
        )
        assert decision.status_code == 200, decision.text
    return app_id


def register_teacher(
    ledger: FixtureLedger, provider: FakeIdentityProvider
) -> tuple[uuid.UUID, str]:
    """Create an active teacher account (no MFA required for teachers) and return (id, email)."""
    email = f"teacher-{uuid.uuid4().hex[:8]}@jjengacode.test"
    account_id, supa_id = ledger.create_account(email=email, status="active", roles=("teacher",))
    provider.register_user(
        FakeProviderUser(
            supabase_user_id=supa_id,
            email=email,
            password=PASSWORD,
            mfa_enrolled=False,
            totp_factor_id=f"factor-{supa_id.hex[:8]}",
            valid_totp_code="000000",
        )
    )
    return account_id, email


def sign_in_password_only(client: TestClient, email: str) -> dict[str, str]:
    """Sign in without MFA (teachers, parents) and return Origin + CSRF headers."""
    csrf = client.get("/api/v1/auth/csrf").json()["csrf_token"]
    res = client.post(
        "/api/v1/auth/sign-in",
        json={"email": email, "password": PASSWORD},
        headers={"Origin": ORIGIN, "X-CSRF-Token": csrf},
    )
    assert res.status_code == 200, res.text
    return {"Origin": ORIGIN, "X-CSRF-Token": res.json()["csrf_token"]}
