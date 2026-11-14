"""Query use cases for legal documents, family profiles, guardian authority, and consents."""

from __future__ import annotations

import uuid
from dataclasses import dataclass

from app.modules.people.application.errors import (
    DocumentVersionNotFoundError,
    GuardianNotFoundError,
    LearnerNotFoundError,
)
from app.modules.people.application.ports import (
    FamilyPortalRepositoryPort,
    PortalTxScope,
    PublicLegalDocumentRepositoryPort,
)
from app.modules.people.domain.entities import (
    DocumentAcceptance,
    GuardianConsent,
    GuardianProfile,
    GuardianProfileDetail,
    LearnerProfile,
    LearnerProfileDetail,
    LegalDocument,
    LegalDocumentVersion,
    PaginatedResult,
    PortalConsentHistory,
    PortalFamilyContext,
    PublishedLegalDocument,
)
from app.modules.people.domain.values import ConsentDecisionStatus


class ListPublishedLegalDocumentsUseCase:
    """List all legal documents that currently have an eligible published version."""

    def __init__(self, repository: PublicLegalDocumentRepositoryPort) -> None:
        self._repository = repository

    async def execute(self) -> list[PublishedLegalDocument]:
        return await self._repository.list_published_documents()


class GetPublishedLegalDocumentUseCase:
    """Retrieve a single published legal document, its active version, and consent purposes."""

    def __init__(self, repository: PublicLegalDocumentRepositoryPort) -> None:
        self._repository = repository

    async def execute(self, slug: str) -> PublishedLegalDocument:
        return await self._repository.get_published_document_by_slug(slug.strip().lower())


@dataclass(frozen=True)
class ListGuardiansQuery:
    """Filter and pagination parameters for listing guardian profiles."""

    search: str | None = None
    identity_verified: bool | None = None
    has_account: bool | None = None
    page: int = 1
    page_size: int = 20


class ListGuardiansUseCase:
    """List guardian profiles for an authorized administrator."""

    def __init__(self, repository: FamilyPortalRepositoryPort) -> None:
        self._repository = repository

    async def execute(
        self, scope: PortalTxScope, query: ListGuardiansQuery
    ) -> PaginatedResult[GuardianProfile]:
        items, total = await self._repository.list_guardians(
            scope,
            search=query.search.strip() if query.search and query.search.strip() else None,
            identity_verified=query.identity_verified,
            has_account=query.has_account,
            page=query.page,
            page_size=query.page_size,
        )
        return PaginatedResult(
            items=tuple(items),
            total=total,
            page=query.page,
            page_size=query.page_size,
        )


class GetGuardianDetailUseCase:
    """Retrieve complete guardian profile details, links, acceptances, and consents."""

    def __init__(self, repository: FamilyPortalRepositoryPort) -> None:
        self._repository = repository

    async def execute(self, scope: PortalTxScope, guardian_id: uuid.UUID) -> GuardianProfileDetail:
        detail = await self._repository.get_guardian_detail(scope, guardian_id)
        if detail is None:
            raise GuardianNotFoundError(str(guardian_id))
        return detail


@dataclass(frozen=True)
class ListLearnersQuery:
    """Filter and pagination parameters for listing learner profiles."""

    search: str | None = None
    has_account: bool | None = None
    page: int = 1
    page_size: int = 20


class ListLearnersUseCase:
    """List learner profiles for an authorized administrator."""

    def __init__(self, repository: FamilyPortalRepositoryPort) -> None:
        self._repository = repository

    async def execute(
        self, scope: PortalTxScope, query: ListLearnersQuery
    ) -> PaginatedResult[LearnerProfile]:
        items, total = await self._repository.list_learners(
            scope,
            search=query.search.strip() if query.search and query.search.strip() else None,
            has_account=query.has_account,
            page=query.page,
            page_size=query.page_size,
        )
        return PaginatedResult(
            items=tuple(items),
            total=total,
            page=query.page,
            page_size=query.page_size,
        )


class GetLearnerDetailUseCase:
    """Retrieve complete learner profile details, guardian links, and consents."""

    def __init__(self, repository: FamilyPortalRepositoryPort) -> None:
        self._repository = repository

    async def execute(self, scope: PortalTxScope, learner_id: uuid.UUID) -> LearnerProfileDetail:
        detail = await self._repository.get_learner_detail(scope, learner_id)
        if detail is None:
            raise LearnerNotFoundError(str(learner_id))
        return detail


