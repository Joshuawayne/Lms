"""Native PostgreSQL tests for family foundation, guardian authority, and consent architecture.

Evidence class: NATIVE DATABASE. Runs against the isolated ``lms_test`` database
through independent connections with ``SET ROLE lms_portal`` and ``SET ROLE lms_api``.
Covers:
  * Multiple children per guardian and multiple guardians per learner
  * Duplicate relationship prevention and 1:1 learner account mapping
  * Cross-family access denial and link-level authority enforcement
  * Pending / revoked authority blocking learner record access
  * Denial of public-role (lms_api) access to personal records
  * Pre-account consent evidence preservation and admissions linking
  * Permanent document immutability and two-step unpublish/retirement protection
  * Consent purpose semantic freezing
  * Session-bound private access fail-closed validation and AAL2 admin enforcement
  * Purpose and wording binding on consent records
  * Guardian link audit trail enforcement
  * Consent withdrawal without mandatory reason, tamper protection, and renewed permission
  * Safe application-to-profile linking and admission independence
  * Historical accepted document version retrieval under portal RLS
  * Controlled account attachment to guardian and learner profiles
  * Adult learner transition and unknown-age authority evidence checks
  * Trigger function execution restrictions
"""

from __future__ import annotations

import asyncio
import hashlib
import uuid
from typing import Any

import psycopg
import pytest
from psycopg.errors import CheckViolation, InsufficientPrivilege, NotNullViolation, UniqueViolation
from support.fixture_ledger import FixtureLedger

from app.infrastructure.database.connection import AsyncConnectionFactory

INSUFFICIENT_PRIVILEGE = "42501"
UNIQUE_VIOLATION = "23505"
CHECK_VIOLATION = "23514"


async def _expect_error(
    conn: psycopg.AsyncConnection[Any],
    statement: str,
    params: tuple[object, ...] = (),
    *,
    sqlstate: str,
) -> None:
    """Execute ``statement`` and assert it fails with the expected PostgreSQL SQLSTATE."""
    with pytest.raises(psycopg.Error) as caught:
        await conn.execute(statement, params)  # type: ignore[arg-type]
    assert caught.value.sqlstate == sqlstate


async def _set_portal_context(
    conn: psycopg.AsyncConnection[Any],
    *,
    account_id: uuid.UUID,
    supabase_user_id: uuid.UUID,
    token_hash: str,
) -> None:
    """Populate transaction-local session GUCs expected by portal RLS helpers."""
    await conn.execute(
        "SELECT set_config('lms.account_id', %s, true), "
        "set_config('lms.supabase_user_id', %s, true), "
        "set_config('lms.session_token_hash', %s, true)",
        (str(account_id), str(supabase_user_id), token_hash),
    )


@pytest.mark.anyio
async def test_lms_api_role_is_completely_isolated_from_family_and_consent_records(
    ledger: FixtureLedger,
    api_factory: AsyncConnectionFactory,
) -> None:
    """Public runtime role ``lms_api`` cannot read or write any family or consent records."""
    g_id = ledger.create_guardian_profile()
    l_id = ledger.create_learner_profile()
    ledger.create_guardian_learner_link(
        guardian_profile_id=g_id,
        learner_profile_id=l_id,
        status="verified",
    )

    async with api_factory() as conn:
        for statement in (
            "SELECT id FROM lms.guardian_profiles",
            "SELECT id FROM lms.learner_profiles",
            "SELECT id FROM lms.guardian_learner_links",
            "SELECT id FROM lms.guardian_authority_checks",
            "SELECT id FROM lms.document_acceptances",
            "SELECT id FROM lms.guardian_consents",
            "SELECT id FROM lms.consent_events",
        ):
            await _expect_error(conn, statement, sqlstate=INSUFFICIENT_PRIVILEGE)

        # Public role can only read active published document versions, not unpublished drafts
        cur = await conn.execute(
            "SELECT count(*) FROM lms.legal_document_versions WHERE is_active = false"
        )
        draft_count = (await cur.fetchone())[0]  # type: ignore[index]
        assert draft_count == 0

        # Public role cannot read new admissions-linking columns on enrolment_applications
        for col in (
            "matched_guardian_profile_id",
            "matched_learner_profile_id",
            "admitted_at",
            "admitted_by_account_id",
        ):
            await _expect_error(
                conn,
                f"SELECT {col} FROM lms.enrolment_applications",
                sqlstate=INSUFFICIENT_PRIVILEGE,
            )

        # Public application submission and request-key receipt isolation remain intact
        prog_id = ledger.create_program("api-isolation-receipt", state="open")
        req_key = uuid.uuid4()
        other_key = uuid.uuid4()
        app_ref = f"APP-TEST-{ledger._run[:6]}"

        async with conn.transaction():
            await conn.execute("SELECT set_config('lms.request_key', %s, true)", (str(req_key),))
            cur = await conn.execute(
                """
                INSERT INTO lms.enrolment_applications (
                    idempotency_key, request_fingerprint, program_id, guardian_name,
                    guardian_email, guardian_relationship, learner_name, learner_age_years,
                    declaration_version, reference
                ) VALUES (
                    %s, %s, %s, 'Public Guardian', 'public@example.test', 'parent',
                    'Public Learner', 11, 1, %s
                ) RETURNING id, reference
                """,
                (req_key, "d" * 64, prog_id, app_ref),
            )
            submitted = await cur.fetchone()
            assert submitted is not None
            assert submitted[1] == app_ref

        async with conn.transaction():
            await conn.execute("SELECT set_config('lms.request_key', %s, true)", (str(other_key),))
            cur = await conn.execute(
                "SELECT id FROM lms.enrolment_applications WHERE id = %s",
                (submitted[0],),
            )
            assert await cur.fetchall() == []


@pytest.mark.anyio
async def test_multiple_children_and_multiple_guardians_with_individual_authority(
    ledger: FixtureLedger,
    portal_factory: AsyncConnectionFactory,
) -> None:
    """A guardian can have multiple children, a learner can have multiple guardians,

    and each link holds its own authority scope and verification status under portal RLS.
    """
    acc1, supa1 = ledger.create_account(status="active", roles=("parent",))
    tok1 = ledger.create_session(account_id=acc1, supabase_user_id=supa1)
    acc2, supa2 = ledger.create_account(status="active", roles=("parent",))
    tok2 = ledger.create_session(account_id=acc2, supabase_user_id=supa2)

    g1 = ledger.create_guardian_profile(
        account_id=acc1, first_name="Alice", email="alice@example.com"
    )
    g2 = ledger.create_guardian_profile(account_id=acc2, first_name="Bob", email="bob@example.com")

    l1 = ledger.create_learner_profile(first_name="Charlie")
    l2 = ledger.create_learner_profile(first_name="Diana")

    ledger.create_guardian_learner_link(
        guardian_profile_id=g1,
        learner_profile_id=l1,
        relationship="parent",
        status="verified",
        authority_scope="full_legal_guardian",
    )
    ledger.create_guardian_learner_link(
        guardian_profile_id=g1,
        learner_profile_id=l2,
        relationship="parent",
        status="verified",
        authority_scope="full_legal_guardian",
    )
    ledger.create_guardian_learner_link(
        guardian_profile_id=g2,
        learner_profile_id=l1,
        relationship="guardian",
        status="pending_verification",
        authority_scope="emergency_only",
        can_access_records=False,
    )

    async with portal_factory() as conn, conn.transaction():
        await _set_portal_context(conn, account_id=acc1, supabase_user_id=supa1, token_hash=tok1)
        cur = await conn.execute(
            "SELECT id FROM lms.learner_profiles WHERE id = ANY(%s) ORDER BY first_name",
            ([l1, l2],),
        )
        assert [r[0] for r in await cur.fetchall()] == [l1, l2]

    async with portal_factory() as conn, conn.transaction():
        await _set_portal_context(conn, account_id=acc2, supabase_user_id=supa2, token_hash=tok2)
        cur = await conn.execute(
            "SELECT id FROM lms.learner_profiles WHERE id = ANY(%s)",
            ([l1, l2],),
        )
        assert await cur.fetchall() == []


@pytest.mark.anyio
async def test_duplicate_relationships_and_invalid_account_references_rejected(
    ledger: FixtureLedger,
    portal_factory: AsyncConnectionFactory,
) -> None:
    """Duplicate relationships between same guardian/learner are rejected, and learner

    profiles enforce 1:1 account mapping.
    """
    admin_acc, admin_supa = ledger.create_account(status="active", roles=("administrator",))
    admin_tok = ledger.create_session(account_id=admin_acc, supabase_user_id=admin_supa, aal="aal2")

    g_acc, _ = ledger.create_account(status="active", roles=("parent",))
    g1 = ledger.create_guardian_profile(account_id=g_acc)
    l1 = ledger.create_learner_profile()
    ledger.create_guardian_learner_link(guardian_profile_id=g1, learner_profile_id=l1)

    account_id, _ = ledger.create_account(status="active", roles=("learner",))
    ledger.create_learner_profile(first_name="Learner1", account_id=account_id)

    async with portal_factory() as conn:
        async with conn.transaction():
            await _set_portal_context(
                conn, account_id=admin_acc, supabase_user_id=admin_supa, token_hash=admin_tok
            )
            with pytest.raises(UniqueViolation):
                await conn.execute(
                    """
                    INSERT INTO lms.guardian_learner_links (
                        guardian_profile_id, learner_profile_id, relationship,
                        status, can_access_records
                    ) VALUES (%s, %s, 'parent', 'pending_verification', false)
                    """,
                    (g1, l1),
                )

        async with conn.transaction():
            await _set_portal_context(
                conn, account_id=admin_acc, supabase_user_id=admin_supa, token_hash=admin_tok
            )
            with pytest.raises(UniqueViolation):
                await conn.execute(
                    """
                    INSERT INTO lms.learner_profiles (
                        account_id, first_name, last_name
                    ) VALUES (%s, 'Learner2', 'Duplicate')
                    """,
                    (account_id,),
                )

        async with conn.transaction():
            await _set_portal_context(
                conn, account_id=admin_acc, supabase_user_id=admin_supa, token_hash=admin_tok
            )
            with pytest.raises(UniqueViolation):
                await conn.execute(
                    """
                    INSERT INTO lms.guardian_profiles (
                        account_id, first_name, last_name, email
                    ) VALUES (%s, 'Guardian2', 'Duplicate', 'dup-guardian@example.com')
                    """,
                    (g_acc,),
                )


