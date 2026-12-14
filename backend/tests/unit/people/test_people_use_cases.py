"""Unit tests for the people, guardian authority, legal document, and consent use cases."""

from __future__ import annotations

import asyncio
import uuid
from datetime import UTC, date, datetime

import pytest

from app.modules.people.application.commands import (
    AttachAccountToGuardianUseCase,
    AttachAccountToLearnerUseCase,
    CreateGuardianProfileUseCase,
    CreateLearnerProfileUseCase,
    CreatePendingGuardianLearnerLinkUseCase,
    MatchApplicationToProfilesUseCase,
    RecordApplicationReviewDecisionUseCase,
    RecordGuardianAuthorityDecisionUseCase,
    RecordPortalConsentDecisionUseCase,
    RecordPortalDocumentAcceptanceUseCase,
    UpdateGuardianProfileUseCase,
    UpdateLearnerProfileUseCase,
    WithdrawPortalConsentUseCase,
)
from app.modules.people.application.errors import (
    ApplicationNotFoundError,
    DocumentVersionUnavailableError,
    FamilyConflictError,
    FamilyValidationError,
    ForbiddenFamilyOperationError,
    LegalDocumentNotFoundError,
)
from app.modules.people.application.ports import (
    CreateGuardianProfileInput,
    CreateLearnerProfileInput,
    CreatePendingLinkInput,
    PortalTxScope,
    RecordAuthorityDecisionInput,
    RecordPortalConsentDecisionInput,
    RecordPortalDocumentAcceptanceInput,
    UpdateGuardianProfileInput,
    UpdateLearnerProfileInput,
)
from app.modules.people.application.queries import (
    GetAuthorizedDocumentVersionUseCase,
    GetAuthorizedLearnerDetailUseCase,
    GetPortalConsentHistoryUseCase,
    GetPortalFamilyContextUseCase,
    GetPublishedLegalDocumentUseCase,
    ListPublishedLegalDocumentsUseCase,
)
from app.modules.people.domain.entities import ApplicationReviewDecision
from app.modules.people.domain.values import (
    AuthorityCheckDecision,
    ConsentDecisionStatus,
    GuardianAuthorityScope,
    GuardianAuthorityStatus,
    GuardianRelationship,
    InitialConsentDecisionStatus,
    LearnerGender,
    PreferredContactChannel,
)
from app.modules.people.infrastructure.in_memory import (
    DEFAULT_DECLARATION_VERSION_ID,
    InMemoryFamilyPortalRepository,
    InMemoryPublicLegalDocumentRepository,
)


def _make_scope(
    account_id: uuid.UUID | None = None,
    email: str = "admin@jjengacode.test",
    display_name: str = "Admin User",
) -> PortalTxScope:
    return PortalTxScope(
        account_id=account_id or uuid.uuid4(),
        supabase_user_id=uuid.uuid4(),
        session_token_hash="test-session-hash",
        account_email=email,
        account_display_name=display_name,
        request_id="req-unit-1",
    )


def test_public_legal_documents_list_and_lookup_keep_drafts_private() -> None:
    repo = InMemoryPublicLegalDocumentRepository()
    list_uc = ListPublishedLegalDocumentsUseCase(repo)
    get_uc = GetPublishedLegalDocumentUseCase(repo)

    docs = asyncio.run(list_uc.execute())
    assert len(docs) == 1
    assert docs[0].document.slug == "learner-enrolment-declaration"
    assert len(docs[0].active_version.content_sha256) == 64
    assert {p.code for p in docs[0].consent_purposes} == {
        "app_processing",
        "learning_feedback",
    }

    found = asyncio.run(get_uc.execute("learner-enrolment-declaration"))
    assert found.active_version.id == DEFAULT_DECLARATION_VERSION_ID

    with pytest.raises(DocumentVersionUnavailableError) as unavailable_err:
        asyncio.run(get_uc.execute("terms-of-service"))
    assert unavailable_err.value.is_required is True

    with pytest.raises(LegalDocumentNotFoundError):
        asyncio.run(get_uc.execute("nonexistent-document"))