@dataclass(frozen=True)
class ListAdminConsentsQuery:
    """Filter and pagination parameters for administrative consent inspection."""

    guardian_profile_id: uuid.UUID | None = None
    learner_profile_id: uuid.UUID | None = None
    application_id: uuid.UUID | None = None
    purpose_code: str | None = None
    status: ConsentDecisionStatus | None = None
    page: int = 1
    page_size: int = 20


class ListAdminConsentsUseCase:
    """List guardian consent decisions and their event trails for an administrator."""

    def __init__(self, repository: FamilyPortalRepositoryPort) -> None:
        self._repository = repository

    async def execute(
        self, scope: PortalTxScope, query: ListAdminConsentsQuery
    ) -> PaginatedResult[GuardianConsent]:
        items, total = await self._repository.list_admin_consents(
            scope,
            guardian_profile_id=query.guardian_profile_id,
            learner_profile_id=query.learner_profile_id,
            application_id=query.application_id,
            purpose_code=(
                query.purpose_code.strip()
                if query.purpose_code and query.purpose_code.strip()
                else None
            ),
            status=query.status,
            page=query.page,
            page_size=query.page_size,
        )
        return PaginatedResult(
            items=tuple(items),
            total=total,
            page=query.page,
            page_size=query.page_size,
        )


@dataclass(frozen=True)
class ListAdminDocumentAcceptancesQuery:
    """Filter and pagination parameters for administrative document acceptance inspection."""

    guardian_profile_id: uuid.UUID | None = None
    account_id: uuid.UUID | None = None
    application_id: uuid.UUID | None = None
    document_version_id: uuid.UUID | None = None
    page: int = 1
    page_size: int = 20


class ListAdminDocumentAcceptancesUseCase:
    """List legal document acceptances for an administrator."""

    def __init__(self, repository: FamilyPortalRepositoryPort) -> None:
        self._repository = repository

    async def execute(
        self, scope: PortalTxScope, query: ListAdminDocumentAcceptancesQuery
    ) -> PaginatedResult[DocumentAcceptance]:
        items, total = await self._repository.list_admin_document_acceptances(
            scope,
            guardian_profile_id=query.guardian_profile_id,
            account_id=query.account_id,
            application_id=query.application_id,
            document_version_id=query.document_version_id,
            page=query.page,
            page_size=query.page_size,
        )
        return PaginatedResult(
            items=tuple(items),
            total=total,
            page=query.page,
            page_size=query.page_size,
        )


class GetPortalFamilyContextUseCase:
    """Retrieve the authenticated guardian or learner's self-service family context."""

    def __init__(self, repository: FamilyPortalRepositoryPort) -> None:
        self._repository = repository

    async def execute(self, scope: PortalTxScope) -> PortalFamilyContext:
        return await self._repository.get_portal_family_context(scope)


class GetAuthorizedLearnerDetailUseCase:
    """Retrieve a learner profile and consents only when within the caller's verified authority."""

    def __init__(self, repository: FamilyPortalRepositoryPort) -> None:
        self._repository = repository

    async def execute(self, scope: PortalTxScope, learner_id: uuid.UUID) -> LearnerProfileDetail:
        detail = await self._repository.get_authorized_learner_detail(scope, learner_id)
        if detail is None:
            raise LearnerNotFoundError(str(learner_id))
        return detail


class GetPortalConsentHistoryUseCase:
    """Retrieve the authenticated user's authorized document acceptances and consent history."""

    def __init__(self, repository: FamilyPortalRepositoryPort) -> None:
        self._repository = repository

    async def execute(self, scope: PortalTxScope) -> PortalConsentHistory:
        return await self._repository.get_portal_consent_history(scope)


class GetAuthorizedDocumentVersionUseCase:
    """Retrieve an active published or previously accepted historical legal document version."""

    def __init__(self, repository: FamilyPortalRepositoryPort) -> None:
        self._repository = repository

    async def execute(
        self, scope: PortalTxScope, version_id: uuid.UUID
    ) -> tuple[LegalDocument, LegalDocumentVersion]:
        found = await self._repository.get_authorized_document_version(scope, version_id)
        if found is None:
            raise DocumentVersionNotFoundError(str(version_id))
        return found