@pytest.mark.anyio
async def test_cross_family_access_denial_under_portal_rls(
    ledger: FixtureLedger,
    portal_factory: AsyncConnectionFactory,
) -> None:
    """Guardian A cannot read Guardian B's profile or Learner B's records."""
    acc_a, supa_a = ledger.create_account(status="active", roles=("parent",))
    acc_b, supa_b = ledger.create_account(status="active", roles=("parent",))
    tok_a = ledger.create_session(account_id=acc_a, supabase_user_id=supa_a)
    ledger.create_session(account_id=acc_b, supabase_user_id=supa_b)

    g_a = ledger.create_guardian_profile(account_id=acc_a, first_name="ParentA")
    g_b = ledger.create_guardian_profile(account_id=acc_b, first_name="ParentB")

    l_a = ledger.create_learner_profile(first_name="ChildA")
    l_b = ledger.create_learner_profile(first_name="ChildB")

    ledger.create_guardian_learner_link(
        guardian_profile_id=g_a, learner_profile_id=l_a, status="verified"
    )
    ledger.create_guardian_learner_link(
        guardian_profile_id=g_b, learner_profile_id=l_b, status="verified"
    )

    async with portal_factory() as conn, conn.transaction():
        await _set_portal_context(conn, account_id=acc_a, supabase_user_id=supa_a, token_hash=tok_a)

        cur = await conn.execute(
            "SELECT id FROM lms.guardian_profiles WHERE id = ANY(%s)", ([g_a, g_b],)
        )
        assert [r[0] for r in await cur.fetchall()] == [g_a]

        cur = await conn.execute(
            "SELECT id FROM lms.learner_profiles WHERE id = ANY(%s)", ([l_a, l_b],)
        )
        assert [r[0] for r in await cur.fetchall()] == [l_a]

        cur = await conn.execute(
            "SELECT guardian_profile_id FROM lms.guardian_learner_links "
            "WHERE guardian_profile_id = ANY(%s)",
            ([g_a, g_b],),
        )
        assert [r[0] for r in await cur.fetchall()] == [g_a]


@pytest.mark.anyio
async def test_pending_or_revoked_authority_blocks_learner_record_access(
    ledger: FixtureLedger,
    portal_factory: AsyncConnectionFactory,
) -> None:
    """A guardian with a pending or revoked relationship cannot view learner records."""
    acc, supa = ledger.create_account(status="active", roles=("parent",))
    tok = ledger.create_session(account_id=acc, supabase_user_id=supa)
    g = ledger.create_guardian_profile(account_id=acc)

    l_pending = ledger.create_learner_profile(first_name="PendingChild")
    l_revoked = ledger.create_learner_profile(first_name="RevokedChild")
    l_verified = ledger.create_learner_profile(first_name="VerifiedChild")

    ledger.create_guardian_learner_link(
        guardian_profile_id=g,
        learner_profile_id=l_pending,
        status="pending_verification",
        can_access_records=False,
    )
    with ledger.connect() as conn:
        rev_row = conn.execute(
            """
            INSERT INTO lms.guardian_learner_links (
                guardian_profile_id, learner_profile_id, relationship,
                authority_scope, status, can_access_records,
                revoked_at, revoked_by_account_id
            ) VALUES (%s, %s, 'parent', 'full_legal_guardian', 'revoked', false, now(), %s)
            RETURNING id
            """,
            (g, l_revoked, acc),
        ).fetchone()
        assert rev_row is not None
        ledger._guardian_learner_link_ids.append(rev_row["id"])

    ledger.create_guardian_learner_link(
        guardian_profile_id=g, learner_profile_id=l_verified, status="verified"
    )

    async with portal_factory() as conn, conn.transaction():
        await _set_portal_context(conn, account_id=acc, supabase_user_id=supa, token_hash=tok)

        cur = await conn.execute(
            "SELECT id FROM lms.learner_profiles WHERE id = ANY(%s) ORDER BY id",
            ([l_pending, l_revoked, l_verified],),
        )
        visible_learners = [r[0] for r in await cur.fetchall()]
        assert visible_learners == [l_verified]


@pytest.mark.anyio
async def test_pre_account_consent_evidence_and_admissions_linking(
    ledger: FixtureLedger,
    api_factory: AsyncConnectionFactory,
    portal_factory: AsyncConnectionFactory,
) -> None:
    """Pre-account consent evidence is scoped to request_key under lms_api, and admissions

    linking via lms_portal attaches permanent profiles without stamping admitted_at.
    """
    program_id = ledger.create_program("admissions-test", state="open")
    app_id = ledger.create_application(program_id=program_id, reference=f"APP-TEST-{ledger._run}")

    with ledger.connect() as conn:
        app_row = conn.execute(
            "SELECT idempotency_key FROM lms.enrolment_applications WHERE id = %s",
            (app_id,),
        ).fetchone()
        assert app_row is not None
        req_key: uuid.UUID = app_row["idempotency_key"]

        doc_v1 = conn.execute(
            """
            SELECT v.id, p.id AS purpose_id
            FROM lms.legal_document_versions v
            JOIN lms.legal_documents d ON d.id = v.document_id
            JOIN lms.consent_purposes p ON p.document_id = d.id AND p.code = 'app_processing'
            WHERE d.slug = 'learner-enrolment-declaration' AND v.version_number = 1
            """
        ).fetchone()
        assert doc_v1 is not None
        v1_id: uuid.UUID = doc_v1["id"]
        purpose_id: uuid.UUID = doc_v1["purpose_id"]

    # 1. Anonymous lms_api role without matching request_key cannot insert acceptance
    async with api_factory() as conn, conn.transaction():
        await conn.execute("SELECT set_config('lms.request_key', %s, true)", (str(uuid.uuid4()),))
        await _expect_error(
            conn,
            """
            INSERT INTO lms.document_acceptances (
                document_version_id, application_id, signer_name, signer_email
            ) VALUES (%s, %s, 'Submitted Guardian Name', 'sub@example.com')
            """,
            (v1_id, app_id),
            sqlstate=INSUFFICIENT_PRIVILEGE,
        )

    # 1b. Restricted role lms_api INSERT omitting status is rejected with zero persisted rows
    async with api_factory() as conn, conn.transaction():
        await conn.execute("SELECT set_config('lms.request_key', %s, true)", (str(req_key),))
        with pytest.raises(NotNullViolation):
            await conn.execute(
                """
                INSERT INTO lms.guardian_consents (
                    purpose_id, document_version_id, application_id,
                    signer_name, signer_email
                ) VALUES (%s, %s, %s, 'Submitted Guardian Name', 'sub@example.com')
                """,
                (purpose_id, v1_id, app_id),
            )

    with ledger.connect() as conn:
        assert (
            conn.execute(
                "SELECT count(*) AS cnt FROM lms.guardian_consents WHERE application_id = %s",
                (app_id,),
            ).fetchone()["cnt"]  # type: ignore[index]
            == 0
        )
        assert (
            conn.execute(
                """
                SELECT count(*) AS cnt
                FROM lms.consent_events ce
                JOIN lms.guardian_consents gc ON gc.id = ce.consent_id
                WHERE gc.application_id = %s
                """,
                (app_id,),
            ).fetchone()["cnt"]  # type: ignore[index]
            == 0
        )

    # 2. Anonymous lms_api role WITH matching request_key records acceptance and consent
    async with api_factory() as conn, conn.transaction():
        await conn.execute("SELECT set_config('lms.request_key', %s, true)", (str(req_key),))
        await conn.execute(
            """
            INSERT INTO lms.document_acceptances (
                document_version_id, application_id, signer_name, signer_email
            ) VALUES (%s, %s, 'Submitted Guardian Name', 'sub@example.com')
            """,
            (v1_id, app_id),
        )
        await conn.execute(
            """
            INSERT INTO lms.guardian_consents (
                purpose_id, document_version_id, application_id, status,
                signer_name, signer_email
            ) VALUES (%s, %s, %s, 'granted', 'Submitted Guardian Name', 'sub@example.com')
            """,
            (purpose_id, v1_id, app_id),
        )

    # 3. Verified AAL2 administrator links application to permanent profiles via lms_portal
    admin_acc, admin_supa = ledger.create_account(status="active", roles=("administrator",))
    admin_tok = ledger.create_session(account_id=admin_acc, supabase_user_id=admin_supa, aal="aal2")

    g_id = ledger.create_guardian_profile(first_name="Submitted", last_name="Guardian")
    l_id = ledger.create_learner_profile(first_name="Submitted", last_name="Learner")
    ledger.create_guardian_learner_link(
        guardian_profile_id=g_id,
        learner_profile_id=l_id,
        relationship="parent",
        status="verified",
        verified_by_account_id=admin_acc,
    )

    async with portal_factory() as conn, conn.transaction():
        await _set_portal_context(
            conn, account_id=admin_acc, supabase_user_id=admin_supa, token_hash=admin_tok
        )
        await conn.execute(
            "SELECT lms.link_application_to_profiles(%s, %s, %s, %s)",
            (app_id, g_id, l_id, "Verified matching identity documents at desk."),
        )

    with ledger.connect() as conn:
        app = conn.execute(
            """
            SELECT guardian_name, learner_name, declaration_version,
                   matched_guardian_profile_id, matched_learner_profile_id,
                   admitted_at
            FROM lms.enrolment_applications WHERE id = %s
            """,
            (app_id,),
        ).fetchone()
        assert app is not None
        assert app["matched_guardian_profile_id"] == g_id
        assert app["matched_learner_profile_id"] == l_id
        assert app["declaration_version"] == 1
        assert app["admitted_at"] is None

        consent_row = conn.execute(
            """
            SELECT id, guardian_profile_id, learner_profile_id
            FROM lms.guardian_consents WHERE application_id = %s
            """,
            (app_id,),
        ).fetchone()
        assert consent_row is not None
        assert consent_row["guardian_profile_id"] == g_id
        assert consent_row["learner_profile_id"] == l_id

        event_types = [
            r["event_type"]
            for r in conn.execute(
                """
                SELECT event_type
                FROM lms.consent_events
                WHERE consent_id = %s
                ORDER BY occurred_at
                """,
                (consent_row["id"],),
            ).fetchall()
        ]
        assert event_types == ["consent_granted", "profile_linked"]