def test_admin_profile_creation_updates_authority_verification_and_account_attachment() -> None:
    repo = InMemoryFamilyPortalRepository()
    admin_scope = _make_scope()

    guardian = asyncio.run(
        CreateGuardianProfileUseCase(repo).execute(
            admin_scope,
            CreateGuardianProfileInput(
                first_name="Wanjiku",
                last_name="Kamau",
                email="wanjiku@example.test",
                phone="+254711223344",
                alternative_phone=None,
                preferred_contact_channel=PreferredContactChannel.WHATSAPP,
                identity_verified=True,
                notes="Verified national ID",
            ),
        )
    )
    assert guardian.account_id is None
    assert guardian.identity_verified is True
    assert guardian.verified_by_account_id == admin_scope.account_id

    # Update requires audit notes >= 5 chars and at least one changed field
    with pytest.raises(FamilyValidationError):
        asyncio.run(
            UpdateGuardianProfileUseCase(repo).execute(
                admin_scope,
                UpdateGuardianProfileInput(guardian_id=guardian.id, audit_notes="ok"),
            )
        )
    with pytest.raises(FamilyValidationError):
        asyncio.run(
            UpdateGuardianProfileUseCase(repo).execute(
                admin_scope,
                UpdateGuardianProfileInput(
                    guardian_id=guardian.id,
                    audit_notes="Valid audit notes but no fields",
                ),
            )
        )

    updated_guardian = asyncio.run(
        UpdateGuardianProfileUseCase(repo).execute(
            admin_scope,
            UpdateGuardianProfileInput(
                guardian_id=guardian.id,
                audit_notes="Updated guardian phone number from admissions call",
                phone="+254799887766",
            ),
        )
    )
    assert updated_guardian.phone == "+254799887766"

    # Create learner without date_of_birth first to test unknown-age verification rejection
    learner_unknown_age = asyncio.run(
        CreateLearnerProfileUseCase(repo).execute(
            admin_scope,
            CreateLearnerProfileInput(
                first_name="Baraka",
                last_name="Kamau",
                preferred_name="Barry",
                date_of_birth=None,
                gender=LearnerGender.MALE,
            ),
        )
    )
    updated_learner = asyncio.run(
        UpdateLearnerProfileUseCase(repo).execute(
            admin_scope,
            UpdateLearnerProfileInput(
                learner_id=learner_unknown_age.id,
                audit_notes="Added support notes",
                support_needs_notes="Prefers front-row seating",
            ),
        )
    )
    assert updated_learner.support_needs_notes == "Prefers front-row seating"

    link = asyncio.run(
        CreatePendingGuardianLearnerLinkUseCase(repo).execute(
            admin_scope,
            CreatePendingLinkInput(
                guardian_profile_id=guardian.id,
                learner_profile_id=learner_unknown_age.id,
                relationship=GuardianRelationship.PARENT,
                authority_scope=GuardianAuthorityScope.FULL_LEGAL_GUARDIAN,
                is_primary_contact=True,
            ),
        )
    )
    assert link.status == GuardianAuthorityStatus.PENDING_VERIFICATION
    assert link.can_access_records is False

    # Childhood scope cannot be verified when learner date_of_birth is unknown
    with pytest.raises(FamilyValidationError, match="date_of_birth is unknown"):
        asyncio.run(
            RecordGuardianAuthorityDecisionUseCase(repo).execute(
                admin_scope,
                RecordAuthorityDecisionInput(
                    link_id=link.id,
                    decision=AuthorityCheckDecision.VERIFIED,
                    verification_method="birth_certificate",
                    evidence_summary="Reviewed birth certificate copy",
                    can_access_records=False,
                    can_pickup=False,
                    can_authorize_medical=False,
                ),
            )
        )

    # Supplying minor date_of_birth during verification succeeds
    verified_link, check = asyncio.run(
        RecordGuardianAuthorityDecisionUseCase(repo).execute(
            admin_scope,
            RecordAuthorityDecisionInput(
                link_id=link.id,
                decision=AuthorityCheckDecision.VERIFIED,
                verification_method="birth_certificate",
                evidence_summary="Reviewed birth certificate showing minor DOB",
                learner_date_of_birth=date(2014, 5, 10),
                can_access_records=True,
                can_pickup=True,
                can_authorize_medical=False,
            ),
        )
    )
    assert verified_link.status == GuardianAuthorityStatus.VERIFIED
    assert verified_link.can_access_records is True
    assert check.decision == AuthorityCheckDecision.VERIFIED

    # Attach parent account and verify child cannot share the same account
    parent_account_id = uuid.uuid4()
    attached_guardian = asyncio.run(
        AttachAccountToGuardianUseCase(repo).execute(
            admin_scope,
            guardian_id=guardian.id,
            account_id=parent_account_id,
            assignment_notes="Verified parent account attachment",
        )
    )
    assert attached_guardian.account_id == parent_account_id

    with pytest.raises(FamilyValidationError):
        asyncio.run(
            AttachAccountToLearnerUseCase(repo).execute(
                admin_scope,
                learner_id=learner_unknown_age.id,
                account_id=parent_account_id,
                assignment_notes="Attempt to share parent account with child",
            )
        )

    # Match application to guardian and learner profiles
    app_id = uuid.uuid4()
    match = asyncio.run(
        MatchApplicationToProfilesUseCase(repo).execute(
            admin_scope,
            application_id=app_id,
            guardian_profile_id=guardian.id,
            learner_profile_id=learner_unknown_age.id,
            matching_notes="Matched application to verified family profiles",
        )
    )
    assert match.application_id == app_id
    assert match.admitted_at is None


