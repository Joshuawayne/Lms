"""Build a class with a teacher, a verified family and a child with their own sign-in."""

from __future__ import annotations

import uuid
from dataclasses import dataclass
from datetime import date

from app.infrastructure.database.connection import AsyncConnectionFactory
from app.modules.identity.infrastructure.in_memory import FakeIdentityProvider

from .admin_portal import (
    ORIGIN,
    admitted_application,
    build_admin_app,
    register_admin,
    register_teacher,
    sign_in_admin,
)
from .fixture_ledger import FixtureLedger

PARENT_PASSWORD = "our family learns together"
CHILD_PIN = ["sun", "cat", "tree", "boat"]


@dataclass(frozen=True)
class LearnerWorld:
    admin_email: str
    admin_code: str
    teacher_email: str
    parent_email: str
    username: str
    child_secret: str
    class_id: str
    enrolment_id: str
    learner_id: str
    first_name: str


def csrf_headers(client) -> dict[str, str]:  # type: ignore[no-untyped-def]
    return {"Origin": ORIGIN, "X-CSRF-Token": client.get("/api/v1/auth/csrf").json()["csrf_token"]}


def sign_in(client, identifier: str, secret: str, *, shared: bool = False) -> dict[str, str]:  # type: ignore[no-untyped-def]
    res = client.post(
        "/api/v1/auth/sign-in",
        json={"email": identifier, "password": secret, "shared_device": shared},
        headers=csrf_headers(client),
    )
    assert res.status_code == 200, res.text
    return {"Origin": ORIGIN, "X-CSRF-Token": res.json()["csrf_token"]}


def build_learner_world(
    ledger: FixtureLedger,
    provider: FakeIdentityProvider,
    api_factory: AsyncConnectionFactory,
    portal_factory: AsyncConnectionFactory,
    *,
    age: int = 7,
) -> LearnerWorld:
    code = "975310"
    admin_email = register_admin(ledger, provider, code)
    lead_id, teacher_email = register_teacher(ledger, provider)
    prog_id = ledger.create_program(f"learner{uuid.uuid4().hex[:6]}", "open")
    slug = str(ledger.scalar("SELECT slug FROM lms.programs WHERE id = %s", (prog_id,)))
    first = f"Neno{uuid.uuid4().hex[:4]}"
    parent_email = f"{first.lower()}-parent@example.test"
    username = f"neno{uuid.uuid4().hex[:6]}"

    with build_admin_app(api_factory, portal_factory, provider) as admin:
        h = sign_in_admin(admin, admin_email, code)
        klass = admin.post(
            f"/api/v1/admin/programs/{prog_id}/classes",
            json={"name": "Builders", "lead_teacher_account_id": str(lead_id)},
            headers=h,
        ).json()
        app_id = admitted_application(admin, ledger, h, slug, first)
        guardian_id = ledger.scalar(
            "SELECT matched_guardian_profile_id FROM lms.enrolment_applications WHERE id = %s",
            (app_id,),
        )
        learner_id = ledger.scalar(
            "SELECT matched_learner_profile_id FROM lms.enrolment_applications WHERE id = %s",
            (app_id,),
        )
        link_id = ledger.scalar(
            "SELECT id FROM lms.guardian_learner_links WHERE guardian_profile_id = %s",
            (guardian_id,),
        )
        admin.post(
            f"/api/v1/admin/guardian-learner-links/{link_id}/decisions",
            json={
                "decision": "verified",
                "verification_method": "birth_cert",
                "evidence_summary": "Birth certificate seen at the office",
                "can_access_records": True,
                "can_pickup": True,
                "can_authorize_medical": False,
            },
            headers=h,
        )
        enrolment = admin.post(
            f"/api/v1/admin/applications/{app_id}/enrolment",
            json={"class_id": klass["id"]},
            headers=h,
        ).json()
        token = (
            admin.post(
                f"/api/v1/admin/guardians/{guardian_id}/invitation",
                json={"identity_note": "National ID seen at office", "send_email": False},
                headers=h,
            )
            .json()["invite_path"]
            .split("#", 1)[1]
        )

    today = date.today()
    with ledger.connect() as conn:
        conn.execute(
            "UPDATE lms.learner_profiles SET date_of_birth = %s WHERE id = %s",
            (date(today.year - age - 1, today.month, 1), learner_id),
        )

    with build_admin_app(api_factory, portal_factory, provider) as public:
        res = public.post(
            "/api/v1/invitations/accept",
            json={
                "token": token,
                "email": parent_email,
                "display_name": "Parent",
                "password": PARENT_PASSWORD,
            },
            headers=csrf_headers(public),
        )
        assert res.status_code == 201, res.text
        ledger.register_supabase_user(provider.users_by_email[parent_email].supabase_user_id)

    with build_admin_app(api_factory, portal_factory, provider) as parent:
        ph = sign_in(parent, parent_email, PARENT_PASSWORD)
        body = (
            {"username": username, "pictures": CHILD_PIN}
            if age <= 8
            else {"username": username, "password": "rainbow-river-42"}
        )
        res = parent.post(f"/api/v1/parent/children/{learner_id}/sign-in", json=body, headers=ph)
        assert res.status_code == 201, res.text
    child_user = next(u for e, u in provider.users_by_email.items() if e.startswith(f"{username}@"))
    ledger.register_supabase_user(child_user.supabase_user_id)

    return LearnerWorld(
        admin_email=admin_email,
        admin_code=code,
        teacher_email=teacher_email,
        parent_email=parent_email,
        username=username,
        child_secret=("pp:" + "-".join(CHILD_PIN)) if age <= 8 else "rainbow-river-42",
        class_id=klass["id"],
        enrolment_id=enrolment["id"],
        learner_id=str(learner_id),
        first_name=first,
    )