@pytest.mark.anyio
async def test_document_version_immutability_and_two_step_unpublish_protection(
    ledger: FixtureLedger,
    portal_factory: AsyncConnectionFactory,
) -> None:
    """Published document versions cannot have published_at cleared, cannot be rewritten

    even after retirement, and semantic fields on consent purposes are frozen.
    """
    admin_acc, admin_supa = ledger.create_account(status="active", roles=("administrator",))
    admin_tok = ledger.create_session(account_id=admin_acc, supabase_user_id=admin_supa, aal="aal2")

    with ledger.connect() as conn:
        doc = conn.execute(
            "SELECT id FROM lms.legal_documents WHERE slug = 'learner-enrolment-declaration'"
        ).fetchone()
        assert doc is not None
        doc_id: uuid.UUID = doc["id"]

        p_row = conn.execute(
            "SELECT id FROM lms.consent_purposes WHERE code = 'photo_publication'"
        ).fetchone()
        assert p_row is not None
        purpose_id: uuid.UUID = p_row["id"]

    # Create a dedicated published version so retirement tests do not mutate seeded v1
    v_id = ledger.create_document_version(
        document_id=doc_id,
        content_text="Original published wording for immutability verification.",
        is_active=True,
        published=True,
    )
    rewritten_text = "Rewritten wording after retirement attempt."
    rewritten_sha = hashlib.sha256(rewritten_text.encode("utf-8")).hexdigest()

    async with portal_factory() as conn:
        # 1. Direct rewrite of published document version fails
        async with conn.transaction():
            await _set_portal_context(
                conn, account_id=admin_acc, supabase_user_id=admin_supa, token_hash=admin_tok
            )
            with pytest.raises(CheckViolation) as exc_info1:
                await conn.execute(
                    """
                    UPDATE lms.legal_document_versions
                    SET content_text = %s, content_sha256 = %s
                    WHERE id = %s
                    """,
                    (rewritten_text, rewritten_sha, v_id),
                )
            assert "strictly immutable" in str(exc_info1.value)

        # 2. Two-step bypass step A: clearing published_at is blocked
        async with conn.transaction():
            await _set_portal_context(
                conn, account_id=admin_acc, supabase_user_id=admin_supa, token_hash=admin_tok
            )
            with pytest.raises(CheckViolation) as exc_info2:
                await conn.execute(
                    """
                    UPDATE lms.legal_document_versions
                    SET published_at = NULL, is_active = false
                    WHERE id = %s
                    """,
                    (v_id,),
                )
            assert "published_at is permanent" in str(exc_info2.value)

        # 3. Legitimate retirement (is_active = false, keeping published_at) then rewrite attempt
        async with conn.transaction():
            await _set_portal_context(
                conn, account_id=admin_acc, supabase_user_id=admin_supa, token_hash=admin_tok
            )
            await conn.execute(
                """
                UPDATE lms.legal_document_versions
                SET is_active = false, effective_to = now()
                WHERE id = %s
                """,
                (v_id,),
            )
            with pytest.raises(CheckViolation) as exc_info3:
                await conn.execute(
                    """
                    UPDATE lms.legal_document_versions
                    SET content_text = %s, content_sha256 = %s
                    WHERE id = %s
                    """,
                    (rewritten_text, rewritten_sha, v_id),
                )
            assert "strictly immutable" in str(exc_info3.value)

        # 4. Consent purpose semantic fields cannot be changed (title or description)
        async with conn.transaction():
            await _set_portal_context(
                conn, account_id=admin_acc, supabase_user_id=admin_supa, token_hash=admin_tok
            )
            with pytest.raises(CheckViolation) as exc_info4:
                await conn.execute(
                    "UPDATE lms.consent_purposes SET description = 'Changed meaning' WHERE id = %s",
                    (purpose_id,),
                )
            assert "semantically immutable" in str(exc_info4.value)


@pytest.mark.anyio
async def test_private_access_fails_closed_without_active_session_or_account(
    ledger: FixtureLedger,
    portal_factory: AsyncConnectionFactory,
) -> None:
    """Portal RLS requires both an active account and a valid active application session."""
    acc_id, supa_id = ledger.create_account(status="active", roles=("parent",))
    g_id = ledger.create_guardian_profile(account_id=acc_id)
    other_acc_id, _ = ledger.create_account(status="active", roles=("parent",))
    other_g_id = ledger.create_guardian_profile(account_id=other_acc_id)

    with ledger.connect() as mconn:
        decl_v1_row = mconn.execute(
            """
            SELECT v.id FROM lms.legal_document_versions v
            JOIN lms.legal_documents d ON d.id = v.document_id
            WHERE d.slug = 'learner-enrolment-declaration' AND v.is_active = true
            LIMIT 1
            """
        ).fetchone()
        assert decl_v1_row is not None
        decl_v1_id: uuid.UUID = decl_v1_row["id"]

    expired_tok = ledger.create_session(account_id=acc_id, supabase_user_id=supa_id, expired=True)
    active_tok = ledger.create_session(account_id=acc_id, supabase_user_id=supa_id, expired=False)

    async with portal_factory() as conn:
        # Case A: account_id is set, but session_token_hash is missing
        async with conn.transaction():
            await conn.execute(
                "SELECT set_config('lms.account_id', %s, true), "
                "set_config('lms.supabase_user_id', %s, true)",
                (str(acc_id), str(supa_id)),
            )
            cur = await conn.execute("SELECT id FROM lms.guardian_profiles WHERE id = %s", (g_id,))
            assert len(await cur.fetchall()) == 0

            # Insertion path also fails closed without an active session
            await _expect_error(
                conn,
                """
                INSERT INTO lms.document_acceptances (
                    document_version_id, account_id, guardian_profile_id, signer_name, signer_email
                ) VALUES (%s, %s, %s, 'Signer', 'signer@example.com')
                """,
                (decl_v1_id, acc_id, g_id),
                sqlstate=INSUFFICIENT_PRIVILEGE,
            )

        # Case B: session_token_hash is provided but expired
        async with conn.transaction():
            await _set_portal_context(
                conn, account_id=acc_id, supabase_user_id=supa_id, token_hash=expired_tok
            )
            cur = await conn.execute("SELECT id FROM lms.guardian_profiles WHERE id = %s", (g_id,))
            assert len(await cur.fetchall()) == 0

        # Case C: valid active session makes profile visible
        async with conn.transaction():
            await _set_portal_context(
                conn, account_id=acc_id, supabase_user_id=supa_id, token_hash=active_tok
            )
            cur = await conn.execute("SELECT id FROM lms.guardian_profiles WHERE id = %s", (g_id,))
            assert len(await cur.fetchall()) == 1

            # Cross-account / cross-guardian acceptance insertion is denied even with valid session
            await _expect_error(
                conn,
                """
                INSERT INTO lms.document_acceptances (
                    document_version_id, account_id, guardian_profile_id, signer_name, signer_email
                ) VALUES (%s, %s, %s, 'Signer', 'signer@example.com')
                """,
                (decl_v1_id, acc_id, other_g_id),
                sqlstate=CHECK_VIOLATION,
            )

        async with conn.transaction():
            await _set_portal_context(
                conn, account_id=acc_id, supabase_user_id=supa_id, token_hash=active_tok
            )
            await _expect_error(
                conn,
                """
                INSERT INTO lms.document_acceptances (
                    document_version_id, account_id, guardian_profile_id, signer_name, signer_email
                ) VALUES (%s, NULL, %s, 'Signer', 'signer@example.com')
                """,
                (decl_v1_id, other_g_id),
                sqlstate=INSUFFICIENT_PRIVILEGE,
            )

    # Case D: suspended account fails closed even with an active session token
    with ledger.connect() as mconn:
        mconn.execute("UPDATE lms.accounts SET status = 'suspended' WHERE id = %s", (acc_id,))

    async with portal_factory() as conn, conn.transaction():
        await _set_portal_context(
            conn, account_id=acc_id, supabase_user_id=supa_id, token_hash=active_tok
        )
        cur = await conn.execute("SELECT id FROM lms.guardian_profiles WHERE id = %s", (g_id,))
        assert len(await cur.fetchall()) == 0