def test_parent_portal_self_service_consent_grant_withdrawal_and_renewal() -> None:
    repo = InMemoryFamilyPortalRepository()
    admin_scope = _make_scope()
    parent_account_id = uuid.uuid4()
    parent_scope = _make_scope(
        account_id=parent_account_id,
        email="wanjiku@example.test",
        display_name="Wanjiku Kamau",
    )

    guardian = asyncio.run(
        CreateGuardianProfileUseCase(repo).execute(
            admin_scope,
            CreateGuardianProfileInput(
                first_name="Wanjiku",
                last_name="Kamau",
                email="wanjiku@example.test",
                phone="+254711223344",
                alternative_phone=None,
                preferred_contact_channel=PreferredContactChannel.EMAIL,
                identity_verified=True,
            ),
        )
    )
    learner = asyncio.run(
        CreateLearnerProfileUseCase(repo).execute(
            admin_scope,
            CreateLearnerProfileInput(
                first_name="Amani",
                last_name="Kamau",
                date_of_birth=date(2015, 6, 15),
            ),
        )
    )
    link = asyncio.run(
        CreatePendingGuardianLearnerLinkUseCase(repo).execute(
            admin_scope,
            CreatePendingLinkInput(
                guardian_profile_id=guardian.id,
                learner_profile_id=learner.id,
                relationship=GuardianRelationship.PARENT,
            ),
        )
    )
    asyncio.run(
        AttachAccountToGuardianUseCase(repo).execute(
            admin_scope,
            guardian_id=guardian.id,
            account_id=parent_account_id,
            assignment_notes="Attach parent login account",
        )
    )

    # While relationship is still pending_verification, parent cannot access learner
    # detail or grant consent.
    family_ctx_pending = asyncio.run(GetPortalFamilyContextUseCase(repo).execute(parent_scope))
    assert family_ctx_pending.guardian_profile is not None
    assert len(family_ctx_pending.authorized_learners) == 0

    with pytest.raises(ForbiddenFamilyOperationError):
        asyncio.run(
            RecordPortalConsentDecisionUseCase(repo).execute(
                parent_scope,
                RecordPortalConsentDecisionInput(
                    learner_profile_id=learner.id,
                    purpose_code="app_processing",
                    document_version_id=DEFAULT_DECLARATION_VERSION_ID,
                    status=InitialConsentDecisionStatus.GRANTED,
                ),
            )
        )

    # Verify relationship
    asyncio.run(
        RecordGuardianAuthorityDecisionUseCase(repo).execute(
            admin_scope,
            RecordAuthorityDecisionInput(
                link_id=link.id,
                decision=AuthorityCheckDecision.VERIFIED,
                verification_method="id_and_birth_cert",
                evidence_summary="Verified parent ID and child birth certificate",
                can_access_records=True,
                can_pickup=False,
                can_authorize_medical=False,
            ),
        )
    )

    # Now parent sees authorized learner and can record document acceptance and consent
    family_ctx = asyncio.run(GetPortalFamilyContextUseCase(repo).execute(parent_scope))
    assert len(family_ctx.authorized_learners) == 1
    learner_detail = asyncio.run(
        GetAuthorizedLearnerDetailUseCase(repo).execute(parent_scope, learner.id)
    )
    assert learner_detail.profile.id == learner.id

    acceptance = asyncio.run(
        RecordPortalDocumentAcceptanceUseCase(repo).execute(
            parent_scope,
            RecordPortalDocumentAcceptanceInput(
                document_version_id=DEFAULT_DECLARATION_VERSION_ID,
                document_slug="learner-enrolment-declaration",
            ),
        )
    )
    assert acceptance.guardian_profile_id == guardian.id

    doc, ver = asyncio.run(
        GetAuthorizedDocumentVersionUseCase(repo).execute(
            parent_scope, DEFAULT_DECLARATION_VERSION_ID
        )
    )
    assert doc.slug == "learner-enrolment-declaration"
    assert ver.id == DEFAULT_DECLARATION_VERSION_ID

    consent = asyncio.run(
        RecordPortalConsentDecisionUseCase(repo).execute(
            parent_scope,
            RecordPortalConsentDecisionInput(
                learner_profile_id=learner.id,
                purpose_code="app_processing",
                document_version_id=DEFAULT_DECLARATION_VERSION_ID,
                status=InitialConsentDecisionStatus.GRANTED,
            ),
        )
    )
    assert consent.status == ConsentDecisionStatus.GRANTED
    assert len(consent.events) == 1

    # Duplicate active grant for same learner & purpose is rejected with 409 conflict
    with pytest.raises(FamilyConflictError):
        asyncio.run(
            RecordPortalConsentDecisionUseCase(repo).execute(
                parent_scope,
                RecordPortalConsentDecisionInput(
                    learner_profile_id=learner.id,
                    purpose_code="app_processing",
                    document_version_id=DEFAULT_DECLARATION_VERSION_ID,
                    status=InitialConsentDecisionStatus.GRANTED,
                ),
            )
        )

    # Withdraw without reason
    withdrawn = asyncio.run(
        WithdrawPortalConsentUseCase(repo).execute(
            parent_scope,
            consent_id=consent.id,
            withdrawal_reason=None,
        )
    )
    assert withdrawn.status == ConsentDecisionStatus.WITHDRAWN
    assert withdrawn.withdrawn_at is not None
    assert withdrawn.withdrawal_reason is None
    assert len(withdrawn.events) == 2

    # Renewed grant after withdrawal succeeds as a new consent record
    renewed = asyncio.run(
        RecordPortalConsentDecisionUseCase(repo).execute(
            parent_scope,
            RecordPortalConsentDecisionInput(
                learner_profile_id=learner.id,
                purpose_code="app_processing",
                document_version_id=DEFAULT_DECLARATION_VERSION_ID,
                status=InitialConsentDecisionStatus.GRANTED,
            ),
        )
    )
    assert renewed.id != consent.id
    assert renewed.status == ConsentDecisionStatus.GRANTED

    history = asyncio.run(GetPortalConsentHistoryUseCase(repo).execute(parent_scope))
    assert len(history.document_acceptances) == 1
    assert len(history.consents) == 2


