"""In-memory persistence adapters for the people, guardian authority, and consent module.

Used for unit tests and in-memory FastAPI test runs when no database URL is configured.
Mirrors the PostgreSQL schema invariants, 18th-birthday boundary rules, and seeded legal documents.
"""

from __future__ import annotations

import hashlib
import json
import uuid
from dataclasses import replace
from datetime import UTC, date, datetime
from typing import Any, cast

from app.modules.people.application.errors import (
    AccountAttachmentTargetNotFoundError,
    ApplicationNotFoundError,
    ConsentNotFoundError,
    DocumentVersionUnavailableError,
    FamilyConflictError,
    FamilyValidationError,
    ForbiddenFamilyOperationError,
    GuardianLearnerLinkNotFoundError,
    GuardianNotFoundError,
    LearnerNotFoundError,
    LegalDocumentNotFoundError,
)
from app.modules.people.application.ports import (
    CreateGuardianProfileInput,
    CreateLearnerProfileInput,
    CreatePendingLinkInput,
    FamilyPortalRepositoryPort,
    PortalTxScope,
    PublicLegalDocumentRepositoryPort,
    RecordAuthorityDecisionInput,
    RecordPortalConsentDecisionInput,
    RecordPortalDocumentAcceptanceInput,
    UpdateGuardianProfileInput,
    UpdateLearnerProfileInput,
)
from app.modules.people.domain.entities import (
    AdminAccountSummary,
    AdminApplicationDetail,
    AdminApplicationSummary,
    AdminOverviewMetrics,
    AdminProgramSummary,
    ApplicationProfileMatch,
    ApplicationReviewDecision,
    ApplicationReviewEvent,
    ConsentEvent,
    ConsentPurpose,
    DocumentAcceptance,
    GuardianAuthorityCheck,
    GuardianConsent,
    GuardianLearnerLink,
    GuardianProfile,
    GuardianProfileDetail,
    LearnerProfile,
    LearnerProfileDetail,
    LegalDocument,
    LegalDocumentVersion,
    PortalConsentHistory,
    PortalFamilyContext,
    PublishedLegalDocument,
)
from app.modules.people.domain.values import (
    AuthorityCheckDecision,
    ConsentCategory,
    ConsentDecisionStatus,
    ConsentEventType,
    GuardianAuthorityScope,
    GuardianAuthorityStatus,
    LegalDocumentType,
)

DEFAULT_DECLARATION_DOC_ID = uuid.UUID("00000000-0000-4000-8000-00000000d001")
DEFAULT_DECLARATION_VERSION_ID = uuid.UUID("00000000-0000-4000-8000-00000000d101")
DEFAULT_TERMS_DOC_ID = uuid.UUID("00000000-0000-4000-8000-00000000d002")
DEFAULT_PRIVACY_DOC_ID = uuid.UUID("00000000-0000-4000-8000-00000000d003")
DEFAULT_PHOTO_DOC_ID = uuid.UUID("00000000-0000-4000-8000-00000000d004")
DEFAULT_MEDICAL_DOC_ID = uuid.UUID("00000000-0000-4000-8000-00000000d005")

DECLARATION_TEXT = (
    "I confirm that the information provided is accurate and I consent to Jjenga Code "
    "processing this application. I understand my child's participation is subject to "
    "review and placement availability."
)


def _is_minor(dob: date | None) -> bool:
    if dob is None:
        return False
    today = datetime.now(UTC).date()
    try:
        eighteenth = dob.replace(year=dob.year + 18)
    except ValueError:
        eighteenth = dob.replace(year=dob.year + 18, month=3, day=1)
    return eighteenth > today


def _seed_legal_catalog() -> tuple[
    dict[uuid.UUID, LegalDocument],
    dict[uuid.UUID, LegalDocumentVersion],
    dict[str, ConsentPurpose],
]:
    now = datetime(2026, 1, 1, tzinfo=UTC)
    docs: dict[uuid.UUID, LegalDocument] = {
        DEFAULT_TERMS_DOC_ID: LegalDocument(
            id=DEFAULT_TERMS_DOC_ID,
            slug="terms-of-service",
            document_type=LegalDocumentType.TERMS_OF_SERVICE,
            title="Institutional Terms of Service",
            description=(
                "Governs program enrolment, fee schedules, code of conduct, and academic "
                "attendance policies."
            ),
            is_required=True,
            created_at=now,
            updated_at=now,
        ),
        DEFAULT_PRIVACY_DOC_ID: LegalDocument(
            id=DEFAULT_PRIVACY_DOC_ID,
            slug="privacy-notice",
            document_type=LegalDocumentType.PRIVACY_NOTICE,
            title="Learner & Guardian Privacy Notice",
            description=(
                "Data protection compliance notice detailing collection, use, retention, and "
                "Kenya DPA (2019) rights."
            ),
            is_required=True,
            created_at=now,
            updated_at=now,
        ),
        DEFAULT_DECLARATION_DOC_ID: LegalDocument(
            id=DEFAULT_DECLARATION_DOC_ID,
            slug="learner-enrolment-declaration",
            document_type=LegalDocumentType.LEARNER_ENROLMENT_DECLARATION,
            title="Applicant Enrolment Declaration",
            description=(
                "Accuracy declaration and program placement acknowledgement agreed at "
                "application submission."
            ),
            is_required=True,
            created_at=now,
            updated_at=now,
        ),
        DEFAULT_PHOTO_DOC_ID: LegalDocument(
            id=DEFAULT_PHOTO_DOC_ID,
            slug="promotional-photography-consent",
            document_type=LegalDocumentType.PROMOTIONAL_PHOTOGRAPHY_CONSENT,
            title="Promotional Photography & Media Consent",
            description=(
                "Optional guardian permission for student showcase, website media and class "
                "robotics photography."
            ),
            is_required=False,
            created_at=now,
            updated_at=now,
        ),
        DEFAULT_MEDICAL_DOC_ID: LegalDocument(
            id=DEFAULT_MEDICAL_DOC_ID,
            slug="medical-authorization",
            document_type=LegalDocumentType.MEDICAL_AUTHORIZATION,
            title="Emergency Medical Treatment Authorization",
            description=(
                "Parental authorization for immediate first aid and emergency medical "
                "transport during in-person camps."
            ),
            is_required=False,
            created_at=now,
            updated_at=now,
        ),
    }

    versions: dict[uuid.UUID, LegalDocumentVersion] = {
        DEFAULT_DECLARATION_VERSION_ID: LegalDocumentVersion(
            id=DEFAULT_DECLARATION_VERSION_ID,
            document_id=DEFAULT_DECLARATION_DOC_ID,
            version_number=1,
            content_text=DECLARATION_TEXT,
            content_html=None,
            content_sha256=hashlib.sha256(DECLARATION_TEXT.encode("utf-8")).hexdigest(),
            published_at=now,
            effective_from=now,
            effective_to=None,
            is_active=True,
            created_at=now,
        ),
    }

    purposes: dict[str, ConsentPurpose] = {
        "app_processing": ConsentPurpose(
            id=uuid.UUID("00000000-0000-4000-8000-00000000c001"),
            code="app_processing",
            category=ConsentCategory.CORE_PROGRAM_PARTICIPATION,
            document_id=DEFAULT_DECLARATION_DOC_ID,
            title="Application Processing & Placement",
            description=(
                "Processing applicant details, assessing eligibility, managing waitlists, and "
                "allocating classroom seats."
            ),
            is_mandatory=True,
            default_opt_in=False,
            is_active=True,
            created_at=now,
        ),
        "learning_feedback": ConsentPurpose(
            id=uuid.UUID("00000000-0000-4000-8000-00000000c002"),
            code="learning_feedback",
            category=ConsentCategory.LEARNING_ANALYTICS_AND_FEEDBACK,
            document_id=DEFAULT_DECLARATION_DOC_ID,
            title="Educational Progress & Formative Feedback",
            description=(
                "Recording teacher qualitative observations, project submissions, and code "
                "revision progress."
            ),
            is_mandatory=True,
            default_opt_in=False,
            is_active=True,
            created_at=now,
        ),
        "terms_compliance": ConsentPurpose(
            id=uuid.UUID("00000000-0000-4000-8000-00000000c003"),
            code="terms_compliance",
            category=ConsentCategory.TERMS_AND_CONDITIONS,
            document_id=DEFAULT_TERMS_DOC_ID,
            title="Terms of Service Compliance",
            description=(
                "Agreement to academic, attendance, payment, safety, and operational standards "
                "of Jjenga Code."
            ),
            is_mandatory=True,
            default_opt_in=False,
            is_active=True,
            created_at=now,
        ),
        "privacy_acknowledgement": ConsentPurpose(
            id=uuid.UUID("00000000-0000-4000-8000-00000000c004"),
            code="privacy_acknowledgement",
            category=ConsentCategory.PRIVACY_NOTICE,
            document_id=DEFAULT_PRIVACY_DOC_ID,
            title="Privacy Notice Acknowledgement",
            description=(
                "Acknowledgement of privacy practices, rights of access/rectification, and "
                "data handling under Kenya law."
            ),
            is_mandatory=True,
            default_opt_in=False,
            is_active=True,
            created_at=now,
        ),
        "photo_publication": ConsentPurpose(
            id=uuid.UUID("00000000-0000-4000-8000-00000000c005"),
            code="photo_publication",
            category=ConsentCategory.PROMOTIONAL_PHOTOGRAPHY_AND_MEDIA,
            document_id=DEFAULT_PHOTO_DOC_ID,
            title="Promotional Media & Showcase Photography",
            description=(
                "Optional permission to capture and publish student projects, coding showcases, "
                "and class photography."
            ),
            is_mandatory=False,
            default_opt_in=False,
            is_active=True,
            created_at=now,
        ),
        "medical_treatment": ConsentPurpose(
            id=uuid.UUID("00000000-0000-4000-8000-00000000c006"),
            code="medical_treatment",
            category=ConsentCategory.EMERGENCY_MEDICAL_TREATMENT,
            document_id=DEFAULT_MEDICAL_DOC_ID,
            title="Emergency Medical Care & First Aid",
            description=(
                "Authorization for staff to administer basic first aid and arrange emergency "
                "care if parent is unreachable."
            ),
            is_mandatory=False,
            default_opt_in=False,
            is_active=True,
            created_at=now,
        ),
    }
    return docs, versions, purposes