@pytest.mark.anyio
async def test_consent_purpose_and_document_version_binding(
    ledger: FixtureLedger,
    portal_factory: AsyncConnectionFactory,
) -> None:
    """Consents require explicit document_version_id and enforce document-purpose consistency."""
    admin_acc, admin_supa = ledger.create_account(status="active", roles=("administrator",))
    admin_tok = ledger.create_session(account_id=admin_acc, supabase_user_id=admin_supa, aal="aal2")

    with ledger.connect() as conn:
        photo_purpose = conn.execute(
            "SELECT id, document_id FROM lms.consent_purposes WHERE code = 'photo_publication'"
        ).fetchone()
        assert photo_purpose is not None

        decl_version = conn.execute(
            """
            SELECT v.id FROM lms.legal_document_versions v
            JOIN lms.legal_documents d ON d.id = v.document_id
            WHERE d.slug = 'learner-enrolment-declaration' AND v.is_active = true
            LIMIT 1
            """
        ).fetchone()
        assert decl_version is not None

        draft_photo_version = conn.execute(
            """
            SELECT id FROM lms.legal_document_versions
            WHERE document_id = %s AND is_active = false
            LIMIT 1
            """,
            (photo_purpose["document_id"],),
        ).fetchone()
        assert draft_photo_version is not None

    parent_acc, parent_supa = ledger.create_account(status="active", roles=("parent",))
    parent_tok = ledger.create_session(account_id=parent_acc, supabase_user_id=parent_supa)
    g_id = ledger.create_guardian_profile(account_id=parent_acc)
    l_id = ledger.create_learner_profile()
    ledger.create_guardian_learner_link(
        guardian_profile_id=g_id,
        learner_profile_id=l_id,
        status="verified",
        verified_by_account_id=admin_acc,
    )
    active_photo_version = ledger.create_document_version(
        document_id=photo_purpose["document_id"],
        content_text="Active published photography consent wording.",
        is_active=True,
        published=True,
    )

    async with portal_factory() as conn:
        # 1a. Omitting status on an otherwise valid restricted-role portal INSERT is rejected
        # with no persisted consent or consent_events rows
        async with conn.transaction():
            await _set_portal_context(
                conn, account_id=parent_acc, supabase_user_id=parent_supa, token_hash=parent_tok
            )
            with pytest.raises(NotNullViolation):
                await conn.execute(
                    """
                    INSERT INTO lms.guardian_consents (
                        purpose_id, document_version_id, guardian_profile_id,
                        learner_profile_id, signer_name, signer_email
                    ) VALUES (%s, %s, %s, %s, 'Signer', 'signer@example.com')
                    """,
                    (photo_purpose["id"], active_photo_version, g_id, l_id),
                )

        with ledger.connect() as mconn:
            assert (
                mconn.execute(
                    """
                    SELECT count(*) AS cnt
                    FROM lms.guardian_consents
                    WHERE guardian_profile_id = %s AND learner_profile_id = %s
                    """,
                    (g_id, l_id),
                ).fetchone()["cnt"]  # type: ignore[index]
                == 0
            )
            assert (
                mconn.execute(
                    """
                    SELECT count(*) AS cnt
                    FROM lms.consent_events ce
                    JOIN lms.guardian_consents gc ON gc.id = ce.consent_id
                    WHERE gc.guardian_profile_id = %s AND gc.learner_profile_id = %s
                    """,
                    (g_id, l_id),
                ).fetchone()["cnt"]  # type: ignore[index]
                == 0
            )

        # 1b. Missing document_version_id is rejected by NOT NULL constraint
        async with conn.transaction():
            await _set_portal_context(
                conn, account_id=admin_acc, supabase_user_id=admin_supa, token_hash=admin_tok
            )
            with pytest.raises(NotNullViolation):
                await conn.execute(
                    """
                    INSERT INTO lms.guardian_consents (
                        purpose_id, document_version_id, guardian_profile_id,
                        learner_profile_id, status, signer_name, signer_email
                    ) VALUES (%s, NULL, %s, %s, 'granted', 'Signer', 'signer@example.com')
                    """,
                    (photo_purpose["id"], g_id, l_id),
                )

        # 2. Binding wrong document version (declaration instead of photography) is rejected
        async with conn.transaction():
            await _set_portal_context(
                conn, account_id=admin_acc, supabase_user_id=admin_supa, token_hash=admin_tok
            )
            with pytest.raises(CheckViolation) as exc_info:
                await conn.execute(
                    """
                    INSERT INTO lms.guardian_consents (
                        purpose_id, document_version_id, guardian_profile_id,
                        learner_profile_id, status, signer_name, signer_email
                    ) VALUES (%s, %s, %s, %s, 'granted', 'Signer', 'signer@example.com')
                    """,
                    (photo_purpose["id"], decl_version["id"], g_id, l_id),
                )
            assert "does not match document" in str(exc_info.value)

        # 3. Binding unpublished draft version is rejected
        async with conn.transaction():
            await _set_portal_context(
                conn, account_id=admin_acc, supabase_user_id=admin_supa, token_hash=admin_tok
            )
            with pytest.raises(CheckViolation) as exc_info2:
                await conn.execute(
                    """
                    INSERT INTO lms.guardian_consents (
                        purpose_id, document_version_id, guardian_profile_id,
                        learner_profile_id, status, signer_name, signer_email
                    ) VALUES (%s, %s, %s, %s, 'granted', 'Signer', 'signer@example.com')
                    """,
                    (photo_purpose["id"], draft_photo_version["id"], g_id, l_id),
                )
            assert "not published and active" in str(exc_info2.value)

        # 4. Expired or future document versions are rejected for both consents and acceptances
        expired_photo_ver = ledger.create_document_version(
            document_id=photo_purpose["document_id"],
            content_text="Expired photography consent wording.",
            is_active=True,
            published=True,
            effective_from_sql="now() - interval '10 days'",
            effective_to_sql="now() - interval '1 day'",
        )
        future_photo_ver = ledger.create_document_version(
            document_id=photo_purpose["document_id"],
            content_text="Future photography consent wording.",
            is_active=True,
            published=True,
            effective_from_sql="now() + interval '2 days'",
            effective_to_sql="now() + interval '30 days'",
        )
        for non_effective_ver in (expired_photo_ver, future_photo_ver):
            async with conn.transaction():
                await _set_portal_context(
                    conn, account_id=admin_acc, supabase_user_id=admin_supa, token_hash=admin_tok
                )
                with pytest.raises((CheckViolation, InsufficientPrivilege)):
                    await conn.execute(
                        """
                        INSERT INTO lms.guardian_consents (
                            purpose_id, document_version_id, guardian_profile_id,
                            learner_profile_id, status, signer_name, signer_email
                        ) VALUES (%s, %s, %s, %s, 'granted', 'Signer', 'signer@example.com')
                        """,
                        (photo_purpose["id"], non_effective_ver, g_id, l_id),
                    )
            async with conn.transaction():
                await _set_portal_context(
                    conn, account_id=admin_acc, supabase_user_id=admin_supa, token_hash=admin_tok
                )
                with pytest.raises((CheckViolation, InsufficientPrivilege)):
                    await conn.execute(
                        """
                        INSERT INTO lms.document_acceptances (
                            document_version_id, guardian_profile_id, signer_name, signer_email
                        ) VALUES (%s, %s, 'Signer', 'signer@example.com')
                        """,
                        (non_effective_ver, g_id),
                    )

        # 5. Terms acceptance, privacy acknowledgement, and optional photography consent
        # retain distinct mappings
        async with conn.transaction():
            await _set_portal_context(
                conn, account_id=admin_acc, supabase_user_id=admin_supa, token_hash=admin_tok
            )
            cur = await conn.execute(
                """
                SELECT p.code, p.category, p.is_mandatory, p.default_opt_in, d.document_type
                FROM lms.consent_purposes p
                JOIN lms.legal_documents d ON d.id = p.document_id
                WHERE p.code IN ('terms_compliance', 'privacy_acknowledgement', 'photo_publication')
                """
            )
            purpose_map = {r[0]: (r[1], r[2], r[3], r[4]) for r in await cur.fetchall()}
            assert purpose_map["terms_compliance"] == (
                "terms_and_conditions",
                True,
                False,
                "terms_of_service",
            )
            assert purpose_map["privacy_acknowledgement"] == (
                "privacy_notice",
                True,
                False,
                "privacy_notice",
            )
            assert purpose_map["photo_publication"] == (
                "promotional_photography_and_media",
                False,
                False,
                "promotional_photography_consent",
            )


@pytest.mark.anyio
async def test_guardian_link_audit_enforcement_and_decision_recording(
    ledger: FixtureLedger,
    portal_factory: AsyncConnectionFactory,
) -> None:
    """Restricted roles cannot directly insert verified links; must use recorded decisions."""
    admin_acc, admin_supa = ledger.create_account(status="active", roles=("administrator",))
    admin_tok = ledger.create_session(account_id=admin_acc, supabase_user_id=admin_supa, aal="aal2")
    aal1_tok = ledger.create_session(account_id=admin_acc, supabase_user_id=admin_supa, aal="aal1")

    g_id = ledger.create_guardian_profile()
    l_id = ledger.create_learner_profile()

    async with portal_factory() as conn:
        # 1. Direct insertion of verified link with privileges is blocked even for AAL2 admin
        async with conn.transaction():
            await _set_portal_context(
                conn, account_id=admin_acc, supabase_user_id=admin_supa, token_hash=admin_tok
            )
            with pytest.raises(CheckViolation) as exc_info:
                await conn.execute(
                    """
                    INSERT INTO lms.guardian_learner_links (
                        guardian_profile_id, learner_profile_id, relationship,
                        authority_scope, status, can_access_records
                    ) VALUES (%s, %s, 'parent', 'full_legal_guardian', 'verified', true)
                    """,
                    (g_id, l_id),
                )
            assert "Restricted roles cannot directly insert verified guardian links" in str(
                exc_info.value
            )

        # 2. Creating pending link and attempting decision with only AAL1 session fails
        async with conn.transaction():
            await _set_portal_context(
                conn, account_id=admin_acc, supabase_user_id=admin_supa, token_hash=admin_tok
            )
            cur = await conn.execute(
                """
                INSERT INTO lms.guardian_learner_links (
                    guardian_profile_id, learner_profile_id, relationship,
                    authority_scope, status, can_access_records
                ) VALUES (%s, %s, 'parent', 'full_legal_guardian', 'pending_verification', false)
                RETURNING id
                """,
                (g_id, l_id),
            )
            link_id = (await cur.fetchone())[0]  # type: ignore[index]
            ledger._guardian_learner_link_ids.append(link_id)

        async with conn.transaction():
            await _set_portal_context(
                conn, account_id=admin_acc, supabase_user_id=admin_supa, token_hash=aal1_tok
            )
            await _expect_error(
                conn,
                """
                SELECT lms.record_guardian_authority_decision(
                    %s, 'verified', 'government_id_review',
                    'National ID verified against birth certificate'
                )
                """,
                (link_id,),
                sqlstate=INSUFFICIENT_PRIVILEGE,
            )

        # 3. First-time verify with omitted permission choices fails closed
        # (must not default can_access_records to true).
        async with conn.transaction():
            await _set_portal_context(
                conn, account_id=admin_acc, supabase_user_id=admin_supa, token_hash=admin_tok
            )
            with pytest.raises(CheckViolation) as exc_perm:
                # Savepoint: the expected error rolls back only this block, so the
                # follow-up SELECT can still run in the outer transaction.
                async with conn.transaction():
                    await conn.execute(
                        """
                        SELECT lms.record_guardian_authority_decision(
                            %s, 'verified', 'government_id_review',
                            'National ID verified against birth certificate'
                        )
                        """,
                        (link_id,),
                    )
            assert (
                "require explicit choices for can_access_records, can_pickup, "
                "and can_authorize_medical"
            ) in str(exc_perm.value)
            cur = await conn.execute(
                "SELECT status, can_access_records FROM lms.guardian_learner_links WHERE id = %s",
                (link_id,),
            )
            denied_row = await cur.fetchone()
            assert denied_row is not None
            assert denied_row[0] == "pending_verification"
            assert denied_row[1] is False

        # 4. Verifying with AAL2 session and explicit permissions succeeds and writes audit check row
        async with conn.transaction():
            await _set_portal_context(
                conn, account_id=admin_acc, supabase_user_id=admin_supa, token_hash=admin_tok
            )
            await conn.execute(
                """
                SELECT lms.record_guardian_authority_decision(
                    p_link_id := %s,
                    p_decision := 'verified',
                    p_verification_method := 'government_id_review',
                    p_evidence_summary := 'National ID verified against birth certificate',
                    p_can_access_records := true,
                    p_can_pickup := false,
                    p_can_authorize_medical := false
                )
                """,
                (link_id,),
            )

            cur = await conn.execute(
                "SELECT status, can_access_records FROM lms.guardian_learner_links WHERE id = %s",
                (link_id,),
            )
            status_row = await cur.fetchone()
            assert status_row is not None
            assert status_row[0] == "verified"
            assert status_row[1] is True

            cur = await conn.execute(
                """
                SELECT decision, reviewer_account_id
                FROM lms.guardian_authority_checks
                WHERE link_id = %s
                """,
                (link_id,),
            )
            check_row = await cur.fetchone()
            assert check_row is not None
            assert check_row[0] == "verified"
            assert check_row[1] == admin_acc

        # 4. Emergency-only scope cannot grant learner record access
        async with conn.transaction():
            await _set_portal_context(
                conn, account_id=admin_acc, supabase_user_id=admin_supa, token_hash=admin_tok
            )
            with pytest.raises(CheckViolation) as exc_emg:
                await conn.execute(
                    """
                    SELECT lms.record_guardian_authority_decision(
                        p_link_id := %s,
                        p_decision := 'modified',
                        p_verification_method := 'emergency_card_review',
                        p_evidence_summary := 'Attempted record access on emergency contact',
                        p_authority_scope := 'emergency_only',
                        p_can_access_records := true
                    )
                    """,
                    (link_id,),
                )
            assert "Emergency-only authority scope cannot grant learner record access" in str(
                exc_emg.value
            )

        # 5. Revoking a verified link atomically clears active permissions and records audit
        async with conn.transaction():
            await _set_portal_context(
                conn, account_id=admin_acc, supabase_user_id=admin_supa, token_hash=admin_tok
            )
            await conn.execute(
                """
                SELECT lms.record_guardian_authority_decision(
                    %s, 'revoked', 'custody_update_order',
                    'Authority revoked per updated family custody documentation'
                )
                """,
                (link_id,),
            )
            cur = await conn.execute(
                """
                SELECT status, can_access_records, revoked_at, revoked_by_account_id
                FROM lms.guardian_learner_links WHERE id = %s
                """,
                (link_id,),
            )
            revoked_row = await cur.fetchone()
            assert revoked_row is not None
            assert revoked_row[0] == "revoked"
            assert revoked_row[1] is False
            assert revoked_row[2] is not None
            assert revoked_row[3] == admin_acc