def test_mutation_idempotency_replay_and_conflict() -> None:
    repo = InMemoryFamilyPortalRepository()
    admin_scope = _make_scope()
    idem_key = uuid.uuid4()

    # 1. create_guardian_profile
    input1 = CreateGuardianProfileInput(
        first_name="Alice",
        last_name="Doe",
        email="alice@test.local",
        preferred_contact_channel=PreferredContactChannel.EMAIL,
        identity_verified=False,
        idempotency_key=idem_key,
    )
    g1 = asyncio.run(CreateGuardianProfileUseCase(repo).execute(admin_scope, input1))
    # Idempotent replay
    g1_replay = asyncio.run(CreateGuardianProfileUseCase(repo).execute(admin_scope, input1))
    assert g1_replay.id == g1.id

    # Conflict with different payload
    input1_conflict = CreateGuardianProfileInput(
        first_name="Alice",
        last_name="Different",
        email="alice@test.local",
        preferred_contact_channel=PreferredContactChannel.EMAIL,
        identity_verified=False,
        idempotency_key=idem_key,
    )
    with pytest.raises(FamilyConflictError):
        asyncio.run(CreateGuardianProfileUseCase(repo).execute(admin_scope, input1_conflict))

    # 2. create_learner_profile
    learner_idem_key = uuid.uuid4()
    l_input = CreateLearnerProfileInput(
        first_name="Bob",
        last_name="Doe",
        date_of_birth=date(2015, 6, 1),
        gender=LearnerGender.MALE,
        idempotency_key=learner_idem_key,
    )
    l1 = asyncio.run(CreateLearnerProfileUseCase(repo).execute(admin_scope, l_input))
    l1_replay = asyncio.run(CreateLearnerProfileUseCase(repo).execute(admin_scope, l_input))
    assert l1_replay.id == l1.id

    l_input_conflict = CreateLearnerProfileInput(
        first_name="Bobby",
        last_name="Doe",
        date_of_birth=date(2015, 6, 1),
        gender=LearnerGender.MALE,
        idempotency_key=learner_idem_key,
    )
    with pytest.raises(FamilyConflictError):
        asyncio.run(CreateLearnerProfileUseCase(repo).execute(admin_scope, l_input_conflict))

    # 3. create_pending_guardian_learner_link
    link_idem_key = uuid.uuid4()
    link_input = CreatePendingLinkInput(
        guardian_profile_id=g1.id,
        learner_profile_id=l1.id,
        relationship=GuardianRelationship.PARENT,
        authority_scope=GuardianAuthorityScope.FULL_LEGAL_GUARDIAN,
        is_primary_contact=True,
        idempotency_key=link_idem_key,
    )
    link1 = asyncio.run(
        CreatePendingGuardianLearnerLinkUseCase(repo).execute(admin_scope, link_input)
    )
    link1_replay = asyncio.run(
        CreatePendingGuardianLearnerLinkUseCase(repo).execute(admin_scope, link_input)
    )
    assert link1_replay.id == link1.id

    link_conflict = CreatePendingLinkInput(
        guardian_profile_id=g1.id,
        learner_profile_id=l1.id,
        relationship=GuardianRelationship.GUARDIAN,
        authority_scope=GuardianAuthorityScope.FULL_LEGAL_GUARDIAN,
        is_primary_contact=True,
        idempotency_key=link_idem_key,
    )
    with pytest.raises(FamilyConflictError):
        asyncio.run(
            CreatePendingGuardianLearnerLinkUseCase(repo).execute(admin_scope, link_conflict)
        )

    # 4. record_guardian_authority_decision
    dec_idem_key = uuid.uuid4()
    dec_input = RecordAuthorityDecisionInput(
        link_id=link1.id,
        decision=AuthorityCheckDecision.VERIFIED,
        verification_method="id_verification",
        evidence_summary="Verified national ID and birth cert",
        can_access_records=True,
        idempotency_key=dec_idem_key,
        can_pickup=False,
        can_authorize_medical=False,
    )
    link_dec, check = asyncio.run(
        RecordGuardianAuthorityDecisionUseCase(repo).execute(admin_scope, dec_input)
    )
    link_dec_replay, check_replay = asyncio.run(
        RecordGuardianAuthorityDecisionUseCase(repo).execute(admin_scope, dec_input)
    )
    assert link_dec_replay.id == link_dec.id
    assert check_replay.id == check.id

    dec_conflict = RecordAuthorityDecisionInput(
        link_id=link1.id,
        decision=AuthorityCheckDecision.REJECTED,
        verification_method="id_verification",
        evidence_summary="Rejected documents",
        idempotency_key=dec_idem_key,
    )
    with pytest.raises(FamilyConflictError):
        asyncio.run(RecordGuardianAuthorityDecisionUseCase(repo).execute(admin_scope, dec_conflict))

    # Attach guardian to an account so we can test portal acceptance & consent
    parent_scope = _make_scope(email="alice@test.local", display_name="Alice Doe")
    repo.known_active_account_ids = {parent_scope.account_id}
    asyncio.run(
        AttachAccountToGuardianUseCase(repo).execute(
            admin_scope,
            guardian_id=g1.id,
            account_id=parent_scope.account_id,
            assignment_notes="Verified parent sign-in",
        )
    )

    # 5. record_portal_document_acceptance
    acc_idem_key = uuid.uuid4()
    acc_input = RecordPortalDocumentAcceptanceInput(
        document_version_id=DEFAULT_DECLARATION_VERSION_ID,
        document_slug="learner-enrolment-declaration",
        idempotency_key=acc_idem_key,
    )
    acc1 = asyncio.run(RecordPortalDocumentAcceptanceUseCase(repo).execute(parent_scope, acc_input))
    acc1_replay = asyncio.run(
        RecordPortalDocumentAcceptanceUseCase(repo).execute(parent_scope, acc_input)
    )
    assert acc1_replay.id == acc1.id

    acc_conflict = RecordPortalDocumentAcceptanceInput(
        document_version_id=DEFAULT_DECLARATION_VERSION_ID,
        document_slug=None,
        signer_name="Different Signer",
        idempotency_key=acc_idem_key,
    )
    with pytest.raises(FamilyConflictError):
        asyncio.run(RecordPortalDocumentAcceptanceUseCase(repo).execute(parent_scope, acc_conflict))

    # 6. record_portal_consent_decision
    con_idem_key = uuid.uuid4()
    con_input = RecordPortalConsentDecisionInput(
        learner_profile_id=l1.id,
        purpose_code="app_processing",
        document_version_id=DEFAULT_DECLARATION_VERSION_ID,
        status=InitialConsentDecisionStatus.GRANTED,
        idempotency_key=con_idem_key,
    )
    con1 = asyncio.run(RecordPortalConsentDecisionUseCase(repo).execute(parent_scope, con_input))
    con1_replay = asyncio.run(
        RecordPortalConsentDecisionUseCase(repo).execute(parent_scope, con_input)
    )
    assert con1_replay.id == con1.id

    con_conflict = RecordPortalConsentDecisionInput(
        learner_profile_id=l1.id,
        purpose_code="app_processing",
        document_version_id=DEFAULT_DECLARATION_VERSION_ID,
        status=InitialConsentDecisionStatus.DENIED,
        idempotency_key=con_idem_key,
    )
    with pytest.raises(FamilyConflictError):
        asyncio.run(RecordPortalConsentDecisionUseCase(repo).execute(parent_scope, con_conflict))