class InMemoryPublicLegalDocumentRepository(PublicLegalDocumentRepositoryPort):
    """In-memory implementation of PublicLegalDocumentRepositoryPort."""

    def __init__(self) -> None:
        docs, versions, purposes = _seed_legal_catalog()
        self.documents = docs
        self.versions = versions
        self.purposes = purposes

    def _active_version_for_doc(self, doc_id: uuid.UUID) -> LegalDocumentVersion | None:
        now = datetime.now(UTC)
        candidates = [
            v
            for v in self.versions.values()
            if v.document_id == doc_id
            and v.is_active
            and v.published_at is not None
            and (v.effective_from is None or now >= v.effective_from)
            and (v.effective_to is None or now < v.effective_to)
        ]
        if not candidates:
            return None
        candidates.sort(key=lambda v: v.version_number, reverse=True)
        return candidates[0]

    async def list_published_documents(self) -> list[PublishedLegalDocument]:
        ordered_docs = sorted(
            self.documents.values(),
            key=lambda d: (not d.is_required, d.slug),
        )
        results: list[PublishedLegalDocument] = []
        for doc in ordered_docs:
            active_ver = self._active_version_for_doc(doc.id)
            if active_ver is None:
                continue
            purposes = tuple(
                sorted(
                    (p for p in self.purposes.values() if p.document_id == doc.id and p.is_active),
                    key=lambda p: p.code,
                )
            )
            results.append(
                PublishedLegalDocument(
                    document=doc,
                    active_version=active_ver,
                    consent_purposes=purposes,
                )
            )
        return results

    async def get_published_document_by_slug(self, slug: str) -> PublishedLegalDocument:
        doc = next((d for d in self.documents.values() if d.slug == slug), None)
        if doc is None:
            raise LegalDocumentNotFoundError(slug)
        active_ver = self._active_version_for_doc(doc.id)
        if active_ver is None:
            raise DocumentVersionUnavailableError(slug, is_required=doc.is_required)
        purposes = tuple(
            sorted(
                (p for p in self.purposes.values() if p.document_id == doc.id and p.is_active),
                key=lambda p: p.code,
            )
        )
        return PublishedLegalDocument(
            document=doc,
            active_version=active_ver,
            consent_purposes=purposes,
        )


def _fingerprint_mutation(action: str, params: dict[str, Any]) -> str:
    """Deterministic SHA-256 digest of mutation action and canonicalized parameters."""
    canonical = json.dumps({"action": action, **params}, sort_keys=True, default=str)
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