@pytest.mark.anyio
async def test_consent_withdrawal_without_reason_and_renewed_permission_lifecycle(
    ledger: FixtureLedger,
    portal_factory: AsyncConnectionFactory,
) -> None:
    """Guardian can withdraw consent without an explanation, cannot rewrite or un-withdraw

    the historical grant, and can record renewed permission as a new explicit decision.
    """
    admin_acc, admin_supa = ledger.create_account(status="active", roles=("administrator",))
    admin_tok = ledger.create_session(account_id=admin_acc, supabase_user_id=admin_supa, aal="aal2")

    acc_id, supa_id = ledger.create_account(status="active", roles=("parent",))
    tok = ledger.create_session(account_id=acc_id, supabase_user_id=supa_id)

    with ledger.connect() as conn:
        purpose_row = conn.execute(
            "SELECT id, document_id FROM lms.consent_purposes WHERE code = 'photo_publication'"
        ).fetchone()
        assert purpose_row is not None
        photo_purpose_id: uuid.UUID = purpose_row["id"]
        photo_doc_id: uuid.UUID = purpose_row["document_id"]

    photo_ver_id = ledger.create_document_version(
        document_id=photo_doc_id,
        content_text="Published Promotional Photography Consent v2.",
        is_active=True,
        published=True,
    )

    g_id = ledger.create_guardian_profile(account_id=acc_id, email="parent@example.com")
    l_id = ledger.create_learner_profile()
    ledger.create_guardian_learner_link(
        guardian_profile_id=g_id, learner_profile_id=l_id, status="verified"
    )

    consent_id = ledger.create_guardian_consent(
        purpose_id=photo_purpose_id,
        document_version_id=photo_ver_id,
        guardian_profile_id=g_id,
        learner_profile_id=l_id,
        status="granted",
        signer_name="Original Signer Name",
        signer_email="parent@example.com",
    )

    # Application-associated consent with known learner l_id but NULL guardian_profile_id
    prog_id = ledger.create_program("withdraw-null-guardian-test")
    app_unowned_id = ledger.create_application(
        program_id=prog_id, reference=f"APP-UNOWNED-{ledger._run}"
    )
    unowned_app_consent_id = ledger.create_guardian_consent(
        purpose_id=photo_purpose_id,
        document_version_id=photo_ver_id,
        application_id=app_unowned_id,
        guardian_profile_id=None,
        learner_profile_id=l_id,
        status="granted",
        signer_name="Applicant Signer",
        signer_email="applicant@example.com",
    )

    async with portal_factory() as conn:
        # 1. Direct update of withdrawn_at column is denied to portal role
        async with conn.transaction():
            await _set_portal_context(
                conn, account_id=acc_id, supabase_user_id=supa_id, token_hash=tok
            )
            with pytest.raises(InsufficientPrivilege):
                await conn.execute(
                    "UPDATE lms.guardian_consents SET withdrawn_at = now() WHERE id = %s",
                    (consent_id,),
                )

        # 1a-null. Guardian with authority over l_id cannot withdraw an application consent
        # whose guardian_profile_id is NULL (NULL-safe authorization check -> 42501)
        async with conn.transaction():
            await _set_portal_context(
                conn, account_id=acc_id, supabase_user_id=supa_id, token_hash=tok
            )
            await _expect_error(
                conn,
                "SELECT lms.withdraw_guardian_consent(%s, %s)",
                (unowned_app_consent_id, "Unauthorized withdrawal of unowned app consent"),
                sqlstate=INSUFFICIENT_PRIVILEGE,
            )

        with ledger.connect() as mconn:
            unowned_row = mconn.execute(
                """
                SELECT status, withdrawn_at, withdrawal_reason, guardian_profile_id
                FROM lms.guardian_consents WHERE id = %s
                """,
                (unowned_app_consent_id,),
            ).fetchone()
            assert unowned_row is not None
            assert unowned_row["status"] == "granted"
            assert unowned_row["withdrawn_at"] is None
            assert unowned_row["withdrawal_reason"] is None
            assert unowned_row["guardian_profile_id"] is None

            unowned_events = [
                r["event_type"]
                for r in mconn.execute(
                    """
                    SELECT event_type
                    FROM lms.consent_events
                    WHERE consent_id = %s
                    ORDER BY occurred_at ASC
                    """,
                    (unowned_app_consent_id,),
                ).fetchall()
            ]
            assert unowned_events == ["consent_granted"]

        # Verified administrator path remains authorized to withdraw the application consent
        async with conn.transaction():
            await _set_portal_context(
                conn, account_id=admin_acc, supabase_user_id=admin_supa, token_hash=admin_tok
            )
            await conn.execute(
                "SELECT lms.withdraw_guardian_consent(%s, %s)",
                (unowned_app_consent_id, "Administrative withdrawal of pre-linked consent"),
            )

        # 1b. In-place status rewrite (granted -> denied) or withdrawal-only reason edit fails
        async with conn.transaction():
            await _set_portal_context(
                conn, account_id=acc_id, supabase_user_id=supa_id, token_hash=tok
            )
            with pytest.raises(CheckViolation) as exc_flip:
                await conn.execute(
                    "UPDATE lms.guardian_consents SET status = 'denied' WHERE id = %s",
                    (consent_id,),
                )
            assert "cannot be rewritten in place" in str(exc_flip.value)

        async with conn.transaction():
            await _set_portal_context(
                conn, account_id=acc_id, supabase_user_id=supa_id, token_hash=tok
            )
            with pytest.raises(CheckViolation):
                await conn.execute(
                    """
                    UPDATE lms.guardian_consents
                    SET withdrawal_reason = 'Reason without withdrawal'
                    WHERE id = %s
                    """,
                    (consent_id,),
                )

        # 1c. Transaction rollback of withdrawal leaves status = 'granted' and zero audit events
        with pytest.raises(RuntimeError, match="abort_withdrawal_tx"):
            async with conn.transaction():
                await _set_portal_context(
                    conn, account_id=acc_id, supabase_user_id=supa_id, token_hash=tok
                )
                await conn.execute(
                    "SELECT lms.withdraw_guardian_consent(%s, %s)",
                    (consent_id, "Rolled-back withdrawal"),
                )
                raise RuntimeError("abort_withdrawal_tx")

        async with conn.transaction():
            await _set_portal_context(
                conn, account_id=acc_id, supabase_user_id=supa_id, token_hash=tok
            )
            cur = await conn.execute(
                "SELECT status, withdrawn_at FROM lms.guardian_consents WHERE id = %s",
                (consent_id,),
            )
            still_granted = await cur.fetchone()
            assert still_granted is not None
            assert still_granted[0] == "granted"
            assert still_granted[1] is None

        # 2. Guardian withdraws consent WITHOUT an explanation (reason omitted / NULL)
        async with conn.transaction():
            await _set_portal_context(
                conn, account_id=acc_id, supabase_user_id=supa_id, token_hash=tok
            )
            await conn.execute(
                "SELECT lms.withdraw_guardian_consent(%s)",
                (consent_id,),
            )

            cur = await conn.execute(
                """
                SELECT status, withdrawn_at, withdrawal_reason, signer_name, document_version_id
                FROM lms.guardian_consents WHERE id = %s
                """,
                (consent_id,),
            )
            row = await cur.fetchone()
            assert row is not None
            assert row[0] == "withdrawn"
            assert row[1] is not None
            assert row[2] is None
            assert row[3] == "Original Signer Name"
            assert row[4] == photo_ver_id

            # Attributable audit event recorded with actor_account_id and NULL reason
            cur = await conn.execute(
                """
                SELECT event_type, previous_status, new_status, reason, actor_account_id
                FROM lms.consent_events
                WHERE consent_id = %s
                ORDER BY occurred_at ASC
                """,
                (consent_id,),
            )
            events = await cur.fetchall()
            assert len(events) == 2
            assert events[0][0] == "consent_granted"
            assert events[1][0] == "consent_withdrawn"
            assert events[1][1] == "granted"
            assert events[1][2] == "withdrawn"
            assert events[1][3] is None
            assert events[1][4] == acc_id

        # 3. Un-withdrawal attempt is rejected and rolls back atomically
        async with conn.transaction():
            await _set_portal_context(
                conn, account_id=acc_id, supabase_user_id=supa_id, token_hash=tok
            )
            with pytest.raises(CheckViolation) as exc_info:
                await conn.execute(
                    "UPDATE lms.guardian_consents SET status = 'granted' WHERE id = %s",
                    (consent_id,),
                )
            assert "Withdrawn consent cannot be altered or un-withdrawn" in str(exc_info.value)

        # 4. Renewed permission is recorded as a new explicit decision without rewriting old grant
        async with conn.transaction():
            await _set_portal_context(
                conn, account_id=acc_id, supabase_user_id=supa_id, token_hash=tok
            )
            cur = await conn.execute(
                """
                INSERT INTO lms.guardian_consents (
                    purpose_id, document_version_id, guardian_profile_id,
                    learner_profile_id, status, signer_name, signer_email
                ) VALUES (%s, %s, %s, %s, 'granted', 'Renewed Signer Name', 'parent@example.com')
                RETURNING id
                """,
                (photo_purpose_id, photo_ver_id, g_id, l_id),
            )
            renewed_id = (await cur.fetchone())[0]  # type: ignore[index]
            ledger._guardian_consent_ids.append(renewed_id)
            assert renewed_id != consent_id

            # Verify historical withdrawn row is untouched alongside the new active grant
            cur = await conn.execute(
                """
                SELECT id, status, withdrawn_at, signer_name
                FROM lms.guardian_consents
                WHERE guardian_profile_id = %s AND learner_profile_id = %s AND purpose_id = %s
                ORDER BY created_at ASC
                """,
                (g_id, l_id, photo_purpose_id),
            )
            all_rows = await cur.fetchall()
            assert len(all_rows) == 2
            assert all_rows[0][0] == consent_id
            assert all_rows[0][1] == "withdrawn"
            assert all_rows[0][2] is not None
            assert all_rows[0][3] == "Original Signer Name"
            assert all_rows[1][0] == renewed_id
            assert all_rows[1][1] == "granted"
            assert all_rows[1][2] is None
            assert all_rows[1][3] == "Renewed Signer Name"

            # Withdraw the renewed grant with an optional reason
            await conn.execute(
                "SELECT lms.withdraw_guardian_consent(%s, %s)",
                (renewed_id, "Guardian opted out after showcase event"),
            )
            cur = await conn.execute(
                "SELECT status, withdrawal_reason FROM lms.guardian_consents WHERE id = %s",
                (renewed_id,),
            )
            renewed_after = await cur.fetchone()
            assert renewed_after is not None
            assert renewed_after[0] == "withdrawn"
            assert renewed_after[1] == "Guardian opted out after showcase event"