def test_optimistic_update_preconditions() -> None:
    repo = InMemoryFamilyPortalRepository()
    admin_scope = _make_scope()

    # Create guardian
    g = asyncio.run(
        CreateGuardianProfileUseCase(repo).execute(
            admin_scope,
            CreateGuardianProfileInput(
                first_name="Jane",
                last_name="Smith",
                email="jane@example.com",
                preferred_contact_channel=PreferredContactChannel.EMAIL,
                identity_verified=False,
            ),
        )
    )

    # Stale expected_updated_at causes FamilyConflictError
    stale_datetime = datetime(2020, 1, 1, tzinfo=UTC)

    with pytest.raises(FamilyConflictError):
        asyncio.run(
            UpdateGuardianProfileUseCase(repo).execute(
                admin_scope,
                UpdateGuardianProfileInput(
                    guardian_id=g.id,
                    audit_notes="Attempted update with stale timestamp",
                    first_name="Janet",
                    expected_updated_at=stale_datetime,
                ),
            )
        )

    # Correct expected_updated_at succeeds
    updated_g = asyncio.run(
        UpdateGuardianProfileUseCase(repo).execute(
            admin_scope,
            UpdateGuardianProfileInput(
                guardian_id=g.id,
                audit_notes="Updating guardian first name",
                first_name="Janet",
                expected_updated_at=g.updated_at,
            ),
        )
    )
    assert updated_g.first_name == "Janet"

    # Create learner
    learner = asyncio.run(
        CreateLearnerProfileUseCase(repo).execute(
            admin_scope,
            CreateLearnerProfileInput(
                first_name="Leo",
                last_name="Smith",
                date_of_birth=date(2016, 2, 2),
                gender=LearnerGender.MALE,
            ),
        )
    )

    # Stale expected_updated_at causes FamilyConflictError
    with pytest.raises(FamilyConflictError):
        asyncio.run(
            UpdateLearnerProfileUseCase(repo).execute(
                admin_scope,
                UpdateLearnerProfileInput(
                    learner_id=learner.id,
                    audit_notes="Attempted update with stale timestamp",
                    first_name="Leonard",
                    expected_updated_at=stale_datetime,
                ),
            )
        )

    # Correct expected_updated_at succeeds
    updated_l = asyncio.run(
        UpdateLearnerProfileUseCase(repo).execute(
            admin_scope,
            UpdateLearnerProfileInput(
                learner_id=learner.id,
                audit_notes="Updating learner first name",
                first_name="Leonard",
                expected_updated_at=learner.updated_at,
            ),
        )
    )
    assert updated_l.first_name == "Leonard"

    # Link & authority decision with expected_status
    link = asyncio.run(
        CreatePendingGuardianLearnerLinkUseCase(repo).execute(
            admin_scope,
            CreatePendingLinkInput(
                guardian_profile_id=g.id,
                learner_profile_id=learner.id,
                relationship=GuardianRelationship.PARENT,
                authority_scope=GuardianAuthorityScope.FULL_LEGAL_GUARDIAN,
            ),
        )
    )
    assert link.status == GuardianAuthorityStatus.PENDING_VERIFICATION

    # If expecting VERIFIED but status is PENDING_VERIFICATION -> FamilyConflictError
    with pytest.raises(FamilyConflictError):
        asyncio.run(
            RecordGuardianAuthorityDecisionUseCase(repo).execute(
                admin_scope,
                RecordAuthorityDecisionInput(
                    link_id=link.id,
                    decision=AuthorityCheckDecision.VERIFIED,
                    verification_method="id_doc",
                    evidence_summary="Verified",
                    expected_status=GuardianAuthorityStatus.VERIFIED,
                    can_access_records=False,
                    can_pickup=False,
                    can_authorize_medical=False,
                ),
            )
        )

    # If expecting PENDING_VERIFICATION -> succeeds
    verified_link, _ = asyncio.run(
        RecordGuardianAuthorityDecisionUseCase(repo).execute(
            admin_scope,
            RecordAuthorityDecisionInput(
                link_id=link.id,
                decision=AuthorityCheckDecision.VERIFIED,
                verification_method="id_doc",
                evidence_summary="Verified",
                expected_status=GuardianAuthorityStatus.PENDING_VERIFICATION,
                can_access_records=False,
                can_pickup=False,
                can_authorize_medical=False,
            ),
        )
    )
    assert verified_link.status == GuardianAuthorityStatus.VERIFIED