class InMemoryFamilyPortalRepository(FamilyPortalRepositoryPort):
    """In-memory implementation of FamilyPortalRepositoryPort."""

    def __init__(
        self,
        public_doc_repo: InMemoryPublicLegalDocumentRepository | None = None,
    ) -> None:
        self._doc_repo = public_doc_repo or InMemoryPublicLegalDocumentRepository()
        self.guardians: dict[uuid.UUID, GuardianProfile] = {}
        self.learners: dict[uuid.UUID, LearnerProfile] = {}
        self.links: dict[uuid.UUID, GuardianLearnerLink] = {}
        self.acceptances: dict[uuid.UUID, DocumentAcceptance] = {}
        self.consents: dict[uuid.UUID, GuardianConsent] = {}
        self.matched_applications: dict[uuid.UUID, ApplicationProfileMatch] = {}
        self.known_active_account_ids: set[uuid.UUID] | None = None
        self._mutation_receipts: dict[tuple[uuid.UUID, uuid.UUID], dict[str, Any]] = {}
        self.admitted_applications: dict[uuid.UUID, datetime] = {}
        self.review_events: dict[uuid.UUID, list[ApplicationReviewEvent]] = {}
        self.applications: dict[uuid.UUID, dict[str, Any]] = {}
        self.programs: dict[uuid.UUID, dict[str, Any]] = {}
        self.accounts: dict[uuid.UUID, dict[str, Any]] = {}

    def _check_mutation_receipt(
        self,
        *,
        idempotency_key: uuid.UUID,
        account_id: uuid.UUID,
        action: str,
        fingerprint: str,
    ) -> uuid.UUID | None:
        receipt = self._mutation_receipts.get((account_id, idempotency_key))
        if receipt is None:
            return None
        if (
            receipt["request_fingerprint"] != fingerprint
            or receipt["action"] != action
            or receipt.get("account_id") != account_id
        ):
            raise FamilyConflictError(
                f"Idempotency key '{idempotency_key}' was previously used "
                "with different parameters."
            )
        return cast(uuid.UUID, receipt["resource_id"])

    def _record_mutation_receipt(
        self,
        *,
        idempotency_key: uuid.UUID,
        account_id: uuid.UUID,
        action: str,
        fingerprint: str,
        resource_id: uuid.UUID,
        payload: dict[str, Any],
    ) -> None:
        receipt_key = (account_id, idempotency_key)
        if receipt_key not in self._mutation_receipts:
            self._mutation_receipts[receipt_key] = {
                "idempotency_key": idempotency_key,
                "account_id": account_id,
                "action": action,
                "request_fingerprint": fingerprint,
                "resource_id": resource_id,
                "response_payload": payload,
            }

    def _has_verified_guardian_authority(
        self,
        account_id: uuid.UUID,
        learner_id: uuid.UUID,
    ) -> bool:
        guardian = next((g for g in self.guardians.values() if g.account_id == account_id), None)
        learner = self.learners.get(learner_id)
        if guardian is None or learner is None:
            return False
        now = datetime.now(UTC)
        for link in self.links.values():
            if (
                link.guardian_profile_id == guardian.id
                and link.learner_profile_id == learner_id
                and link.status == GuardianAuthorityStatus.VERIFIED
                and link.can_access_records
                and link.authority_scope != GuardianAuthorityScope.EMERGENCY_ONLY
                and (link.expires_at is None or now < link.expires_at)
            ):
                if _is_minor(learner.date_of_birth):
                    if link.authority_scope in (
                        GuardianAuthorityScope.FULL_LEGAL_GUARDIAN,
                        GuardianAuthorityScope.PRIMARY_CAREGIVER,
                    ):
                        return True
                elif (
                    link.authority_scope == GuardianAuthorityScope.ADULT_LEARNER_AUTHORIZED
                    and link.adult_authorization_recorded_at is not None
                    and link.adult_authorization_evidence is not None
                ):
                    return True
        return False

    async def list_guardians(
        self,
        scope: PortalTxScope,
        *,
        search: str | None = None,
        identity_verified: bool | None = None,
        has_account: bool | None = None,
        page: int = 1,
        page_size: int = 20,
    ) -> tuple[list[GuardianProfile], int]:
        items = list(self.guardians.values())
        if search:
            q = search.lower()
            items = [
                g
                for g in items
                if q in g.first_name.lower()
                or q in g.last_name.lower()
                or q in g.email.lower()
                or (g.phone and q in g.phone.lower())
            ]
        if identity_verified is not None:
            items = [g for g in items if g.identity_verified is identity_verified]
        if has_account is True:
            items = [g for g in items if g.account_id is not None]
        elif has_account is False:
            items = [g for g in items if g.account_id is None]

        items.sort(key=lambda g: (g.created_at, g.id), reverse=True)
        total = len(items)
        start = (page - 1) * page_size
        return items[start : start + page_size], total

    async def get_guardian_detail(
        self,
        scope: PortalTxScope,
        guardian_id: uuid.UUID,
    ) -> GuardianProfileDetail | None:
        profile = self.guardians.get(guardian_id)
        if profile is None:
            return None
        links = tuple(
            link for link in self.links.values() if link.guardian_profile_id == guardian_id
        )
        acceptances = tuple(
            a for a in self.acceptances.values() if a.guardian_profile_id == guardian_id
        )
        consents = tuple(c for c in self.consents.values() if c.guardian_profile_id == guardian_id)
        return GuardianProfileDetail(
            profile=profile,
            relationships=links,
            document_acceptances=acceptances,
            consents=consents,
        )

    async def create_guardian_profile(
        self,
        scope: PortalTxScope,
        data: CreateGuardianProfileInput,
    ) -> GuardianProfile:
        fingerprint: str | None = None
        if data.idempotency_key is not None:
            fingerprint = _fingerprint_mutation(
                "create_guardian_profile",
                {
                    "first_name": data.first_name.strip(),
                    "last_name": data.last_name.strip(),
                    "email": data.email.strip().lower(),
                    "phone": data.phone.strip() if data.phone else None,
                    "alternative_phone": (
                        data.alternative_phone.strip() if data.alternative_phone else None
                    ),
                    "preferred_contact_channel": data.preferred_contact_channel.value,
                    "identity_verified": data.identity_verified,
                    "notes": data.notes.strip() if data.notes else None,
                },
            )
            existing_id = self._check_mutation_receipt(
                idempotency_key=data.idempotency_key,
                account_id=scope.account_id,
                action="create_guardian_profile",
                fingerprint=fingerprint,
            )
            if existing_id is not None:
                existing = self.guardians.get(existing_id)
                if existing is not None:
                    return existing

        now = datetime.now(UTC)
        profile = GuardianProfile(
            id=uuid.uuid4(),
            account_id=None,
            first_name=data.first_name.strip(),
            last_name=data.last_name.strip(),
            email=data.email.strip().lower(),
            phone=data.phone.strip() if data.phone else None,
            alternative_phone=data.alternative_phone.strip() if data.alternative_phone else None,
            preferred_contact_channel=data.preferred_contact_channel,
            identity_verified=data.identity_verified,
            identity_verified_at=now if data.identity_verified else None,
            verified_by_account_id=scope.account_id if data.identity_verified else None,
            notes=data.notes.strip() if data.notes else None,
            created_at=now,
            updated_at=now,
        )
        self.guardians[profile.id] = profile
        if data.idempotency_key is not None and fingerprint is not None:
            self._record_mutation_receipt(
                idempotency_key=data.idempotency_key,
                account_id=scope.account_id,
                action="create_guardian_profile",
                fingerprint=fingerprint,
                resource_id=profile.id,
                payload={"guardian_profile_id": str(profile.id)},
            )
        return profile

    async def update_guardian_profile(
        self,
        scope: PortalTxScope,
        data: UpdateGuardianProfileInput,
    ) -> GuardianProfile:
        existing = self.guardians.get(data.guardian_id)
        if existing is None:
            raise GuardianNotFoundError(str(data.guardian_id))
        if data.expected_updated_at is not None and existing.updated_at != data.expected_updated_at:
            raise FamilyConflictError(
                f"Guardian profile was modified concurrently: "
                f"expected updated_at '{data.expected_updated_at.isoformat()}', "
                f"found '{existing.updated_at.isoformat()}'."
            )
        updated = replace(
            existing,
            first_name=data.first_name.strip()
            if data.first_name is not None
            else existing.first_name,
            last_name=data.last_name.strip() if data.last_name is not None else existing.last_name,
            email=data.email.strip().lower() if data.email is not None else existing.email,
            phone=(
                None
                if data.clear_phone
                else (data.phone.strip() if data.phone is not None else existing.phone)
            ),
            alternative_phone=(
                None
                if data.clear_alternative_phone
                else (
                    data.alternative_phone.strip()
                    if data.alternative_phone is not None
                    else existing.alternative_phone
                )
            ),
            preferred_contact_channel=(
                data.preferred_contact_channel
                if data.preferred_contact_channel is not None
                else existing.preferred_contact_channel
            ),
            notes=(
                None
                if data.clear_notes
                else (data.notes.strip() if data.notes is not None else existing.notes)
            ),
            updated_at=datetime.now(UTC),
        )
        self.guardians[existing.id] = updated
        return updated

    async def attach_account_to_guardian(
        self,
        scope: PortalTxScope,
        *,
        guardian_id: uuid.UUID,
        account_id: uuid.UUID,
        assignment_notes: str,
    ) -> GuardianProfile:
        guardian = self.guardians.get(guardian_id)
        if guardian is None:
            raise GuardianNotFoundError(str(guardian_id))
        if (
            self.known_active_account_ids is not None
            and account_id not in self.known_active_account_ids
        ):
            raise AccountAttachmentTargetNotFoundError(f"Account {account_id} not found.")
        if guardian.account_id is not None and guardian.account_id != account_id:
            raise FamilyConflictError(
                f"Guardian profile {guardian_id} is already attached to "
                f"account {guardian.account_id}."
            )
        if any(g.account_id == account_id and g.id != guardian_id for g in self.guardians.values()):
            raise FamilyConflictError(
                f"Account {account_id} is already attached to another guardian profile."
            )
        for link in self.links.values():
            if link.guardian_profile_id == guardian_id:
                learner = self.learners.get(link.learner_profile_id)
                if learner and learner.account_id == account_id:
                    raise FamilyValidationError(
                        "A parent/guardian and child cannot share the same account."
                    )
        updated = replace(guardian, account_id=account_id, updated_at=datetime.now(UTC))
        self.guardians[guardian_id] = updated
        for acc_id, acc in list(self.acceptances.items()):
            if acc.guardian_profile_id == guardian_id and acc.account_id is None:
                self.acceptances[acc_id] = replace(acc, account_id=account_id)
        return updated

    async def list_learners(
        self,
        scope: PortalTxScope,
        *,
        search: str | None = None,
        has_account: bool | None = None,
        page: int = 1,
        page_size: int = 20,
    ) -> tuple[list[LearnerProfile], int]:
        items = list(self.learners.values())
        if search:
            q = search.lower()
            items = [
                learner
                for learner in items
                if q in learner.first_name.lower()
                or q in learner.last_name.lower()
                or (learner.preferred_name and q in learner.preferred_name.lower())
            ]
        if has_account is True:
            items = [learner for learner in items if learner.account_id is not None]
        elif has_account is False:
            items = [learner for learner in items if learner.account_id is None]

        items.sort(key=lambda learner: (learner.created_at, learner.id), reverse=True)
        total = len(items)
        start = (page - 1) * page_size
        return items[start : start + page_size], total

    async def get_learner_detail(
        self,
        scope: PortalTxScope,
        learner_id: uuid.UUID,
    ) -> LearnerProfileDetail | None:
        profile = self.learners.get(learner_id)
        if profile is None:
            return None
        links = tuple(link for link in self.links.values() if link.learner_profile_id == learner_id)
        consents = tuple(c for c in self.consents.values() if c.learner_profile_id == learner_id)
        return LearnerProfileDetail(
            profile=profile,
            relationships=links,
            consents=consents,
        )

    async def create_learner_profile(
        self,
        scope: PortalTxScope,
        data: CreateLearnerProfileInput,
    ) -> LearnerProfile:
        fingerprint: str | None = None
        if data.idempotency_key is not None:
            fingerprint = _fingerprint_mutation(
                "create_learner_profile",
                {
                    "first_name": data.first_name.strip(),
                    "last_name": data.last_name.strip(),
                    "preferred_name": (
                        data.preferred_name.strip() if data.preferred_name else None
                    ),
                    "date_of_birth": data.date_of_birth.isoformat() if data.date_of_birth else None,
                    "gender": data.gender.value if data.gender else None,
                    "emergency_contact_notes": (
                        data.emergency_contact_notes.strip()
                        if data.emergency_contact_notes
                        else None
                    ),
                    "support_needs_notes": (
                        data.support_needs_notes.strip() if data.support_needs_notes else None
                    ),
                },
            )
            existing_id = self._check_mutation_receipt(
                idempotency_key=data.idempotency_key,
                account_id=scope.account_id,
                action="create_learner_profile",
                fingerprint=fingerprint,
            )
            if existing_id is not None:
                existing = self.learners.get(existing_id)
                if existing is not None:
                    return existing

        now = datetime.now(UTC)
        profile = LearnerProfile(
            id=uuid.uuid4(),
            account_id=None,
            first_name=data.first_name.strip(),
            last_name=data.last_name.strip(),
            preferred_name=data.preferred_name.strip() if data.preferred_name else None,
            date_of_birth=data.date_of_birth,
            gender=data.gender,
            emergency_contact_notes=(
                data.emergency_contact_notes.strip() if data.emergency_contact_notes else None
            ),
            support_needs_notes=(
                data.support_needs_notes.strip() if data.support_needs_notes else None
            ),
            created_at=now,
            updated_at=now,
        )
        self.learners[profile.id] = profile
        if data.idempotency_key is not None and fingerprint is not None:
            self._record_mutation_receipt(
                idempotency_key=data.idempotency_key,
                account_id=scope.account_id,
                action="create_learner_profile",
                fingerprint=fingerprint,
                resource_id=profile.id,
                payload={"learner_profile_id": str(profile.id)},
            )
        return profile

    async def update_learner_profile(
        self,
        scope: PortalTxScope,
        data: UpdateLearnerProfileInput,
    ) -> LearnerProfile:
        existing = self.learners.get(data.learner_id)
        if existing is None:
            raise LearnerNotFoundError(str(data.learner_id))
        if data.expected_updated_at is not None and existing.updated_at != data.expected_updated_at:
            raise FamilyConflictError(
                f"Learner profile was modified concurrently: "
                f"expected updated_at '{data.expected_updated_at.isoformat()}', "
                f"found '{existing.updated_at.isoformat()}'."
            )
        updated = replace(
            existing,
            first_name=data.first_name.strip()
            if data.first_name is not None
            else existing.first_name,
            last_name=data.last_name.strip() if data.last_name is not None else existing.last_name,
            preferred_name=(
                None
                if data.clear_preferred_name
                else (
                    data.preferred_name.strip()
                    if data.preferred_name is not None
                    else existing.preferred_name
                )
            ),
            gender=None
            if data.clear_gender
            else (data.gender if data.gender is not None else existing.gender),
            emergency_contact_notes=(
                None
                if data.clear_emergency_contact_notes
                else (
                    data.emergency_contact_notes.strip()
                    if data.emergency_contact_notes is not None
                    else existing.emergency_contact_notes
                )
            ),
            support_needs_notes=(
                None
                if data.clear_support_needs_notes
                else (
                    data.support_needs_notes.strip()
                    if data.support_needs_notes is not None
                    else existing.support_needs_notes
                )
            ),
            updated_at=datetime.now(UTC),
        )
        self.learners[existing.id] = updated
        return updated

    async def attach_account_to_learner(
        self,
        scope: PortalTxScope,
        *,
        learner_id: uuid.UUID,
        account_id: uuid.UUID,
        assignment_notes: str,
    ) -> LearnerProfile:
        learner = self.learners.get(learner_id)
        if learner is None:
            raise LearnerNotFoundError(str(learner_id))
        if (
            self.known_active_account_ids is not None
            and account_id not in self.known_active_account_ids
        ):
            raise AccountAttachmentTargetNotFoundError(f"Account {account_id} not found.")
        if learner.account_id is not None and learner.account_id != account_id:
            raise FamilyConflictError(
                f"Learner profile {learner_id} is already attached to account {learner.account_id}."
            )
        if any(
            learner.account_id == account_id and learner.id != learner_id
            for learner in self.learners.values()
        ):
            raise FamilyConflictError(
                f"Account {account_id} is already attached to another learner profile."
            )
        for link in self.links.values():
            if link.learner_profile_id == learner_id:
                guardian = self.guardians.get(link.guardian_profile_id)
                if guardian and guardian.account_id == account_id:
                    raise FamilyValidationError(
                        "A parent/guardian and child cannot share the same account."
                    )
        updated = replace(learner, account_id=account_id, updated_at=datetime.now(UTC))
        self.learners[learner_id] = updated
        return updated

    async def create_pending_guardian_learner_link(
        self,
        scope: PortalTxScope,
        data: CreatePendingLinkInput,
    ) -> GuardianLearnerLink:
        fingerprint: str | None = None
        if data.idempotency_key is not None:
            fingerprint = _fingerprint_mutation(
                "create_pending_guardian_learner_link",
                {
                    "guardian_profile_id": str(data.guardian_profile_id),
                    "learner_profile_id": str(data.learner_profile_id),
                    "relationship": data.relationship.value,
                    "authority_scope": data.authority_scope.value,
                    "is_primary_contact": data.is_primary_contact,
                    "notes": data.notes.strip() if data.notes else None,
                },
            )
            existing_id = self._check_mutation_receipt(
                idempotency_key=data.idempotency_key,
                account_id=scope.account_id,
                action="create_pending_guardian_learner_link",
                fingerprint=fingerprint,
            )
            if existing_id is not None:
                existing_link = self.links.get(existing_id)
                if existing_link is not None:
                    return existing_link

        if data.guardian_profile_id not in self.guardians:
            raise GuardianNotFoundError(str(data.guardian_profile_id))
        if data.learner_profile_id not in self.learners:
            raise LearnerNotFoundError(str(data.learner_profile_id))
        if any(
            link.guardian_profile_id == data.guardian_profile_id
            and link.learner_profile_id == data.learner_profile_id
            for link in self.links.values()
        ):
            raise FamilyConflictError(
                "A relationship between this guardian and learner already exists."
            )
        now = datetime.now(UTC)
        link = GuardianLearnerLink(
            id=uuid.uuid4(),
            guardian_profile_id=data.guardian_profile_id,
            learner_profile_id=data.learner_profile_id,
            relationship=data.relationship,
            authority_scope=data.authority_scope,
            status=GuardianAuthorityStatus.PENDING_VERIFICATION,
            is_primary_contact=data.is_primary_contact,
            can_pickup=False,
            can_authorize_medical=False,
            can_access_records=False,
            verified_at=None,
            verified_by_account_id=None,
            revoked_at=None,
            revoked_by_account_id=None,
            expires_at=None,
            adult_authorization_recorded_at=None,
            adult_authorization_evidence=None,
            notes=data.notes.strip() if data.notes else None,
            created_at=now,
            updated_at=now,
            authority_checks=(),
        )
        self.links[link.id] = link
        if data.idempotency_key is not None and fingerprint is not None:
            self._record_mutation_receipt(
                idempotency_key=data.idempotency_key,
                account_id=scope.account_id,
                action="create_pending_guardian_learner_link",
                fingerprint=fingerprint,
                resource_id=link.id,
                payload={"link_id": str(link.id)},
            )
        return link

    async def record_guardian_authority_decision(
        self,
        scope: PortalTxScope,
        data: RecordAuthorityDecisionInput,
    ) -> tuple[GuardianLearnerLink, GuardianAuthorityCheck]:
        fingerprint: str | None = None
        if data.idempotency_key is not None:
            fingerprint = _fingerprint_mutation(
                "record_guardian_authority_decision",
                {
                    "link_id": str(data.link_id),
                    "decision": data.decision.value,
                    "verification_method": data.verification_method.strip(),
                    "evidence_summary": data.evidence_summary.strip(),
                    "expected_status": (
                        data.expected_status.value if data.expected_status else None
                    ),
                    "authority_scope": (
                        data.authority_scope.value if data.authority_scope else None
                    ),
                    "can_access_records": data.can_access_records,
                    "can_pickup": data.can_pickup,
                    "can_authorize_medical": data.can_authorize_medical,
                    "expires_at": data.expires_at,
                    "adult_authorization_evidence": (
                        data.adult_authorization_evidence.strip()
                        if data.adult_authorization_evidence
                        else None
                    ),
                    "metadata": data.metadata,
                    "learner_date_of_birth": data.learner_date_of_birth,
                },
            )
            existing_id = self._check_mutation_receipt(
                idempotency_key=data.idempotency_key,
                account_id=scope.account_id,
                action="record_guardian_authority_decision",
                fingerprint=fingerprint,
            )
            if existing_id is not None:
                existing_link = self.links.get(data.link_id)
                if existing_link and existing_link.authority_checks:
                    return existing_link, existing_link.authority_checks[-1]

        link = self.links.get(data.link_id)
        if link is None:
            raise GuardianLearnerLinkNotFoundError(str(data.link_id))
        if data.expected_status is not None and link.status != data.expected_status:
            raise FamilyConflictError(
                f"Guardian authority status changed concurrently: "
                f"expected '{data.expected_status.value}', found '{link.status.value}'."
            )
        learner = self.learners[link.learner_profile_id]

        if data.learner_date_of_birth is not None:
            if (
                learner.date_of_birth is not None
                and learner.date_of_birth != data.learner_date_of_birth
            ):
                raise FamilyValidationError(
                    "Learner already has a recorded date_of_birth that cannot be overwritten."
                )
            if learner.date_of_birth is None:
                learner = replace(
                    learner,
                    date_of_birth=data.learner_date_of_birth,
                    updated_at=datetime.now(UTC),
                )
                self.learners[learner.id] = learner

        target_scope = data.authority_scope or link.authority_scope
        target_expires_at = data.expires_at or link.expires_at
        if data.decision == AuthorityCheckDecision.VERIFIED:
            new_status = GuardianAuthorityStatus.VERIFIED
        elif data.decision in (
            AuthorityCheckDecision.REJECTED,
            AuthorityCheckDecision.REVOKED,
        ):
            new_status = GuardianAuthorityStatus.REVOKED
        elif data.decision == AuthorityCheckDecision.SUSPENDED:
            new_status = GuardianAuthorityStatus.SUSPENDED
        else:
            new_status = link.status

        if (
            target_scope == GuardianAuthorityScope.EMERGENCY_ONLY
            and data.can_access_records is True
        ):
            raise FamilyValidationError(
                "Emergency-only authority scope cannot grant learner record access."
            )
        if new_status != GuardianAuthorityStatus.VERIFIED and any(
            [
                data.can_access_records is True,
                data.can_pickup is True,
                data.can_authorize_medical is True,
            ]
        ):
            raise FamilyValidationError(
                "Unverified, suspended, or revoked guardian links cannot grant active permissions."
            )

        if new_status == GuardianAuthorityStatus.VERIFIED:
            # First-time verification only: omitting can_access_records must not
            # grant learner-record access by default.
            if link.status != GuardianAuthorityStatus.VERIFIED and (
                data.can_access_records is None
                or data.can_pickup is None
                or data.can_authorize_medical is None
            ):
                raise FamilyValidationError(
                    "Decisions granting guardian authority require explicit choices for "
                    "can_access_records, can_pickup, and can_authorize_medical."
                )
            if target_scope in (
                GuardianAuthorityScope.FULL_LEGAL_GUARDIAN,
                GuardianAuthorityScope.PRIMARY_CAREGIVER,
            ):
                if learner.date_of_birth is None:
                    raise FamilyValidationError(
                        "Cannot verify childhood authority scope when learner "
                        "date_of_birth is unknown."
                    )
                if not _is_minor(learner.date_of_birth):
                    raise FamilyValidationError(
                        "Adult learner requires adult_learner_authorized scope with "
                        "explicit adult authorization evidence."
                    )
            if target_scope == GuardianAuthorityScope.ADULT_LEARNER_AUTHORIZED:
                if learner.date_of_birth is not None and _is_minor(learner.date_of_birth):
                    raise FamilyValidationError(
                        "Known minor learner cannot be verified with "
                        "adult_learner_authorized scope."
                    )
                evidence = data.adult_authorization_evidence or link.adult_authorization_evidence
                if not evidence or len(evidence.strip()) < 5:
                    raise FamilyValidationError(
                        "Transition to adult_learner_authorized requires explicit "
                        "recorded adult_authorization_evidence."
                    )

        now = datetime.now(UTC)
        check = GuardianAuthorityCheck(
            id=uuid.uuid4(),
            link_id=link.id,
            decision=data.decision,
            verification_method=data.verification_method.strip(),
            reviewer_account_id=scope.account_id,
            evidence_summary=data.evidence_summary.strip(),
            checked_at=now,
            metadata=data.metadata,
        )
        updated_link = replace(
            link,
            status=new_status,
            authority_scope=target_scope,
            can_access_records=(
                False
                if (
                    new_status != GuardianAuthorityStatus.VERIFIED
                    or target_scope == GuardianAuthorityScope.EMERGENCY_ONLY
                )
                else (
                    data.can_access_records
                    if data.can_access_records is not None
                    else (
                        link.can_access_records
                        if link.status == GuardianAuthorityStatus.VERIFIED
                        else False
                    )
                )
            ),
            can_pickup=(
                False
                if new_status != GuardianAuthorityStatus.VERIFIED
                else (
                    data.can_pickup
                    if data.can_pickup is not None
                    else (
                        link.can_pickup
                        if link.status == GuardianAuthorityStatus.VERIFIED
                        else False
                    )
                )
            ),
            can_authorize_medical=(
                False
                if new_status != GuardianAuthorityStatus.VERIFIED
                else (
                    data.can_authorize_medical
                    if data.can_authorize_medical is not None
                    else (
                        link.can_authorize_medical
                        if link.status == GuardianAuthorityStatus.VERIFIED
                        else False
                    )
                )
            ),
            verified_at=(
                now if new_status == GuardianAuthorityStatus.VERIFIED else link.verified_at
            ),
            verified_by_account_id=(
                scope.account_id
                if new_status == GuardianAuthorityStatus.VERIFIED
                else link.verified_by_account_id
            ),
            revoked_at=now if new_status == GuardianAuthorityStatus.REVOKED else None,
            revoked_by_account_id=(
                scope.account_id if new_status == GuardianAuthorityStatus.REVOKED else None
            ),
            expires_at=target_expires_at,
            adult_authorization_recorded_at=(
                link.adult_authorization_recorded_at or now
                if (
                    new_status == GuardianAuthorityStatus.VERIFIED
                    and target_scope == GuardianAuthorityScope.ADULT_LEARNER_AUTHORIZED
                )
                else link.adult_authorization_recorded_at
            ),
            adult_authorization_evidence=(
                (
                    data.adult_authorization_evidence.strip()
                    if data.adult_authorization_evidence
                    else None
                )
                or link.adult_authorization_evidence
                if (
                    new_status == GuardianAuthorityStatus.VERIFIED
                    and target_scope == GuardianAuthorityScope.ADULT_LEARNER_AUTHORIZED
                )
                else link.adult_authorization_evidence
            ),
            updated_at=now,
            authority_checks=(*link.authority_checks, check),
        )
        self.links[link.id] = updated_link
        if data.idempotency_key is not None and fingerprint is not None:
            self._record_mutation_receipt(
                idempotency_key=data.idempotency_key,
                account_id=scope.account_id,
                action="record_guardian_authority_decision",
                fingerprint=fingerprint,
                resource_id=check.id,
                payload={"link_id": str(link.id), "check_id": str(check.id)},
            )
        return updated_link, check

    async def match_application_to_profiles(
        self,
        scope: PortalTxScope,
        *,
        application_id: uuid.UUID,
        guardian_profile_id: uuid.UUID,
        learner_profile_id: uuid.UUID,
        matching_notes: str,
    ) -> ApplicationProfileMatch:
        if guardian_profile_id not in self.guardians:
            raise GuardianNotFoundError(str(guardian_profile_id))
        if learner_profile_id not in self.learners:
            raise LearnerNotFoundError(str(learner_profile_id))
        if not any(
            link.guardian_profile_id == guardian_profile_id
            and link.learner_profile_id == learner_profile_id
            and link.status
            in (
                GuardianAuthorityStatus.PENDING_VERIFICATION,
                GuardianAuthorityStatus.VERIFIED,
            )
            for link in self.links.values()
        ):
            raise FamilyValidationError(
                "Guardian and learner are not associated with an active or pending relationship."
            )
        existing = self.matched_applications.get(application_id)
        if existing is not None:
            if (
                existing.guardian_profile_id != guardian_profile_id
                or existing.learner_profile_id != learner_profile_id
            ):
                raise FamilyConflictError("Application is already matched to different profiles.")
            return existing
        admitted_at = self.admitted_applications.get(application_id)
        match = ApplicationProfileMatch(
            application_id=application_id,
            guardian_profile_id=guardian_profile_id,
            learner_profile_id=learner_profile_id,
            admitted_at=admitted_at,
        )
        self.matched_applications[application_id] = match
        return match

    async def record_application_review_decision(
        self,
        scope: PortalTxScope,
        *,
        application_id: uuid.UUID,
        decision: str,
        expected_status: str,
        decision_notes: str,
    ) -> ApplicationReviewDecision:
        """Mirror lms.record_application_review_decision: no enrolment row is ever created."""
        app = self.applications.get(application_id)
        if app is None:
            raise ApplicationNotFoundError(str(application_id))
        current = app["status"]
        if current != expected_status:
            raise FamilyConflictError(
                f"Application status conflict: expected {expected_status}, found {current}."
            )
        if current == decision:
            return ApplicationReviewDecision(
                application_id=application_id,
                status=current,
                admitted_at=self.admitted_applications.get(application_id),
            )
        if current == "withdrawn":
            raise FamilyValidationError(
                "Withdrawn applications are closed and cannot receive further review decisions."
            )
        match = self.matched_applications.get(application_id)
        matched = match is not None or (
            app.get("matched_guardian_profile_id") is not None
            and app.get("matched_learner_profile_id") is not None
        )
        if decision == "approved" and not matched:
            raise FamilyValidationError(
                "Approval requires matched guardian and learner profiles. "
                "Matching does not itself approve placement."
            )
        now = datetime.now(UTC)
        if decision == "approved":
            self.admitted_applications.setdefault(application_id, now)
        else:
            self.admitted_applications.pop(application_id, None)
        app["status"] = decision
        app["reviewed_at"] = now
        self.review_events.setdefault(application_id, []).append(
            ApplicationReviewEvent(
                from_status=current,
                to_status=decision,
                notes=decision_notes,
                actor_account_id=scope.account_id,
                occurred_at=now,
            )
        )
        return ApplicationReviewDecision(
            application_id=application_id,
            status=decision,
            admitted_at=self.admitted_applications.get(application_id),
        )

    async def list_admin_consents(
        self,
        scope: PortalTxScope,
        *,
        guardian_profile_id: uuid.UUID | None = None,
        learner_profile_id: uuid.UUID | None = None,
        application_id: uuid.UUID | None = None,
        purpose_code: str | None = None,
        status: ConsentDecisionStatus | None = None,
        page: int = 1,
        page_size: int = 20,
    ) -> tuple[list[GuardianConsent], int]:
        items = list(self.consents.values())
        if guardian_profile_id is not None:
            items = [c for c in items if c.guardian_profile_id == guardian_profile_id]
        if learner_profile_id is not None:
            items = [c for c in items if c.learner_profile_id == learner_profile_id]
        if application_id is not None:
            items = [c for c in items if c.application_id == application_id]
        if purpose_code is not None:
            items = [c for c in items if c.purpose_code == purpose_code]
        if status is not None:
            items = [c for c in items if c.status == status]
        items.sort(key=lambda c: (c.decided_at, c.id), reverse=True)
        total = len(items)
        start = (page - 1) * page_size
        return items[start : start + page_size], total

    async def list_admin_document_acceptances(
        self,
        scope: PortalTxScope,
        *,
        guardian_profile_id: uuid.UUID | None = None,
        account_id: uuid.UUID | None = None,
        application_id: uuid.UUID | None = None,
        document_version_id: uuid.UUID | None = None,
        page: int = 1,
        page_size: int = 20,
    ) -> tuple[list[DocumentAcceptance], int]:
        items = list(self.acceptances.values())
        if guardian_profile_id is not None:
            items = [a for a in items if a.guardian_profile_id == guardian_profile_id]
        if account_id is not None:
            items = [a for a in items if a.account_id == account_id]
        if application_id is not None:
            items = [a for a in items if a.application_id == application_id]
        if document_version_id is not None:
            items = [a for a in items if a.document_version_id == document_version_id]
        items.sort(key=lambda a: (a.accepted_at, a.id), reverse=True)
        total = len(items)
        start = (page - 1) * page_size
        return items[start : start + page_size], total

    async def get_portal_family_context(
        self,
        scope: PortalTxScope,
    ) -> PortalFamilyContext:
        guardian = next(
            (g for g in self.guardians.values() if g.account_id == scope.account_id),
            None,
        )
        own_learner = next(
            (
                learner
                for learner in self.learners.values()
                if learner.account_id == scope.account_id
            ),
            None,
        )
        relationships = tuple(
            link
            for link in self.links.values()
            if (guardian and link.guardian_profile_id == guardian.id)
            or (own_learner and link.learner_profile_id == own_learner.id)
        )
        authorized_learners = tuple(
            learner
            for learner in self.learners.values()
            if learner.account_id == scope.account_id
            or self._has_verified_guardian_authority(scope.account_id, learner.id)
        )
        return PortalFamilyContext(
            guardian_profile=guardian,
            own_learner_profile=own_learner,
            relationships=relationships,
            authorized_learners=authorized_learners,
        )

    async def get_authorized_learner_detail(
        self,
        scope: PortalTxScope,
        learner_id: uuid.UUID,
    ) -> LearnerProfileDetail | None:
        learner = self.learners.get(learner_id)
        if learner is None:
            return None
        if learner.account_id != scope.account_id and not self._has_verified_guardian_authority(
            scope.account_id, learner_id
        ):
            return None
        links = tuple(
            replace(link, authority_checks=())
            for link in self.links.values()
            if link.learner_profile_id == learner_id
        )
        consents = tuple(c for c in self.consents.values() if c.learner_profile_id == learner_id)
        return LearnerProfileDetail(
            profile=learner,
            relationships=links,
            consents=consents,
        )

    async def get_portal_consent_history(
        self,
        scope: PortalTxScope,
    ) -> PortalConsentHistory:
        guardian = next(
            (g for g in self.guardians.values() if g.account_id == scope.account_id),
            None,
        )
        own_learner = next(
            (
                learner
                for learner in self.learners.values()
                if learner.account_id == scope.account_id
            ),
            None,
        )
        acceptances = tuple(
            a
            for a in self.acceptances.values()
            if a.account_id == scope.account_id
            or (guardian and a.guardian_profile_id == guardian.id)
        )
        consents = tuple(
            c
            for c in self.consents.values()
            if (guardian and c.guardian_profile_id == guardian.id)
            or (own_learner and c.learner_profile_id == own_learner.id)
        )
        return PortalConsentHistory(
            document_acceptances=acceptances,
            consents=consents,
        )

    async def get_authorized_document_version(
        self,
        scope: PortalTxScope,
        version_id: uuid.UUID,
    ) -> tuple[LegalDocument, LegalDocumentVersion] | None:
        version = self._doc_repo.versions.get(version_id)
        if version is None or version.published_at is None:
            return None
        doc = self._doc_repo.documents.get(version.document_id)
        if doc is None:
            return None
        guardian = next(
            (g for g in self.guardians.values() if g.account_id == scope.account_id),
            None,
        )
        own_learner = next(
            (
                learner
                for learner in self.learners.values()
                if learner.account_id == scope.account_id
            ),
            None,
        )
        if version.is_active:
            return doc, version
        has_acceptance = any(
            a.document_version_id == version_id
            and (
                a.account_id == scope.account_id
                or (guardian and a.guardian_profile_id == guardian.id)
            )
            for a in self.acceptances.values()
        )
        has_consent = any(
            c.document_version_id == version_id
            and (
                (guardian and c.guardian_profile_id == guardian.id)
                or (own_learner and c.learner_profile_id == own_learner.id)
            )
            for c in self.consents.values()
        )
        if has_acceptance or has_consent:
            return doc, version
        return None

    async def record_portal_document_acceptance(
        self,
        scope: PortalTxScope,
        data: RecordPortalDocumentAcceptanceInput,
    ) -> DocumentAcceptance:
        fingerprint: str | None = None
        if data.idempotency_key is not None:
            fingerprint = _fingerprint_mutation(
                "record_portal_document_acceptance",
                {
                    "document_version_id": str(data.document_version_id),
                    "document_slug": (
                        data.document_slug.strip().lower() if data.document_slug else None
                    ),
                    "signer_name": data.signer_name.strip() if data.signer_name else None,
                    "acceptance_context": data.acceptance_context,
                },
            )
            existing_id = self._check_mutation_receipt(
                idempotency_key=data.idempotency_key,
                account_id=scope.account_id,
                action="record_portal_document_acceptance",
                fingerprint=fingerprint,
            )
            if existing_id is not None:
                existing_acc = self.acceptances.get(existing_id)
                if existing_acc is not None:
                    return existing_acc

        if data.document_slug:
            slug = data.document_slug.strip().lower()
            doc = next((d for d in self._doc_repo.documents.values() if d.slug == slug), None)
            if doc is None:
                raise LegalDocumentNotFoundError(slug)
            if self._doc_repo._active_version_for_doc(doc.id) is None:
                raise DocumentVersionUnavailableError(slug, is_required=doc.is_required)

        if data.document_version_id is None:
            raise FamilyValidationError(
                "Explicit document_version_id is required to record document acceptance."
            )

        version = self._doc_repo.versions.get(data.document_version_id)
        if version is None or not version.is_active or version.published_at is None:
            raise FamilyValidationError(
                f"Document version '{data.document_version_id}' is not an eligible "
                "active published version."
            )
        doc = self._doc_repo.documents[version.document_id]
        if data.document_slug and doc.slug != data.document_slug.strip().lower():
            raise FamilyValidationError(
                f"Document version '{data.document_version_id}' does not belong to "
                f"document '{data.document_slug}'."
            )

        guardian = next(
            (g for g in self.guardians.values() if g.account_id == scope.account_id),
            None,
        )
        now = datetime.now(UTC)
        signer_name = (
            data.signer_name.strip()
            if data.signer_name and data.signer_name.strip()
            else (scope.account_display_name or scope.account_email)
        )
        acceptance = DocumentAcceptance(
            id=uuid.uuid4(),
            document_version_id=version.id,
            document_slug=doc.slug,
            document_type=doc.document_type,
            document_title=doc.title,
            version_number=version.version_number,
            content_sha256=version.content_sha256,
            application_id=None,
            account_id=scope.account_id,
            guardian_profile_id=guardian.id if guardian else None,
            accepted_at=now,
            signer_name=signer_name,
            signer_email=scope.account_email,
            acceptance_context=data.acceptance_context,
            created_at=now,
        )
        self.acceptances[acceptance.id] = acceptance
        if data.idempotency_key is not None and fingerprint is not None:
            self._record_mutation_receipt(
                idempotency_key=data.idempotency_key,
                account_id=scope.account_id,
                action="record_portal_document_acceptance",
                fingerprint=fingerprint,
                resource_id=acceptance.id,
                payload={"acceptance_id": str(acceptance.id)},
            )
        return acceptance

    async def record_portal_consent_decision(
        self,
        scope: PortalTxScope,
        data: RecordPortalConsentDecisionInput,
    ) -> GuardianConsent:
        fingerprint: str | None = None
        if data.idempotency_key is not None:
            fingerprint = _fingerprint_mutation(
                "record_portal_consent_decision",
                {
                    "learner_profile_id": str(data.learner_profile_id),
                    "purpose_code": data.purpose_code.strip(),
                    "document_version_id": str(data.document_version_id),
                    "status": data.status.value,
                    "signer_name": data.signer_name.strip() if data.signer_name else None,
                    "audit_metadata": data.audit_metadata,
                },
            )
            existing_id = self._check_mutation_receipt(
                idempotency_key=data.idempotency_key,
                account_id=scope.account_id,
                action="record_portal_consent_decision",
                fingerprint=fingerprint,
            )
            if existing_id is not None:
                existing_con = self.consents.get(existing_id)
                if existing_con is not None:
                    return existing_con

        guardian = next(
            (g for g in self.guardians.values() if g.account_id == scope.account_id),
            None,
        )
        if guardian is None or not self._has_verified_guardian_authority(
            scope.account_id, data.learner_profile_id
        ):
            raise ForbiddenFamilyOperationError(
                "You do not have verified guardian authority over this learner."
            )
        purpose = self._doc_repo.purposes.get(data.purpose_code.strip())
        if purpose is None or not purpose.is_active:
            raise FamilyValidationError(
                f"Consent purpose '{data.purpose_code}' does not exist or is inactive."
            )
        doc = self._doc_repo.documents[purpose.document_id]
        if self._doc_repo._active_version_for_doc(doc.id) is None:
            raise DocumentVersionUnavailableError(doc.slug, is_required=doc.is_required)

        version = self._doc_repo.versions.get(data.document_version_id)
        if version is None or not version.is_active or version.published_at is None:
            raise FamilyValidationError(
                f"Document version '{data.document_version_id}' is not an eligible "
                "active published version."
            )
        if version.document_id != purpose.document_id:
            raise FamilyValidationError(
                f"Document version '{data.document_version_id}' does not match the legal "
                f"document covering purpose '{data.purpose_code}'."
            )

        status = ConsentDecisionStatus(data.status.value)
        if status == ConsentDecisionStatus.GRANTED and any(
            c.guardian_profile_id == guardian.id
            and c.learner_profile_id == data.learner_profile_id
            and c.purpose_id == purpose.id
            and c.status == ConsentDecisionStatus.GRANTED
            for c in self.consents.values()
        ):
            raise FamilyConflictError(
                "An active granted consent already exists for this learner and purpose. "
                "Withdraw the existing consent before recording a new grant."
            )

        now = datetime.now(UTC)
        consent_id = uuid.uuid4()
        event = ConsentEvent(
            id=uuid.uuid4(),
            consent_id=consent_id,
            event_type=(
                ConsentEventType.CONSENT_GRANTED
                if status == ConsentDecisionStatus.GRANTED
                else ConsentEventType.CONSENT_DENIED
            ),
            previous_status=None,
            new_status=status,
            reason=None,
            actor_account_id=scope.account_id,
            metadata=None,
            occurred_at=now,
        )
        signer_name = (
            data.signer_name.strip()
            if data.signer_name and data.signer_name.strip()
            else (scope.account_display_name or scope.account_email)
        )
        consent = GuardianConsent(
            id=consent_id,
            purpose_id=purpose.id,
            purpose_code=purpose.code,
            purpose_category=purpose.category,
            purpose_title=purpose.title,
            is_mandatory=purpose.is_mandatory,
            document_version_id=version.id,
            document_slug=doc.slug,
            version_number=version.version_number,
            content_sha256=version.content_sha256,
            application_id=None,
            guardian_profile_id=guardian.id,
            learner_profile_id=data.learner_profile_id,
            status=status,
            decided_at=now,
            withdrawn_at=None,
            withdrawal_reason=None,
            signer_name=signer_name,
            signer_email=scope.account_email,
            audit_metadata=data.audit_metadata,
            created_at=now,
            updated_at=now,
            events=(event,),
        )
        self.consents[consent.id] = consent
        if data.idempotency_key is not None and fingerprint is not None:
            self._record_mutation_receipt(
                idempotency_key=data.idempotency_key,
                account_id=scope.account_id,
                action="record_portal_consent_decision",
                fingerprint=fingerprint,
                resource_id=consent.id,
                payload={"consent_id": str(consent.id), "status": consent.status.value},
            )
        return consent

    async def withdraw_portal_consent(
        self,
        scope: PortalTxScope,
        *,
        consent_id: uuid.UUID,
        withdrawal_reason: str | None = None,
    ) -> GuardianConsent:
        consent = self.consents.get(consent_id)
        if consent is None:
            raise ConsentNotFoundError(str(consent_id))
        guardian = next(
            (g for g in self.guardians.values() if g.account_id == scope.account_id),
            None,
        )
        if (
            guardian is None
            or consent.guardian_profile_id != guardian.id
            or consent.learner_profile_id is None
            or not self._has_verified_guardian_authority(
                scope.account_id, consent.learner_profile_id
            )
        ):
            raise ForbiddenFamilyOperationError(
                "Only the verified guardian with active record authority may withdraw consent."
            )
        if consent.status == ConsentDecisionStatus.WITHDRAWN:
            return consent
        if consent.status != ConsentDecisionStatus.GRANTED:
            raise FamilyValidationError("Only granted consent can be withdrawn.")
        if consent.status != ConsentDecisionStatus.GRANTED:
            raise FamilyValidationError("Only granted consent can be withdrawn.")

        now = datetime.now(UTC)
        clean_reason = (
            withdrawal_reason.strip() if withdrawal_reason and withdrawal_reason.strip() else None
        )
        event = ConsentEvent(
            id=uuid.uuid4(),
            consent_id=consent_id,
            event_type=ConsentEventType.CONSENT_WITHDRAWN,
            previous_status=consent.status,
            new_status=ConsentDecisionStatus.WITHDRAWN,
            reason=clean_reason,
            actor_account_id=scope.account_id,
            metadata=None,
            occurred_at=now,
        )
        updated = replace(
            consent,
            status=ConsentDecisionStatus.WITHDRAWN,
            withdrawn_at=now,
            withdrawal_reason=clean_reason,
            updated_at=now,
            events=(*consent.events, event),
        )
        self.consents[consent_id] = updated
        return updated

    async def list_admin_applications(
        self,
        scope: PortalTxScope,
        *,
        status: str | None = None,
        program_id: uuid.UUID | None = None,
        search: str | None = None,
        page: int = 1,
        page_size: int = 20,
    ) -> tuple[list[AdminApplicationSummary], int]:
        items: list[AdminApplicationSummary] = []
        for app in self.applications.values():
            if status and app.get("status") != status:
                continue
            if program_id and app.get("program_id") != program_id:
                continue
            if search and search.strip():
                s = search.strip().lower()
                g_name = app.get("guardian_name", "").lower()
                g_email = app.get("guardian_email", "").lower()
                l_name = app.get("learner_name", "").lower()
                ref = app.get("reference", "").lower()
                if s not in g_name and s not in g_email and s not in l_name and s not in ref:
                    continue
            items.append(
                AdminApplicationSummary(
                    id=app["id"],
                    reference=app["reference"],
                    program_id=app["program_id"],
                    program_title=app.get("program_title", "Program"),
                    guardian_name=app["guardian_name"],
                    guardian_email=app["guardian_email"],
                    guardian_phone=app.get("guardian_phone"),
                    guardian_relationship=app["guardian_relationship"],
                    learner_name=app["learner_name"],
                    learner_age_years=app["learner_age_years"],
                    status=app["status"],
                    submitted_at=app["submitted_at"],
                    matched_guardian_profile_id=app.get("matched_guardian_profile_id"),
                    matched_learner_profile_id=app.get("matched_learner_profile_id"),
                )
            )
        items.sort(key=lambda a: (a.submitted_at, a.id), reverse=True)
        total = len(items)
        offset = (page - 1) * page_size
        return items[offset : offset + page_size], total

    async def get_admin_application_detail(
        self,
        scope: PortalTxScope,
        application_id: uuid.UUID,
    ) -> AdminApplicationDetail | None:
        app = self.applications.get(application_id)
        if app is None:
            return None
        summary = AdminApplicationSummary(
            id=app["id"],
            reference=app["reference"],
            program_id=app["program_id"],
            program_title=app.get("program_title", "Program"),
            guardian_name=app["guardian_name"],
            guardian_email=app["guardian_email"],
            guardian_phone=app.get("guardian_phone"),
            guardian_relationship=app["guardian_relationship"],
            learner_name=app["learner_name"],
            learner_age_years=app["learner_age_years"],
            status=app["status"],
            submitted_at=app["submitted_at"],
            matched_guardian_profile_id=app.get("matched_guardian_profile_id"),
            matched_learner_profile_id=app.get("matched_learner_profile_id"),
        )
        mg_id = app.get("matched_guardian_profile_id")
        matched_g = self.guardians.get(mg_id) if isinstance(mg_id, uuid.UUID) else None
        ml_id = app.get("matched_learner_profile_id")
        matched_l = self.learners.get(ml_id) if isinstance(ml_id, uuid.UUID) else None
        acceptances = [a for a in self.acceptances.values() if a.application_id == application_id]
        consents = [c for c in self.consents.values() if c.application_id == application_id]
        return AdminApplicationDetail(
            summary=summary,
            notes=app.get("notes"),
            declaration_version=app.get("declaration_version", 1),
            declaration_accepted_at=app.get("declaration_accepted_at", app["submitted_at"]),
            matched_guardian=matched_g,
            matched_learner=matched_l,
            document_acceptances=tuple(acceptances),
            consents=tuple(consents),
            reviewed_at=app.get("reviewed_at"),
            admitted_at=self.admitted_applications.get(application_id),
            review_history=tuple(reversed(self.review_events.get(application_id, []))),
        )

    async def list_admin_programs(
        self,
        scope: PortalTxScope,
        *,
        program_ids: tuple[uuid.UUID, ...] | None = None,
    ) -> list[AdminProgramSummary]:
        results: list[AdminProgramSummary] = []
        for p in self.programs.values():
            if program_ids is not None and p["id"] not in program_ids:
                continue
            app_count = sum(1 for a in self.applications.values() if a.get("program_id") == p["id"])
            enrol_count = sum(
                1
                for a in self.applications.values()
                if a.get("program_id") == p["id"] and a.get("status") in ("approved", "admitted")
            )
            results.append(
                AdminProgramSummary(
                    id=p["id"],
                    title=p["title"],
                    slug=p["slug"],
                    pathway=p.get("pathway", "foundations"),
                    status=p.get("status", "published"),
                    min_age_years=p.get("min_age_years"),
                    max_age_years=p.get("max_age_years"),
                    capacity=p.get("capacity"),
                    applications_enabled=p.get("applications_enabled", True),
                    applications_open_at=p.get("applications_open_at"),
                    applications_close_at=p.get("applications_close_at"),
                    applications_count=app_count,
                    enrolments_count=enrol_count,
                    created_at=p.get("created_at", datetime.now(UTC)),
                )
            )
        return results

    async def get_admin_metrics(
        self,
        scope: PortalTxScope,
        *,
        program_ids: tuple[uuid.UUID, ...] | None = None,
    ) -> AdminOverviewMetrics:
        apps = [
            a
            for a in self.applications.values()
            if program_ids is None or a.get("program_id") in program_ids
        ]
        recent, _ = await self.list_admin_applications(scope, page=1, page_size=5)
        return AdminOverviewMetrics(
            applications_count=len(apps),
            submitted_applications_count=sum(1 for a in apps if a.get("status") == "submitted"),
            learner_profiles_count=len(self.learners),
            guardian_profiles_count=len(self.guardians),
            enrolments_count=sum(1 for a in apps if a.get("status") in ("approved", "admitted")),
            pending_verifications_count=sum(
                1
                for link in self.links.values()
                if link.status == GuardianAuthorityStatus.PENDING_VERIFICATION
            ),
            recent_applications=tuple(recent),
        )

    async def list_attachable_accounts(
        self,
        scope: PortalTxScope,
        *,
        search: str | None = None,
        page: int = 1,
        page_size: int = 20,
    ) -> tuple[list[AdminAccountSummary], int]:
        items: list[AdminAccountSummary] = []
        for acc in self.accounts.values():
            if acc.get("status") != "active":
                continue
            if (
                search
                and search.strip()
                and search.strip().lower() not in acc["email"].lower()
            ):
                continue
            items.append(
                AdminAccountSummary(
                    id=acc["id"],
                    email=acc["email"],
                    status=acc["status"],
                    created_at=acc.get("created_at", datetime.now(UTC)),
                )
            )
        items.sort(key=lambda a: a.created_at, reverse=True)
        total = len(items)
        offset = (page - 1) * page_size
        return items[offset : offset + page_size], total