@pytest.mark.anyio
async def test_application_profile_linking_safety(
    ledger: FixtureLedger,
    portal_factory: AsyncConnectionFactory,
) -> None:
    """Application linking validates link, matching evidence, and rejects conflicting relinks."""
    admin_acc, admin_supa = ledger.create_account(status="active", roles=("administrator",))
    admin_tok = ledger.create_session(account_id=admin_acc, supabase_user_id=admin_supa, aal="aal2")

    prog_id = ledger.create_program("link-test")
    app_id = ledger.create_application(program_id=prog_id, reference=f"APP-LINK-{ledger._run}")

    g1 = ledger.create_guardian_profile(first_name="Guardian1")
    l1 = ledger.create_learner_profile(first_name="Learner1")
    g2 = ledger.create_guardian_profile(first_name="Guardian2")
    l2 = ledger.create_learner_profile(first_name="Learner2")
    g_rev = ledger.create_guardian_profile(first_name="RevokedGuardian")
    l_rev = ledger.create_learner_profile(first_name="RevokedLearner")

    with ledger.connect() as mconn:
        doc_v1 = mconn.execute(
            """
            SELECT v.id, p.id AS purpose_id
            FROM lms.legal_document_versions v
            JOIN lms.legal_documents d ON d.id = v.document_id
            JOIN lms.consent_purposes p ON p.document_id = d.id AND p.code = 'app_processing'
            WHERE d.slug = 'learner-enrolment-declaration' AND v.version_number = 1
            """
        ).fetchone()
        assert doc_v1 is not None
        decl_v1_id: uuid.UUID = doc_v1["id"]
        app_purpose_id: uuid.UUID = doc_v1["purpose_id"]

    # Seed pre-account acceptance and consent on the application
    acc_ev_id = ledger.create_document_acceptance(
        document_version_id=decl_v1_id,
        application_id=app_id,
    )
    con_ev_id = ledger.create_guardian_consent(
        purpose_id=app_purpose_id,
        document_version_id=decl_v1_id,
        application_id=app_id,
    )

    ledger.create_guardian_learner_link(
        guardian_profile_id=g1,
        learner_profile_id=l1,
        status="verified",
        verified_by_account_id=admin_acc,
    )
    ledger.create_guardian_learner_link(
        guardian_profile_id=g_rev,
        learner_profile_id=l_rev,
        status="revoked",
        verified_by_account_id=admin_acc,
    )

    async with portal_factory() as conn:
        # 1. Missing relationship link fails
        async with conn.transaction():
            await _set_portal_context(
                conn, account_id=admin_acc, supabase_user_id=admin_supa, token_hash=admin_tok
            )
            with pytest.raises(CheckViolation) as exc_info1:
                await conn.execute(
                    "SELECT lms.link_application_to_profiles(%s, %s, %s, 'Matching notes')",
                    (app_id, g2, l2),
                )
            assert "not associated in guardian_learner_links" in str(exc_info1.value)

        # 1b. Revoked relationship link fails
        async with conn.transaction():
            await _set_portal_context(
                conn, account_id=admin_acc, supabase_user_id=admin_supa, token_hash=admin_tok
            )
            with pytest.raises(CheckViolation) as exc_rev:
                await conn.execute(
                    "SELECT lms.link_application_to_profiles(%s, %s, %s, 'Revoked link match')",
                    (app_id, g_rev, l_rev),
                )
            assert "not associated in guardian_learner_links" in str(exc_rev.value)

        # 2. Empty matching notes fails
        async with conn.transaction():
            await _set_portal_context(
                conn, account_id=admin_acc, supabase_user_id=admin_supa, token_hash=admin_tok
            )
            with pytest.raises(CheckViolation) as exc_info2:
                await conn.execute(
                    "SELECT lms.link_application_to_profiles(%s, %s, %s, '   ')",
                    (app_id, g1, l1),
                )
            assert "Matching notes and attributable evidence required" in str(exc_info2.value)

        # 3. Successful link, consent withdrawal, and idempotent retry preserving withdrawal
        async with conn.transaction():
            await _set_portal_context(
                conn, account_id=admin_acc, supabase_user_id=admin_supa, token_hash=admin_tok
            )
            await conn.execute(
                """
                SELECT lms.link_application_to_profiles(
                    %s, %s, %s, 'Matched via national ID records'
                )
                """,
                (app_id, g1, l1),
            )
            await conn.execute(
                "SELECT lms.link_application_to_profiles(%s, %s, %s, 'Idempotent retry notes')",
                (app_id, g1, l1),
            )

        # Withdraw the linked application consent, then retry the same matching operation
        async with conn.transaction():
            await _set_portal_context(
                conn, account_id=admin_acc, supabase_user_id=admin_supa, token_hash=admin_tok
            )
            await conn.execute(
                "SELECT lms.withdraw_guardian_consent(%s, %s)",
                (con_ev_id, "Withdrawn after application matching"),
            )
            cur = await conn.execute(
                "SELECT status, withdrawn_at FROM lms.guardian_consents WHERE id = %s",
                (con_ev_id,),
            )
            withdrawn_before_retry = await cur.fetchone()
            assert withdrawn_before_retry is not None
            assert withdrawn_before_retry[0] == "withdrawn"
            assert withdrawn_before_retry[1] is not None

        async with conn.transaction():
            await _set_portal_context(
                conn, account_id=admin_acc, supabase_user_id=admin_supa, token_hash=admin_tok
            )
            await conn.execute(
                """
                SELECT lms.link_application_to_profiles(
                    %s, %s, %s, 'Idempotent retry after consent withdrawal'
                )
                """,
                (app_id, g1, l1),
            )

        # 4. Conflicting relink fails and does not split application from linked evidence
        ledger.create_guardian_learner_link(
            guardian_profile_id=g2,
            learner_profile_id=l2,
            status="verified",
            verified_by_account_id=admin_acc,
        )
        async with conn.transaction():
            await _set_portal_context(
                conn, account_id=admin_acc, supabase_user_id=admin_supa, token_hash=admin_tok
            )
            with pytest.raises(CheckViolation) as exc_info3:
                await conn.execute(
                    "SELECT lms.link_application_to_profiles(%s, %s, %s, 'Conflicting match')",
                    (app_id, g2, l2),
                )
            assert "already matched to different profiles" in str(exc_info3.value)

        # 5. Unmatched application with pre-linked conflicting acceptance/consent is rejected
        app_conflict_id = ledger.create_application(
            program_id=prog_id, reference=f"APP-CONFLICT-{ledger._run}"
        )
        ledger.create_document_acceptance(
            document_version_id=decl_v1_id,
            application_id=app_conflict_id,
            guardian_profile_id=g2,
        )
        async with conn.transaction():
            await _set_portal_context(
                conn, account_id=admin_acc, supabase_user_id=admin_supa, token_hash=admin_tok
            )
            with pytest.raises(CheckViolation) as exc_info4:
                await conn.execute(
                    "SELECT lms.link_application_to_profiles(%s, %s, %s, 'Pre-linked conflict')",
                    (app_conflict_id, g1, l1),
                )
            assert (
                "acceptances or consents already linked to a different guardian or learner profile"
                in str(exc_info4.value)
            )

    with ledger.connect() as mconn:
        app_row = mconn.execute(
            """
            SELECT matched_guardian_profile_id, matched_learner_profile_id, admitted_at
            FROM lms.enrolment_applications WHERE id = %s
            """,
            (app_id,),
        ).fetchone()
        assert app_row is not None
        assert app_row["matched_guardian_profile_id"] == g1
        assert app_row["matched_learner_profile_id"] == l1
        assert app_row["admitted_at"] is None

        acc_ev_row = mconn.execute(
            "SELECT guardian_profile_id FROM lms.document_acceptances WHERE id = %s",
            (acc_ev_id,),
        ).fetchone()
        assert acc_ev_row is not None and acc_ev_row["guardian_profile_id"] == g1

        con_ev_row = mconn.execute(
            """
            SELECT guardian_profile_id, learner_profile_id, status, withdrawn_at, withdrawal_reason
            FROM lms.guardian_consents WHERE id = %s
            """,
            (con_ev_id,),
        ).fetchone()
        assert con_ev_row is not None
        assert con_ev_row["guardian_profile_id"] == g1
        assert con_ev_row["learner_profile_id"] == l1
        assert con_ev_row["status"] == "withdrawn"
        assert con_ev_row["withdrawn_at"] == withdrawn_before_retry[1]
        assert con_ev_row["withdrawal_reason"] == "Withdrawn after application matching"

        consent_events = [
            r["event_type"]
            for r in mconn.execute(
                """
                SELECT event_type
                FROM lms.consent_events
                WHERE consent_id = %s
                ORDER BY occurred_at ASC
                """,
                (con_ev_id,),
            ).fetchall()
        ]
        assert consent_events == ["consent_granted", "profile_linked", "consent_withdrawn"]

        matched_audit_count = mconn.execute(
            """
            SELECT count(*) AS cnt
            FROM lms.application_audit_events
            WHERE application_id = %s AND event_type = 'reviewed'
            """,
            (app_id,),
        ).fetchone()
        assert matched_audit_count is not None and matched_audit_count["cnt"] == 1


@pytest.mark.anyio
async def test_historical_document_version_portal_access(
    ledger: FixtureLedger,
    portal_factory: AsyncConnectionFactory,
) -> None:
    """A portal user can view retired document versions that they previously accepted."""
    acc_a, supa_a = ledger.create_account(status="active", roles=("parent",))
    tok_a = ledger.create_session(account_id=acc_a, supabase_user_id=supa_a)
    g_a = ledger.create_guardian_profile(account_id=acc_a)

    acc_b, supa_b = ledger.create_account(status="active", roles=("parent",))
    tok_b = ledger.create_session(account_id=acc_b, supabase_user_id=supa_b)
    ledger.create_guardian_profile(account_id=acc_b)

    with ledger.connect() as conn:
        doc = conn.execute(
            "SELECT id FROM lms.legal_documents WHERE slug = 'learner-enrolment-declaration'"
        ).fetchone()
        assert doc is not None
        doc_id: uuid.UUID = doc["id"]

    # Insert version v99 as active and published while Guardian A accepts it, then retire v99
    v99_id = ledger.create_document_version(
        document_id=doc_id,
        version_number=99,
        content_text="Historical Terms v99 accepted prior to retirement.",
        is_active=True,
        published=True,
    )

    ledger.create_document_acceptance(
        document_version_id=v99_id,
        account_id=acc_a,
        guardian_profile_id=g_a,
    )

    with ledger.connect() as conn:
        conn.execute(
            """
            UPDATE lms.legal_document_versions
            SET is_active = false, effective_to = now()
            WHERE id = %s
            """,
            (v99_id,),
        )

    async with portal_factory() as conn, conn.transaction():
        # Guardian A (who accepted v99) can still view retired v99
        await _set_portal_context(conn, account_id=acc_a, supabase_user_id=supa_a, token_hash=tok_a)
        cur = await conn.execute(
            "SELECT id FROM lms.legal_document_versions WHERE id = %s",
            (v99_id,),
        )
        assert [r[0] for r in await cur.fetchall()] == [v99_id]

    async with portal_factory() as conn, conn.transaction():
        # Guardian B (who did not accept v99) cannot view retired v99
        await _set_portal_context(conn, account_id=acc_b, supabase_user_id=supa_b, token_hash=tok_b)
        cur = await conn.execute(
            "SELECT id FROM lms.legal_document_versions WHERE id = %s",
            (v99_id,),
        )
        assert await cur.fetchall() == []