def test_repeated_consent_withdrawal_is_idempotent() -> None:
    repo = InMemoryFamilyPortalRepository()
    admin_scope = _make_scope()
    parent_scope = _make_scope(email="parent@test.local")
    repo.known_active_account_ids = {parent_scope.account_id}

    g = asyncio.run(
        CreateGuardianProfileUseCase(repo).execute(
            admin_scope,
            CreateGuardianProfileInput(
                first_name="Pat",
                last_name="Parent",
                email="parent@test.local",
                preferred_contact_channel=PreferredContactChannel.EMAIL,
                identity_verified=True,
            ),
        )
    )
    asyncio.run(
        AttachAccountToGuardianUseCase(repo).execute(
            admin_scope,
            guardian_id=g.id,
            account_id=parent_scope.account_id,
            assignment_notes="Parent sign-in",
        )
    )
    learner = asyncio.run(
        CreateLearnerProfileUseCase(repo).execute(
            admin_scope,
            CreateLearnerProfileInput(
                first_name="Chris",
                last_name="Parent",
                date_of_birth=date(2014, 1, 1),
                gender=LearnerGender.NON_BINARY,
            ),
        )
    )
    link = asyncio.run(
        CreatePendingGuardianLearnerLinkUseCase(repo).execute(
            admin_scope,
            CreatePendingLinkInput(
                guardian_profile_id=g.id,
                learner_profile_id=learner.id,
                relationship=GuardianRelationship.GUARDIAN,
                authority_scope=GuardianAuthorityScope.FULL_LEGAL_GUARDIAN,
            ),
        )
    )
    asyncio.run(
        RecordGuardianAuthorityDecisionUseCase(repo).execute(
            admin_scope,
            RecordAuthorityDecisionInput(
                link_id=link.id,
                decision=AuthorityCheckDecision.VERIFIED,
                verification_method="id_check",
                evidence_summary="Verified authority",
                can_access_records=True,
                can_pickup=False,
                can_authorize_medical=False,
            ),
        )
    )

    consent = asyncio.run(
        RecordPortalConsentDecisionUseCase(repo).execute(
            parent_scope,
            RecordPortalConsentDecisionInput(
                learner_profile_id=learner.id,
                purpose_code="app_processing",
                document_version_id=DEFAULT_DECLARATION_VERSION_ID,
                status=InitialConsentDecisionStatus.GRANTED,
            ),
        )
    )
    assert consent.status == ConsentDecisionStatus.GRANTED
    assert len(consent.events) == 1

    # First withdrawal
    w1 = asyncio.run(
        WithdrawPortalConsentUseCase(repo).execute(
            parent_scope,
            consent_id=consent.id,
            withdrawal_reason="Reason 1",
        )
    )
    assert w1.status == ConsentDecisionStatus.WITHDRAWN
    assert len(w1.events) == 2

    # Second withdrawal is safe and idempotent without error or extra event
    w2 = asyncio.run(
        WithdrawPortalConsentUseCase(repo).execute(
            parent_scope,
            consent_id=consent.id,
            withdrawal_reason="Reason 2",
        )
    )
    assert w2.status == ConsentDecisionStatus.WITHDRAWN
    assert len(w2.events) == 2


