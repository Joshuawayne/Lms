"""Command use cases for administrative family management and self-service consent workflows."""

from __future__ import annotations

import uuid

from app.modules.people.application.errors import FamilyValidationError
from app.modules.people.application.ports import (
    CreateGuardianProfileInput,
    CreateLearnerProfileInput,
    CreatePendingLinkInput,
    FamilyPortalRepositoryPort,
    PortalTxScope,
    RecordAuthorityDecisionInput,
    RecordPortalConsentDecisionInput,
    RecordPortalDocumentAcceptanceInput,
    UpdateGuardianProfileInput,
    UpdateLearnerProfileInput,
)
from app.modules.people.domain.entities import (
    ApplicationProfileMatch,
    ApplicationReviewDecision,
    DocumentAcceptance,
    GuardianAuthorityCheck,
    GuardianConsent,
    GuardianLearnerLink,
    GuardianProfile,
    LearnerProfile,
)
from app.modules.people.domain.values import AuthorityCheckDecision


class CreateGuardianProfileUseCase:
    """Create a permanent guardian profile without requiring a login account."""

    def __init__(self, repository: FamilyPortalRepositoryPort) -> None:
        self._repository = repository

    async def execute(
        self, scope: PortalTxScope, data: CreateGuardianProfileInput
    ) -> GuardianProfile:
        return await self._repository.create_guardian_profile(scope, data)


class UpdateGuardianProfileUseCase:
    """Update allowlisted guardian profile fields and record attributable audit evidence."""

    def __init__(self, repository: FamilyPortalRepositoryPort) -> None:
        self._repository = repository

    async def execute(
        self, scope: PortalTxScope, data: UpdateGuardianProfileInput
    ) -> GuardianProfile:
        if len(data.audit_notes.strip()) < 5:
            raise FamilyValidationError(
                "Audit notes (at least 5 characters) are required for profile updates."
            )
        has_change = any(
            [
                data.first_name is not None,
                data.last_name is not None,
                data.email is not None,
                data.phone is not None,
                data.clear_phone,
                data.alternative_phone is not None,
                data.clear_alternative_phone,
                data.preferred_contact_channel is not None,
                data.notes is not None,
                data.clear_notes,
            ]
        )
        if not has_change:
            raise FamilyValidationError("At least one allowlisted profile field must be provided.")
        return await self._repository.update_guardian_profile(scope, data)


class AttachAccountToGuardianUseCase:
    """Attach an existing approved active account to a guardian profile."""

    def __init__(self, repository: FamilyPortalRepositoryPort) -> None:
        self._repository = repository

    async def execute(
        self,
        scope: PortalTxScope,
        *,
        guardian_id: uuid.UUID,
        account_id: uuid.UUID,
        assignment_notes: str,
    ) -> GuardianProfile:
        if len(assignment_notes.strip()) < 5:
            raise FamilyValidationError(
                "Assignment notes (at least 5 characters) are required to attach an account."
            )
        return await self._repository.attach_account_to_guardian(
            scope,
            guardian_id=guardian_id,
            account_id=account_id,
            assignment_notes=assignment_notes.strip(),
        )


class CreateLearnerProfileUseCase:
    """Create a permanent learner profile without requiring a login account."""

    def __init__(self, repository: FamilyPortalRepositoryPort) -> None:
        self._repository = repository

    async def execute(
        self, scope: PortalTxScope, data: CreateLearnerProfileInput
    ) -> LearnerProfile:
        return await self._repository.create_learner_profile(scope, data)


class UpdateLearnerProfileUseCase:
    """Update allowlisted learner profile fields and record attributable audit evidence."""

    def __init__(self, repository: FamilyPortalRepositoryPort) -> None:
        self._repository = repository

    async def execute(
        self, scope: PortalTxScope, data: UpdateLearnerProfileInput
    ) -> LearnerProfile:
        if len(data.audit_notes.strip()) < 5:
            raise FamilyValidationError(
                "Audit notes (at least 5 characters) are required for profile updates."
            )
        has_change = any(
            [
                data.first_name is not None,
                data.last_name is not None,
                data.preferred_name is not None,
                data.clear_preferred_name,
                data.gender is not None,
                data.clear_gender,
                data.emergency_contact_notes is not None,
                data.clear_emergency_contact_notes,
                data.support_needs_notes is not None,
                data.clear_support_needs_notes,
            ]
        )
        if not has_change:
            raise FamilyValidationError("At least one allowlisted profile field must be provided.")
        return await self._repository.update_learner_profile(scope, data)


class AttachAccountToLearnerUseCase:
    """Attach an existing approved active account to a learner profile."""

    def __init__(self, repository: FamilyPortalRepositoryPort) -> None:
        self._repository = repository

    async def execute(
        self,
        scope: PortalTxScope,
        *,
        learner_id: uuid.UUID,
        account_id: uuid.UUID,
        assignment_notes: str,
    ) -> LearnerProfile:
        if len(assignment_notes.strip()) < 5:
            raise FamilyValidationError(
                "Assignment notes (at least 5 characters) are required to attach an account."
            )
        return await self._repository.attach_account_to_learner(
            scope,
            learner_id=learner_id,
            account_id=account_id,
            assignment_notes=assignment_notes.strip(),
        )