@pytest.mark.anyio
async def test_controlled_account_attachment(
    ledger: FixtureLedger,
    portal_factory: AsyncConnectionFactory,
) -> None:
    """Profiles can be safely attached to accounts without duplicate or conflicting mapping,

    supporting legitimate multiple-role accounts while never treating a parent and linked child
    as the same account holder, and coordinating competing concurrent attachments safely.
    """
    admin_acc, admin_supa = ledger.create_account(status="active", roles=("administrator",))
    admin_tok = ledger.create_session(account_id=admin_acc, supabase_user_id=admin_supa, aal="aal2")

    acc_g, supa_g = ledger.create_account(status="active", roles=("parent",))
    tok_g = ledger.create_session(account_id=acc_g, supabase_user_id=supa_g)
    acc_l, _ = ledger.create_account(status="active", roles=("learner",))
    acc_other, _ = ledger.create_account(status="active", roles=("parent",))
    acc_multi, _ = ledger.create_account(status="active", roles=("parent", "learner"))

    g_id = ledger.create_guardian_profile(email=f"account-{acc_g.hex[:8]}@example.test")
    g_other_id = ledger.create_guardian_profile(email="second-guardian@example.test")
    l_id = ledger.create_learner_profile()
    l_other_id = ledger.create_learner_profile(first_name="OtherLearner")
    l_child_of_g = ledger.create_learner_profile(first_name="LinkedChildOfG")
    ledger.create_guardian_learner_link(
        guardian_profile_id=g_id,
        learner_profile_id=l_child_of_g,
        relationship="parent",
        status="verified",
        verified_by_account_id=admin_acc,
    )

    g_multi_self = ledger.create_guardian_profile(
        first_name="AdultMulti", email="multi-role@example.test"
    )
    l_multi_self = ledger.create_learner_profile(
        first_name="AdultMulti", date_of_birth="1995-04-12"
    )

    with ledger.connect() as mconn:
        decl_v1_row = mconn.execute(
            """
            SELECT v.id FROM lms.legal_document_versions v
            JOIN lms.legal_documents d ON d.id = v.document_id
            WHERE d.slug = 'learner-enrolment-declaration' AND v.is_active = true
            LIMIT 1
            """
        ).fetchone()
        assert decl_v1_row is not None
        pre_acc_acceptance_id = ledger.create_document_acceptance(
            document_version_id=decl_v1_row["id"],
            guardian_profile_id=g_id,
        )

    async with portal_factory() as conn:
        # 1. Matching email alone never auto-links an accountless guardian profile
        async with conn.transaction():
            await _set_portal_context(
                conn, account_id=acc_g, supabase_user_id=supa_g, token_hash=tok_g
            )
            cur = await conn.execute(
                "SELECT id FROM lms.guardian_profiles WHERE id = %s",
                (g_id,),
            )
            assert await cur.fetchall() == []

        # 2. Controlled AAL2 administrator attachment and idempotent retry
        async with conn.transaction():
            await _set_portal_context(
                conn, account_id=admin_acc, supabase_user_id=admin_supa, token_hash=admin_tok
            )
            await conn.execute(
                "SELECT lms.attach_account_to_guardian_profile(%s, %s, %s)",
                (g_id, acc_g, "Verified guardian account attachment"),
            )
            # Idempotent re-attachment
            await conn.execute(
                "SELECT lms.attach_account_to_guardian_profile(%s, %s, %s)",
                (g_id, acc_g, "Idempotent guardian account retry"),
            )
            await conn.execute(
                "SELECT lms.attach_account_to_learner_profile(%s, %s, %s)",
                (l_id, acc_l, "Verified learner account attachment"),
            )

        # 3. Conflicting reassignment and duplicate same-type profile attachments are rejected
        async with conn.transaction():
            await _set_portal_context(
                conn, account_id=admin_acc, supabase_user_id=admin_supa, token_hash=admin_tok
            )
            with pytest.raises(CheckViolation) as exc_info:
                await conn.execute(
                    "SELECT lms.attach_account_to_guardian_profile(%s, %s, %s)",
                    (g_id, acc_other, "Conflicting guardian account attempt"),
                )
            assert "already attached to account" in str(exc_info.value)

        async with conn.transaction():
            await _set_portal_context(
                conn, account_id=admin_acc, supabase_user_id=admin_supa, token_hash=admin_tok
            )
            with pytest.raises(CheckViolation) as exc_dup_g:
                await conn.execute(
                    "SELECT lms.attach_account_to_guardian_profile(%s, %s, %s)",
                    (g_other_id, acc_g, "Account already linked to first guardian"),
                )
            assert "already attached to another guardian profile" in str(exc_dup_g.value)

        async with conn.transaction():
            await _set_portal_context(
                conn, account_id=admin_acc, supabase_user_id=admin_supa, token_hash=admin_tok
            )
            with pytest.raises(CheckViolation) as exc_dup_l:
                await conn.execute(
                    "SELECT lms.attach_account_to_learner_profile(%s, %s, %s)",
                    (l_other_id, acc_l, "Account already linked to first learner"),
                )
            assert "already attached to another learner profile" in str(exc_dup_l.value)

        # 4. Multiple-role account model: legitimate guardian + learner profiles for the same
        # verified person succeed, while parent-and-child sharing of one account is rejected
        async with conn.transaction():
            await _set_portal_context(
                conn, account_id=admin_acc, supabase_user_id=admin_supa, token_hash=admin_tok
            )
            await conn.execute(
                "SELECT lms.attach_account_to_guardian_profile(%s, %s, %s)",
                (g_multi_self, acc_multi, "Verified adult guardian profile for multi-role user"),
            )
            await conn.execute(
                "SELECT lms.attach_account_to_learner_profile(%s, %s, %s)",
                (
                    l_multi_self,
                    acc_multi,
                    "Verified adult learner profile for same multi-role user",
                ),
            )

        # Parent and linked child cannot share the same account holder
        async with conn.transaction():
            await _set_portal_context(
                conn, account_id=admin_acc, supabase_user_id=admin_supa, token_hash=admin_tok
            )
            with pytest.raises(CheckViolation) as exc_parent_child:
                await conn.execute(
                    "SELECT lms.attach_account_to_learner_profile(%s, %s, %s)",
                    (l_child_of_g, acc_g, "Attempt to attach parent account to child profile"),
                )
            assert "parent/guardian and child cannot share the same account" in str(
                exc_parent_child.value
            )

    # 5. Competing account attachments across two independent database connections
    g_comp = ledger.create_guardian_profile(email="competing-profile@example.test")
    acc_comp_1, _ = ledger.create_account(status="active", roles=("parent",))
    acc_comp_2, _ = ledger.create_account(status="active", roles=("parent",))

    lock_acquired = asyncio.Event()
    conn2_contending = asyncio.Event()
    conn2_pid: int | None = None

    async def _attach_first_on_conn1() -> str:
        async with portal_factory() as conn1, conn1.transaction():
            await _set_portal_context(
                conn1, account_id=admin_acc, supabase_user_id=admin_supa, token_hash=admin_tok
            )
            await conn1.execute(
                "SELECT lms.attach_account_to_guardian_profile(%s, %s, %s)",
                (g_comp, acc_comp_1, "First competing connection attachment"),
            )
            lock_acquired.set()
            await conn2_contending.wait()
        return "committed"

    async def _attach_second_on_conn2() -> str:
        nonlocal conn2_pid
        await lock_acquired.wait()
        async with portal_factory() as conn2, conn2.transaction():
            await _set_portal_context(
                conn2, account_id=admin_acc, supabase_user_id=admin_supa, token_hash=admin_tok
            )
            pid_cur = await conn2.execute("SELECT pg_backend_pid()")
            pid_row = await pid_cur.fetchone()
            assert pid_row is not None
            conn2_pid = int(pid_row[0])
            with pytest.raises(CheckViolation) as exc_comp:
                await conn2.execute(
                    "SELECT lms.attach_account_to_guardian_profile(%s, %s, %s)",
                    (g_comp, acc_comp_2, "Second competing connection attachment"),
                )
            assert "already attached to account" in str(exc_comp.value)
        return "rejected_conflict"

    async def _observe_lock_contention() -> bool:
        await lock_acquired.wait()
        with ledger.connect() as mconn:
            for _ in range(200):
                if conn2_pid is not None:
                    row = mconn.execute(
                        """
                        SELECT (
                            EXISTS (
                                SELECT 1 FROM pg_locks WHERE pid = %s AND NOT granted
                            )
                            OR EXISTS (
                                SELECT 1 FROM pg_stat_activity
                                WHERE pid = %s AND wait_event_type = 'Lock'
                            )
                        ) AS is_waiting
                        """,
                        (conn2_pid, conn2_pid),
                    ).fetchone()
                    if row is not None and row["is_waiting"]:
                        conn2_contending.set()
                        return True
                await asyncio.sleep(0.01)
        raise AssertionError("Second connection never entered PostgreSQL lock contention.")

    res1, res2, contended = await asyncio.wait_for(
        asyncio.gather(
            _attach_first_on_conn1(),
            _attach_second_on_conn2(),
            _observe_lock_contention(),
        ),
        timeout=10.0,
    )
    assert (res1, res2, contended) == ("committed", "rejected_conflict", True)

    with ledger.connect() as mconn:
        g_row = mconn.execute(
            "SELECT account_id FROM lms.guardian_profiles WHERE id = %s", (g_id,)
        ).fetchone()
        assert g_row is not None and g_row["account_id"] == acc_g

        l_row = mconn.execute(
            "SELECT account_id FROM lms.learner_profiles WHERE id = %s", (l_id,)
        ).fetchone()
        assert l_row is not None and l_row["account_id"] == acc_l

        g_multi_row = mconn.execute(
            "SELECT account_id FROM lms.guardian_profiles WHERE id = %s", (g_multi_self,)
        ).fetchone()
        l_multi_row = mconn.execute(
            "SELECT account_id FROM lms.learner_profiles WHERE id = %s", (l_multi_self,)
        ).fetchone()
        assert g_multi_row is not None and g_multi_row["account_id"] == acc_multi
        assert l_multi_row is not None and l_multi_row["account_id"] == acc_multi

        g_comp_row = mconn.execute(
            "SELECT account_id FROM lms.guardian_profiles WHERE id = %s", (g_comp,)
        ).fetchone()
        assert g_comp_row is not None and g_comp_row["account_id"] == acc_comp_1

        acc_ev_row = mconn.execute(
            "SELECT account_id FROM lms.document_acceptances WHERE id = %s",
            (pre_acc_acceptance_id,),
        ).fetchone()
        assert acc_ev_row is not None and acc_ev_row["account_id"] == acc_g