def test_application_profile_matching_use_case() -> None:
    repo = InMemoryFamilyPortalRepository()
    admin_scope = _make_scope()

    g = asyncio.run(
        CreateGuardianProfileUseCase(repo).execute(
            admin_scope,
            CreateGuardianProfileInput(
                first_name="Mary",
                last_name="Public",
                email="mary@test.local",
                preferred_contact_channel=PreferredContactChannel.EMAIL,
                identity_verified=False,
            ),
        )
    )
    learner = asyncio.run(
        CreateLearnerProfileUseCase(repo).execute(
            admin_scope,
            CreateLearnerProfileInput(
                first_name="Max",
                last_name="Public",
                date_of_birth=date(2013, 5, 5),
                gender=LearnerGender.FEMALE,
            ),
        )
    )
    asyncio.run(
        CreatePendingGuardianLearnerLinkUseCase(repo).execute(
            admin_scope,
            CreatePendingLinkInput(
                guardian_profile_id=g.id,
                learner_profile_id=learner.id,
                relationship=GuardianRelationship.PARENT,
                authority_scope=GuardianAuthorityScope.FULL_LEGAL_GUARDIAN,
            ),
        )
    )

    app_id = uuid.uuid4()
    match1 = asyncio.run(
        MatchApplicationToProfilesUseCase(repo).execute(
            admin_scope,
            application_id=app_id,
            guardian_profile_id=g.id,
            learner_profile_id=learner.id,
            matching_notes="Match from review",
        )
    )
    assert match1.application_id == app_id
    assert match1.guardian_profile_id == g.id
    assert match1.learner_profile_id == learner.id
    assert match1.admitted_at is None

    # Idempotent re-matching with same profiles
    match_replay = asyncio.run(
        MatchApplicationToProfilesUseCase(repo).execute(
            admin_scope,
            application_id=app_id,
            guardian_profile_id=g.id,
            learner_profile_id=learner.id,
            matching_notes="Re-match attempt",
        )
    )
    assert match_replay.application_id == app_id

    # Conflicting match with different guardian who also has a relationship to learner
    other_g = asyncio.run(
        CreateGuardianProfileUseCase(repo).execute(
            admin_scope,
            CreateGuardianProfileInput(
                first_name="Other",
                last_name="Guardian",
                email="other@test.local",
                preferred_contact_channel=PreferredContactChannel.EMAIL,
                identity_verified=False,
            ),
        )
    )
    asyncio.run(
        CreatePendingGuardianLearnerLinkUseCase(repo).execute(
            admin_scope,
            CreatePendingLinkInput(
                guardian_profile_id=other_g.id,
                learner_profile_id=learner.id,
                relationship=GuardianRelationship.GUARDIAN,
                authority_scope=GuardianAuthorityScope.FULL_LEGAL_GUARDIAN,
            ),
        )
    )
    with pytest.raises(FamilyConflictError):
        asyncio.run(
            MatchApplicationToProfilesUseCase(repo).execute(
                admin_scope,
                application_id=app_id,
                guardian_profile_id=other_g.id,
                learner_profile_id=learner.id,
                matching_notes="Conflicting match",
            )
        )


def _seed_inbox_application(repo: InMemoryFamilyPortalRepository) -> uuid.UUID:
    app_id = uuid.uuid4()
    repo.applications[app_id] = {
        "id": app_id,
        "reference": "JJ-REVIEW-001",
        "program_id": uuid.uuid4(),
        "program_title": "Junior Coders",
        "guardian_name": "Mary Public",
        "guardian_email": "mary@test.local",
        "guardian_phone": None,
        "guardian_relationship": "parent",
        "learner_name": "Max Public",
        "learner_age_years": 12,
        "status": "submitted",
        "submitted_at": datetime(2026, 11, 20, 9, 0, tzinfo=UTC),
    }
    return app_id