class CreatePendingGuardianLearnerLinkUseCase:
    """Create a guardian-learner relationship in pending_verification status."""

    def __init__(self, repository: FamilyPortalRepositoryPort) -> None:
        self._repository = repository

    async def execute(
        self, scope: PortalTxScope, data: CreatePendingLinkInput
    ) -> GuardianLearnerLink:
        return await self._repository.create_pending_guardian_learner_link(scope, data)


class RecordGuardianAuthorityDecisionUseCase:
    """Record an administrative verification, modification, suspension, or revocation decision."""

    def __init__(self, repository: FamilyPortalRepositoryPort) -> None:
        self._repository = repository

    async def execute(
        self, scope: PortalTxScope, data: RecordAuthorityDecisionInput
    ) -> tuple[GuardianLearnerLink, GuardianAuthorityCheck]:
        if len(data.verification_method.strip()) < 3:
            raise FamilyValidationError("Verification method must be at least 3 characters.")
        if len(data.evidence_summary.strip()) < 5:
            raise FamilyValidationError("Evidence summary must be at least 5 characters.")
        if (
            data.decision == AuthorityCheckDecision.VERIFIED
            and (
                data.can_access_records is None
                or data.can_pickup is None
                or data.can_authorize_medical is None
            )
        ):
            raise FamilyValidationError(
                "Decisions granting guardian authority require explicit choices for "
                "can_access_records, can_pickup, and can_authorize_medical."
            )
        return await self._repository.record_guardian_authority_decision(scope, data)


class MatchApplicationToProfilesUseCase:
    """Match an enrolment application to permanent guardian and learner profiles."""

    def __init__(self, repository: FamilyPortalRepositoryPort) -> None:
        self._repository = repository

    async def execute(
        self,
        scope: PortalTxScope,
        *,
        application_id: uuid.UUID,
        guardian_profile_id: uuid.UUID,
        learner_profile_id: uuid.UUID,
        matching_notes: str,
    ) -> ApplicationProfileMatch:
        if len(matching_notes.strip()) < 5:
            raise FamilyValidationError("Matching notes must be at least 5 characters.")
        return await self._repository.match_application_to_profiles(
            scope,
            application_id=application_id,
            guardian_profile_id=guardian_profile_id,
            learner_profile_id=learner_profile_id,
            matching_notes=matching_notes.strip(),
        )


_REVIEW_DECISIONS = frozenset({"under_review", "approved", "rejected", "withdrawn"})


class RecordApplicationReviewDecisionUseCase:
    """Record a human admissions decision without creating a class enrolment."""

    def __init__(self, repository: FamilyPortalRepositoryPort) -> None:
        self._repository = repository

    async def execute(
        self,
        scope: PortalTxScope,
        *,
        application_id: uuid.UUID,
        decision: str,
        expected_status: str,
        decision_notes: str,
    ) -> ApplicationReviewDecision:
        if decision not in _REVIEW_DECISIONS:
            raise FamilyValidationError(
                "Review decisions must be under_review, approved, rejected, or withdrawn."
            )
        if len(decision_notes.strip()) < 5:
            raise FamilyValidationError("Decision notes must be at least 5 characters.")
        return await self._repository.record_application_review_decision(
            scope,
            application_id=application_id,
            decision=decision,
            expected_status=expected_status,
            decision_notes=decision_notes.strip(),
        )


class RecordPortalDocumentAcceptanceUseCase:
    """Record an explicit legal document version acceptance for the authenticated portal user."""

    def __init__(self, repository: FamilyPortalRepositoryPort) -> None:
        self._repository = repository

    async def execute(
        self, scope: PortalTxScope, data: RecordPortalDocumentAcceptanceInput
    ) -> DocumentAcceptance:
        return await self._repository.record_portal_document_acceptance(scope, data)


class RecordPortalConsentDecisionUseCase:
    """Record an explicit child-specific consent decision (granted or denied)."""

    def __init__(self, repository: FamilyPortalRepositoryPort) -> None:
        self._repository = repository

    async def execute(
        self, scope: PortalTxScope, data: RecordPortalConsentDecisionInput
    ) -> GuardianConsent:
        return await self._repository.record_portal_consent_decision(scope, data)


class WithdrawPortalConsentUseCase:
    """Withdraw an eligible granted consent record."""

    def __init__(self, repository: FamilyPortalRepositoryPort) -> None:
        self._repository = repository

    async def execute(
        self,
        scope: PortalTxScope,
        *,
        consent_id: uuid.UUID,
        withdrawal_reason: str | None = None,
    ) -> GuardianConsent:
        return await self._repository.withdraw_portal_consent(
            scope,
            consent_id=consent_id,
            withdrawal_reason=withdrawal_reason,
        )