@pytest.mark.anyio
async def test_adult_transition_and_unknown_age_authority_decisions(
    ledger: FixtureLedger,
    portal_factory: AsyncConnectionFactory,
) -> None:
    """Enforces the 18th-birthday boundary on existing childhood relationships and requires

    established age or explicit adult-authorization evidence (never expiry alone) when
    learner date_of_birth is unknown.
    """
    admin_acc, admin_supa = ledger.create_account(status="active", roles=("administrator",))
    admin_tok = ledger.create_session(account_id=admin_acc, supabase_user_id=admin_supa, aal="aal2")

    parent_acc, parent_supa = ledger.create_account(status="active", roles=("parent",))
    parent_tok = ledger.create_session(account_id=parent_acc, supabase_user_id=parent_supa)

    g_id = ledger.create_guardian_profile(account_id=parent_acc)
    l_adult = ledger.create_learner_profile(date_of_birth="2004-01-01")
    l_turning_18 = ledger.create_learner_profile(date_of_birth="2012-06-15")
    l_unknown = ledger.create_learner_profile(date_of_birth=None)
    l_unknown_adult_auth = ledger.create_learner_profile(date_of_birth=None)

    link_adult = ledger.create_guardian_learner_link(
        guardian_profile_id=g_id,
        learner_profile_id=l_adult,
        relationship="parent",
        status="pending_verification",
        can_access_records=False,
    )
    link_turning_18 = ledger.create_guardian_learner_link(
        guardian_profile_id=g_id,
        learner_profile_id=l_turning_18,
        relationship="parent",
        authority_scope="full_legal_guardian",
        status="verified",
        verified_by_account_id=admin_acc,
    )
    link_unknown = ledger.create_guardian_learner_link(
        guardian_profile_id=g_id,
        learner_profile_id=l_unknown,
        relationship="parent",
        status="pending_verification",
        can_access_records=False,
    )
    link_unknown_adult_auth = ledger.create_guardian_learner_link(
        guardian_profile_id=g_id,
        learner_profile_id=l_unknown_adult_auth,
        relationship="parent",
        status="pending_verification",
        can_access_records=False,
    )

    async with portal_factory() as conn:
        # 1. Adult learner verified without adult_learner_authorized + evidence fails
        async with conn.transaction():
            await _set_portal_context(
                conn, account_id=admin_acc, supabase_user_id=admin_supa, token_hash=admin_tok
            )
            with pytest.raises(CheckViolation) as exc_info1:
                await conn.execute(
                    """
                    SELECT lms.record_guardian_authority_decision(
                        p_link_id := %s,
                        p_decision := 'verified',
                        p_verification_method := 'government_id_review',
                        p_evidence_summary := 'Verification note',
                        p_can_access_records := true,
                        p_can_pickup := false,
                        p_can_authorize_medical := false
                    )
                    """,
                    (link_adult,),
                )
            assert "Adult learner requires adult_learner_authorized scope" in str(exc_info1.value)

        # 2. Adult learner with adult_learner_authorized and recorded evidence succeeds
        async with conn.transaction():
            await _set_portal_context(
                conn, account_id=admin_acc, supabase_user_id=admin_supa, token_hash=admin_tok
            )
            await conn.execute(
                """
                SELECT lms.record_guardian_authority_decision(
                    p_link_id := %s,
                    p_decision := 'verified',
                    p_verification_method := 'adult_consent_form',
                    p_evidence_summary := 'Adult learner signed authorization form',
                    p_authority_scope := 'adult_learner_authorized',
                    p_adult_authorization_evidence :=
                        'Signed adult representation consent form #A-104',
                    p_can_access_records := true,
                    p_can_pickup := false,
                    p_can_authorize_medical := false
                )
                """,
                (link_adult,),
            )

        # 3. Existing childhood relationship ceases on the 18th birthday until transitioned
        with ledger.connect() as mconn:
            mconn.execute(
                """
                UPDATE lms.learner_profiles
                SET date_of_birth = (CURRENT_DATE - interval '18 years')::date
                WHERE id = %s
                """,
                (l_turning_18,),
            )

        async with conn.transaction():
            await _set_portal_context(
                conn, account_id=parent_acc, supabase_user_id=parent_supa, token_hash=parent_tok
            )
            cur = await conn.execute(
                "SELECT id FROM lms.learner_profiles WHERE id = %s",
                (l_turning_18,),
            )
            assert await cur.fetchall() == []

        # Transitioning the childhood link to adult_learner_authorized with evidence restores access
        async with conn.transaction():
            await _set_portal_context(
                conn, account_id=admin_acc, supabase_user_id=admin_supa, token_hash=admin_tok
            )
            await conn.execute(
                """
                SELECT lms.record_guardian_authority_decision(
                    p_link_id := %s,
                    p_decision := 'verified',
                    p_verification_method := 'adult_transition_form',
                    p_evidence_summary :=
                        'Learner reached 18 and signed adult access authorization',
                    p_authority_scope := 'adult_learner_authorized',
                    p_adult_authorization_evidence :=
                        'Signed adult learner authorization #ADULT-18',
                    p_can_access_records := true,
                    p_can_pickup := false,
                    p_can_authorize_medical := false
                )
                """,
                (link_turning_18,),
            )

        async with conn.transaction():
            await _set_portal_context(
                conn, account_id=parent_acc, supabase_user_id=parent_supa, token_hash=parent_tok
            )
            cur = await conn.execute(
                "SELECT id FROM lms.learner_profiles WHERE id = %s",
                (l_turning_18,),
            )
            assert [r[0] for r in await cur.fetchall()] == [l_turning_18]

        # 4. Unknown-age learner with childhood scope fails without and WITH a future expires_at
        async with conn.transaction():
            await _set_portal_context(
                conn, account_id=admin_acc, supabase_user_id=admin_supa, token_hash=admin_tok
            )
            with pytest.raises(CheckViolation) as exc_info2:
                await conn.execute(
                    """
                    SELECT lms.record_guardian_authority_decision(
                        p_link_id := %s,
                        p_decision := 'verified',
                        p_verification_method := 'government_id_review',
                        p_evidence_summary := 'Attempt without age evidence',
                        p_can_access_records := true,
                        p_can_pickup := false,
                        p_can_authorize_medical := false
                    )
                    """,
                    (link_unknown,),
                )
            assert "date_of_birth is unknown" in str(exc_info2.value)

        async with conn.transaction():
            await _set_portal_context(
                conn, account_id=admin_acc, supabase_user_id=admin_supa, token_hash=admin_tok
            )
            with pytest.raises(CheckViolation) as exc_info3:
                await conn.execute(
                    """
                    SELECT lms.record_guardian_authority_decision(
                        p_link_id := %s,
                        p_decision := 'verified',
                        p_verification_method := 'provisional_custody_check',
                        p_evidence_summary :=
                            'Arbitrary expiry alone cannot establish minor age or adult consent',
                        p_expires_at := now() + interval '30 days',
                        p_can_access_records := true,
                        p_can_pickup := false,
                        p_can_authorize_medical := false
                    )
                    """,
                    (link_unknown,),
                )
            assert "date_of_birth is unknown" in str(exc_info3.value)

        # 5. Unknown-age learner succeeds with verified minor age OR adult authorization evidence
        async with conn.transaction():
            await _set_portal_context(
                conn, account_id=admin_acc, supabase_user_id=admin_supa, token_hash=admin_tok
            )
            await conn.execute(
                """
                SELECT lms.record_guardian_authority_decision(
                    p_link_id := %s,
                    p_decision := 'verified',
                    p_verification_method := 'birth_certificate_verified',
                    p_evidence_summary :=
                        'Birth certificate #BC-9921 established minor date of birth',
                    p_learner_date_of_birth := '2014-05-20'::date,
                    p_can_access_records := true,
                    p_can_pickup := false,
                    p_can_authorize_medical := false
                )
                """,
                (link_unknown,),
            )
            await conn.execute(
                """
                SELECT lms.record_guardian_authority_decision(
                    p_link_id := %s,
                    p_decision := 'verified',
                    p_verification_method := 'adult_consent_form',
                    p_evidence_summary :=
                        'Signed adult learner authorization recorded while DOB remains uncollected',
                    p_authority_scope := 'adult_learner_authorized',
                    p_adult_authorization_evidence :=
                        'Signed adult authorization form #AA-778',
                    p_can_access_records := true,
                    p_can_pickup := false,
                    p_can_authorize_medical := false
                )
                """,
                (link_unknown_adult_auth,),
            )

        async with conn.transaction():
            await _set_portal_context(
                conn, account_id=parent_acc, supabase_user_id=parent_supa, token_hash=parent_tok
            )
            cur = await conn.execute(
                "SELECT id FROM lms.learner_profiles WHERE id = ANY(%s) ORDER BY id",
                ([l_unknown, l_unknown_adult_auth],),
            )
            assert sorted([r[0] for r in await cur.fetchall()]) == sorted(
                [l_unknown, l_unknown_adult_auth]
            )


@pytest.mark.anyio
async def test_privileged_trigger_helpers_cannot_be_called_directly(
    portal_factory: AsyncConnectionFactory,
    api_factory: AsyncConnectionFactory,
) -> None:
    """Trigger functions have PUBLIC execute revoked and cannot be invoked by runtime roles."""
    trigger_ZeroArg_calls = (
        "SELECT lms.verify_document_version_integrity()",
        "SELECT lms.prevent_consent_purpose_semantic_change()",
        "SELECT lms.verify_document_acceptance_consistency()",
        "SELECT lms.on_guardian_consent_status_change()",
        "SELECT lms.on_guardian_consent_insert()",
        "SELECT lms.enforce_guardian_link_audit_path()",
        "SELECT lms.verify_guardian_consent_consistency()",
    )

    async with portal_factory() as conn:
        for statement in trigger_ZeroArg_calls:
            await _expect_error(conn, statement, sqlstate=INSUFFICIENT_PRIVILEGE)

    async with api_factory() as conn:
        for statement in trigger_ZeroArg_calls:
            await _expect_error(conn, statement, sqlstate=INSUFFICIENT_PRIVILEGE)