def _match_family(
    repo: InMemoryFamilyPortalRepository, scope: PortalTxScope, app_id: uuid.UUID
) -> None:
    g = asyncio.run(
        CreateGuardianProfileUseCase(repo).execute(
            scope,
            CreateGuardianProfileInput(
                first_name="Mary",
                last_name="Public",
                email="mary@test.local",
                preferred_contact_channel=PreferredContactChannel.EMAIL,
                identity_verified=False,
            ),
        )
    )
    learner = asyncio.run(
        CreateLearnerProfileUseCase(repo).execute(
            scope,
            CreateLearnerProfileInput(
                first_name="Max",
                last_name="Public",
                date_of_birth=date(2014, 3, 3),
                gender=LearnerGender.MALE,
            ),
        )
    )
    asyncio.run(
        CreatePendingGuardianLearnerLinkUseCase(repo).execute(
            scope,
            CreatePendingLinkInput(
                guardian_profile_id=g.id,
                learner_profile_id=learner.id,
                relationship=GuardianRelationship.PARENT,
                authority_scope=GuardianAuthorityScope.FULL_LEGAL_GUARDIAN,
            ),
        )
    )
    asyncio.run(
        MatchApplicationToProfilesUseCase(repo).execute(
            scope,
            application_id=app_id,
            guardian_profile_id=g.id,
            learner_profile_id=learner.id,
            matching_notes="Matched before admissions review",
        )
    )


def _review(
    repo: InMemoryFamilyPortalRepository,
    scope: PortalTxScope,
    app_id: uuid.UUID,
    decision: str,
    expected: str,
    notes: str = "Reviewed submission evidence",
) -> ApplicationReviewDecision:
    return asyncio.run(
        RecordApplicationReviewDecisionUseCase(repo).execute(
            scope,
            application_id=app_id,
            decision=decision,
            expected_status=expected,
            decision_notes=notes,
        )
    )


def test_review_decision_validates_input_before_touching_storage() -> None:
    repo = InMemoryFamilyPortalRepository()
    scope = _make_scope()
    app_id = _seed_inbox_application(repo)

    with pytest.raises(FamilyValidationError):
        _review(repo, scope, app_id, "submitted", "submitted")
    with pytest.raises(FamilyValidationError):
        _review(repo, scope, app_id, "under_review", "submitted", notes="   ok  ")
    with pytest.raises(ApplicationNotFoundError):
        _review(repo, scope, uuid.uuid4(), "under_review", "submitted")
    assert repo.applications[app_id]["status"] == "submitted"


def test_review_decision_moves_through_review_and_approval_never_enrols() -> None:
    repo = InMemoryFamilyPortalRepository()
    scope = _make_scope()
    app_id = _seed_inbox_application(repo)

    under_review = _review(repo, scope, app_id, "under_review", "submitted")
    assert under_review.status == "under_review"
    assert under_review.admitted_at is None

    # Approval requires both profiles matched first.
    with pytest.raises(FamilyValidationError, match="matched guardian and learner"):
        _review(repo, scope, app_id, "approved", "under_review")
    assert repo.applications[app_id]["status"] == "under_review"

    _match_family(repo, scope, app_id)
    approved = _review(
        repo, scope, app_id, "approved", "under_review", notes="Seat confirmed by panel"
    )
    assert approved.status == "approved"
    assert approved.admitted_at is not None

    # Replaying the same decision is safe and adds no history.
    replay = _review(repo, scope, app_id, "approved", "approved")
    assert replay.admitted_at == approved.admitted_at

    detail = asyncio.run(repo.get_admin_application_detail(scope, app_id))
    assert detail is not None
    assert detail.summary.status == "approved"
    assert detail.admitted_at == approved.admitted_at
    assert detail.reviewed_at is not None
    assert [(e.from_status, e.to_status) for e in detail.review_history] == [
        ("under_review", "approved"),
        ("submitted", "under_review"),
    ]
    assert detail.review_history[0].notes == "Seat confirmed by panel"
    assert detail.review_history[0].actor_account_id == scope.account_id


def test_review_decision_rejects_stale_status_and_clears_admission() -> None:
    repo = InMemoryFamilyPortalRepository()
    scope = _make_scope()
    app_id = _seed_inbox_application(repo)
    _match_family(repo, scope, app_id)
    _review(repo, scope, app_id, "approved", "submitted")

    with pytest.raises(FamilyConflictError, match="conflict"):
        _review(repo, scope, app_id, "rejected", "under_review")

    rejected = _review(repo, scope, app_id, "rejected", "approved", notes="Placement offer revoked")
    assert rejected.status == "rejected"
    assert rejected.admitted_at is None


def test_withdrawn_application_is_closed_to_further_decisions() -> None:
    repo = InMemoryFamilyPortalRepository()
    scope = _make_scope()
    app_id = _seed_inbox_application(repo)
    withdrawn = _review(
        repo, scope, app_id, "withdrawn", "submitted", notes="Family withdrew by email"
    )
    assert withdrawn.status == "withdrawn"

    with pytest.raises(FamilyValidationError, match="closed"):
        _review(repo, scope, app_id, "under_review", "withdrawn")
    # Replaying the withdrawal itself is still a harmless no-op.
    assert _review(repo, scope, app_id, "withdrawn", "withdrawn").status == "withdrawn"
