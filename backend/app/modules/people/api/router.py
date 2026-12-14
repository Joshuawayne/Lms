"""API routers for legal documents (/documents), family portal (/me), and admin people (/admin).

Enforces active account standing, capability checks, administrator MFA (aal2),
Origin + CSRF validation on all state-changing portal operations, and
``Cache-Control: no-store, private`` on all private responses.
"""

from __future__ import annotations

import uuid
from collections.abc import Generator
from contextlib import contextmanager
from typing import Annotated

from fastapi import APIRouter, Depends, Query, Request, Response, status

from app.api.dependencies import (
    get_family_portal_repository,
    get_public_legal_document_repository,
    get_settings,
)
from app.api.problem_details import ApiProblem
from app.config import Settings
from app.modules.identity.api.cookies import (
    CSRF_HEADER_NAME,
    apply_no_store_headers,
    enforce_allowed_origin,
    resolve_client_ip,
)
from app.modules.identity.api.router import _resolve_authenticated_session
from app.modules.identity.application.commands import (
    AuthenticatedSessionResult,
    hash_client_identifier,
)
from app.modules.identity.application.errors import (
    AccountPendingApprovalError,
    AccountRevokedError,
    AccountSuspendedError,
    CsrfValidationError,
    EmailVerificationRequiredError,
    InsufficientRoleError,
    MfaRequiredError,
)
from app.modules.identity.application.queries import AuthorizePortalCapabilityUseCase
from app.modules.people.api.schemas import (
    AdminAccountSummaryResponse,
    AdminApplicationDetailResponse,
    AdminApplicationSummaryResponse,
    AdminOverviewMetricsResponse,
    AdminProgramSummaryResponse,
    ApplicationProfileMatchResponse,
    ApplicationReviewDecisionResponse,
    AttachAccountRequest,
    AuthorizedDocumentVersionResponse,
    CreateGuardianProfileRequest,
    CreateLearnerProfileRequest,
    CreatePendingGuardianLearnerLinkRequest,
    DocumentAcceptanceResponse,
    GuardianAuthorityCheckResponse,
    GuardianAuthorityDecisionResponse,
    GuardianConsentResponse,
    GuardianLearnerLinkResponse,
    GuardianProfileDetailResponse,
    GuardianProfileResponse,
    LearnerProfileDetailResponse,
    LearnerProfileResponse,
    MatchApplicationProfilesRequest,
    PaginatedAccountListResponse,
    PaginatedApplicationListResponse,
    PaginatedConsentListResponse,
    PaginatedDocumentAcceptanceListResponse,
    PaginatedGuardianListResponse,
    PaginatedLearnerListResponse,
    PaginatedProgramListResponse,
    PortalConsentHistoryResponse,
    PortalFamilyContextResponse,
    PublishedLegalDocumentListResponse,
    PublishedLegalDocumentResponse,
    RecordApplicationReviewDecisionRequest,
    RecordGuardianAuthorityDecisionRequest,
    RecordPortalConsentDecisionRequest,
    RecordPortalDocumentAcceptanceRequest,
    UpdateGuardianProfileRequest,
    UpdateLearnerProfileRequest,
    WithdrawPortalConsentRequest,
)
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
    AccountAttachmentTargetNotFoundError,
    ApplicationNotFoundError,
    ConsentNotFoundError,
    DocumentVersionNotFoundError,
    DocumentVersionUnavailableError,
    FamilyConflictError,
    FamilyValidationError,
    ForbiddenFamilyOperationError,
    GuardianLearnerLinkNotFoundError,
    GuardianNotFoundError,
    LearnerNotFoundError,
    LegalDocumentNotFoundError,
    PeopleServiceUnavailableError,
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
from app.modules.people.application.queries import (
    GetAuthorizedDocumentVersionUseCase,
    GetAuthorizedLearnerDetailUseCase,
    GetGuardianDetailUseCase,
    GetLearnerDetailUseCase,
    GetPortalConsentHistoryUseCase,
    GetPortalFamilyContextUseCase,
    GetPublishedLegalDocumentUseCase,
    ListAdminConsentsQuery,
    ListAdminConsentsUseCase,
    ListAdminDocumentAcceptancesQuery,
    ListAdminDocumentAcceptancesUseCase,
    ListGuardiansQuery,
    ListGuardiansUseCase,
    ListLearnersQuery,
    ListLearnersUseCase,
    ListPublishedLegalDocumentsUseCase,
)
from app.modules.people.domain.values import ConsentDecisionStatus

documents_router = APIRouter(prefix="/documents", tags=["Documents"])
me_family_router = APIRouter(prefix="/me", tags=["Family Portal"])
admin_people_router = APIRouter(prefix="/admin", tags=["Admin People"])


def _authorize_portal_scope(
    request: Request,
    response: Response,
    settings: Settings,
    current: AuthenticatedSessionResult,
    *,
    required_capabilities: tuple[str, ...],
    require_csrf: bool = False,
) -> PortalTxScope:
    """Authorize portal capability, MFA, and optional CSRF/Origin, returning RLS scope."""
    apply_no_store_headers(response)
    if require_csrf:
        enforce_allowed_origin(request, settings)

    csrf_header = request.headers.get(CSRF_HEADER_NAME) if require_csrf else None
    use_case = AuthorizePortalCapabilityUseCase()
    try:
        verified = use_case.execute(
            current.context,
            required_capabilities=required_capabilities,
            csrf_header_token=csrf_header,
            require_csrf=require_csrf,
        )
    except CsrfValidationError as err:
        raise ApiProblem(
            status=status.HTTP_403_FORBIDDEN,
            title="CSRF Validation Failed",
            detail=err.message,
        ) from err
    except AccountPendingApprovalError as err:
        raise ApiProblem(
            status=status.HTTP_403_FORBIDDEN,
            title="Account Pending Approval",
            detail=err.message,
        ) from err
    except AccountSuspendedError as err:
        raise ApiProblem(
            status=status.HTTP_403_FORBIDDEN,
            title="Account Suspended",
            detail=err.message,
        ) from err
    except AccountRevokedError as err:
        raise ApiProblem(
            status=status.HTTP_403_FORBIDDEN,
            title="Account Access Revoked",
            detail=err.message,
        ) from err
    except EmailVerificationRequiredError as err:
        raise ApiProblem(
            status=status.HTTP_403_FORBIDDEN,
            title="Email Verification Required",
            detail=err.message,
        ) from err
    except InsufficientRoleError as err:
        raise ApiProblem(
            status=status.HTTP_403_FORBIDDEN,
            title="Insufficient Permissions",
            detail=err.message,
        ) from err
    except MfaRequiredError as err:
        raise ApiProblem(
            status=status.HTTP_403_FORBIDDEN,
            title="MFA Verification Required",
            detail=err.message,
        ) from err

    return PortalTxScope(
        account_id=verified.account.id,
        supabase_user_id=verified.account.supabase_user_id,
        session_token_hash=verified.session.token_hash,
        account_email=verified.account.email,
        account_display_name=verified.account.display_name,
        request_id=getattr(request.state, "request_id", None),
    )


@contextmanager
def _people_errors_as_problem() -> Generator[None]:
    """Translate domain and repository exceptions into RFC 9457 ApiProblem errors."""
    try:
        yield
    except (
        GuardianNotFoundError,
        LearnerNotFoundError,
        GuardianLearnerLinkNotFoundError,
        LegalDocumentNotFoundError,
        DocumentVersionNotFoundError,
        ConsentNotFoundError,
        ApplicationNotFoundError,
        AccountAttachmentTargetNotFoundError,
    ) as err:
        raise ApiProblem(
            status=status.HTTP_404_NOT_FOUND,
            title="Resource Not Found",
            detail=err.message,
        ) from err
    except DocumentVersionUnavailableError as err:
        raise ApiProblem(
            status=status.HTTP_503_SERVICE_UNAVAILABLE,
            title=(
                "Required Legal Document Unavailable"
                if err.is_required
                else "Legal Document Version Unavailable"
            ),
            detail=err.message,
        ) from err
    except ForbiddenFamilyOperationError as err:
        raise ApiProblem(
            status=status.HTTP_403_FORBIDDEN,
            title="Forbidden Family Operation",
            detail=err.message,
        ) from err
    except FamilyConflictError as err:
        raise ApiProblem(
            status=status.HTTP_409_CONFLICT,
            title="Conflict",
            detail=err.message,
        ) from err
    except FamilyValidationError as err:
        raise ApiProblem(
            status=status.HTTP_422_UNPROCESSABLE_CONTENT,
            title="Validation Failed",
            detail=err.message,
        ) from err
    except PeopleServiceUnavailableError as err:
        raise ApiProblem(
            status=status.HTTP_503_SERVICE_UNAVAILABLE,
            title="Service Unavailable",
            detail=err.message,
            headers={"Retry-After": "5", "Cache-Control": "no-store, private"},
        ) from err


# ─── Public Legal Documents (/api/v1/documents) ─────────────────────────────


@documents_router.get(
    "",
    operation_id="listPublishedLegalDocuments",
    summary="List published legal documents and active consent purposes",
)
async def list_published_documents(
    repository: Annotated[
        PublicLegalDocumentRepositoryPort,
        Depends(get_public_legal_document_repository),
    ],
) -> PublishedLegalDocumentListResponse:
    """Return all legal documents that currently have an eligible published version."""
    use_case = ListPublishedLegalDocumentsUseCase(repository)
    with _people_errors_as_problem():
        docs = await use_case.execute()
    return PublishedLegalDocumentListResponse(
        items=[PublishedLegalDocumentResponse.from_domain(d) for d in docs]
    )


@documents_router.get(
    "/{slug}",
    operation_id="getPublishedLegalDocument",
    summary="Fetch a published legal document and its active version by slug",
    responses={
        404: {"description": "Legal document slug not found"},
        503: {
            "description": (
                "Legal document has no eligible published version or persistence is unavailable"
            )
        },
    },
)
async def get_published_document(
    slug: str,
    repository: Annotated[
        PublicLegalDocumentRepositoryPort,
        Depends(get_public_legal_document_repository),
    ],
) -> PublishedLegalDocumentResponse:
    """Return the active published version and applicable consent purposes for a document."""
    use_case = GetPublishedLegalDocumentUseCase(repository)
    with _people_errors_as_problem():
        doc = await use_case.execute(slug)
    return PublishedLegalDocumentResponse.from_domain(doc)


# ─── Self-Service Family & Consent Portal (/api/v1/me) ──────────────────────


@me_family_router.get(
    "/family",
    operation_id="getMyFamilyContext",
    summary="Retrieve the authenticated guardian or learner's family context",
    responses={
        401: {"description": "Authentication required"},
        403: {"description": "Account not active or lacks family/learner capability"},
    },
)
async def get_my_family_context(
    request: Request,
    response: Response,
    settings: Annotated[Settings, Depends(get_settings)],
    current: Annotated[AuthenticatedSessionResult, Depends(_resolve_authenticated_session)],
    repository: Annotated[FamilyPortalRepositoryPort, Depends(get_family_portal_repository)],
) -> PortalFamilyContextResponse:
    """Return the caller's own guardian/learner profile, links, and authorized learners."""
    scope = _authorize_portal_scope(
        request,
        response,
        settings,
        current,
        required_capabilities=("parent:family:read", "learner:profile:read"),
    )
    use_case = GetPortalFamilyContextUseCase(repository)
    with _people_errors_as_problem():
        result = await use_case.execute(scope)
    return PortalFamilyContextResponse.from_domain(result)


@me_family_router.get(
    "/learners/{learner_id}",
    operation_id="getMyAuthorizedLearner",
    summary="Retrieve a learner profile within the caller's verified authority",
    responses={
        401: {"description": "Authentication required"},
        403: {"description": "Account not active or lacks family/learner capability"},
        404: {"description": "Learner not found or outside verified guardian authority"},
    },
)
async def get_my_authorized_learner(
    learner_id: uuid.UUID,
    request: Request,
    response: Response,
    settings: Annotated[Settings, Depends(get_settings)],
    current: Annotated[AuthenticatedSessionResult, Depends(_resolve_authenticated_session)],
    repository: Annotated[FamilyPortalRepositoryPort, Depends(get_family_portal_repository)],
) -> LearnerProfileDetailResponse:
    """Return a learner profile and its consent decisions only when authorized."""
    scope = _authorize_portal_scope(
        request,
        response,
        settings,
        current,
        required_capabilities=("parent:family:read", "learner:profile:read"),
    )
    use_case = GetAuthorizedLearnerDetailUseCase(repository)
    with _people_errors_as_problem():
        detail = await use_case.execute(scope, learner_id)
    return LearnerProfileDetailResponse.from_domain(detail)


@me_family_router.get(
    "/consents",
    operation_id="getMyConsentHistory",
    summary="Retrieve the authenticated user's document acceptances and consent history",
    responses={
        401: {"description": "Authentication required"},
        403: {"description": "Account not active or lacks family/learner capability"},
    },
)
async def get_my_consent_history(
    request: Request,
    response: Response,
    settings: Annotated[Settings, Depends(get_settings)],
    current: Annotated[AuthenticatedSessionResult, Depends(_resolve_authenticated_session)],
    repository: Annotated[FamilyPortalRepositoryPort, Depends(get_family_portal_repository)],
) -> PortalConsentHistoryResponse:
    """Return authorized legal document acceptances and child-specific consent records."""
    scope = _authorize_portal_scope(
        request,
        response,
        settings,
        current,
        required_capabilities=("parent:family:read", "learner:profile:read"),
    )
    use_case = GetPortalConsentHistoryUseCase(repository)
    with _people_errors_as_problem():
        history = await use_case.execute(scope)
    return PortalConsentHistoryResponse.from_domain(history)


@me_family_router.get(
    "/document-versions/{version_id}",
    operation_id="getMyAuthorizedDocumentVersion",
    summary="Retrieve an active published or previously accepted legal document version",
    responses={
        401: {"description": "Authentication required"},
        403: {"description": "Account not active or lacks portal capability"},
        404: {"description": "Document version not found or not accessible"},
    },
)
async def get_my_authorized_document_version(
    version_id: uuid.UUID,
    request: Request,
    response: Response,
    settings: Annotated[Settings, Depends(get_settings)],
    current: Annotated[AuthenticatedSessionResult, Depends(_resolve_authenticated_session)],
    repository: Annotated[FamilyPortalRepositoryPort, Depends(get_family_portal_repository)],
) -> AuthorizedDocumentVersionResponse:
    """Return the exact wording and SHA-256 digest of a published or previously accepted version."""
    scope = _authorize_portal_scope(
        request,
        response,
        settings,
        current,
        required_capabilities=(
            "parent:family:read",
            "learner:profile:read",
            "admin:people:read",
        ),
    )
    use_case = GetAuthorizedDocumentVersionUseCase(repository)
    with _people_errors_as_problem():
        doc, version = await use_case.execute(scope, version_id)
    return AuthorizedDocumentVersionResponse.from_domain(doc, version)


@me_family_router.post(
    "/document-acceptances",
    operation_id="recordMyDocumentAcceptance",
    status_code=status.HTTP_201_CREATED,
    summary="Record an explicit legal document version acceptance",
    responses={
        401: {"description": "Authentication required"},
        403: {"description": "CSRF validation failed or insufficient permissions"},
        404: {"description": "Legal document slug not found"},
        422: {"description": "Missing or invalid document version reference"},
        503: {"description": "Required legal document has no eligible published version"},
    },
)
async def record_my_document_acceptance(
    payload: RecordPortalDocumentAcceptanceRequest,
    request: Request,
    response: Response,
    settings: Annotated[Settings, Depends(get_settings)],
    current: Annotated[AuthenticatedSessionResult, Depends(_resolve_authenticated_session)],
    repository: Annotated[FamilyPortalRepositoryPort, Depends(get_family_portal_repository)],
) -> DocumentAcceptanceResponse:
    """Record a terms acceptance or privacy acknowledgement for the authenticated portal user."""
    scope = _authorize_portal_scope(
        request,
        response,
        settings,
        current,
        required_capabilities=("parent:consents:write", "learner:profile:read"),
        require_csrf=True,
    )
    client_ip = resolve_client_ip(request, settings)
    raw_ua = request.headers.get("User-Agent")
    use_case = RecordPortalDocumentAcceptanceUseCase(repository)
    with _people_errors_as_problem():
        acceptance = await use_case.execute(
            scope,
            RecordPortalDocumentAcceptanceInput(
                document_version_id=payload.document_version_id,
                document_slug=payload.document_slug,
                signer_name=payload.signer_name,
                signer_ip_hash=hash_client_identifier(client_ip),
                signer_user_agent_summary=(
                    raw_ua.strip()[:255] if raw_ua and raw_ua.strip() else None
                ),
                acceptance_context=payload.acceptance_context,
                idempotency_key=payload.idempotency_key,
            ),
        )
    return DocumentAcceptanceResponse.from_domain(acceptance)


@me_family_router.post(
    "/consents",
    operation_id="recordMyConsentDecision",
    status_code=status.HTTP_201_CREATED,
    summary="Record an explicit child-specific consent decision (granted or denied)",
    responses={
        401: {"description": "Authentication required"},
        403: {"description": "CSRF validation failed or no verified guardian authority"},
        409: {"description": "Active granted consent already exists for this learner and purpose"},
        422: {"description": "Invalid purpose or document version binding"},
        503: {"description": "Covering legal document has no eligible published version"},
    },
)
async def record_my_consent_decision(
    payload: RecordPortalConsentDecisionRequest,
    request: Request,
    response: Response,
    settings: Annotated[Settings, Depends(get_settings)],
    current: Annotated[AuthenticatedSessionResult, Depends(_resolve_authenticated_session)],
    repository: Annotated[FamilyPortalRepositoryPort, Depends(get_family_portal_repository)],
) -> GuardianConsentResponse:
    """Record an explicit granted or denied consent decision for an authorized learner."""
    scope = _authorize_portal_scope(
        request,
        response,
        settings,
        current,
        required_capabilities=("parent:consents:write",),
        require_csrf=True,
    )
    client_ip = resolve_client_ip(request, settings)
    raw_ua = request.headers.get("User-Agent")
    use_case = RecordPortalConsentDecisionUseCase(repository)
    with _people_errors_as_problem():
        consent = await use_case.execute(
            scope,
            RecordPortalConsentDecisionInput(
                learner_profile_id=payload.learner_profile_id,
                purpose_code=payload.purpose_code,
                document_version_id=payload.document_version_id,
                status=payload.status,
                signer_name=payload.signer_name,
                signer_ip_hash=hash_client_identifier(client_ip),
                signer_user_agent_summary=(
                    raw_ua.strip()[:255] if raw_ua and raw_ua.strip() else None
                ),
                audit_metadata=payload.audit_metadata,
                idempotency_key=payload.idempotency_key,
            ),
        )
    return GuardianConsentResponse.from_domain(consent)


@me_family_router.post(
    "/consents/{consent_id}/withdraw",
    operation_id="withdrawMyConsent",
    summary="Withdraw an eligible granted consent decision",
    responses={
        401: {"description": "Authentication required"},
        403: {"description": "CSRF validation failed or unauthorized to withdraw this consent"},
        404: {"description": "Consent record not found"},
        422: {"description": "Consent is already withdrawn or was denied"},
    },
)
async def withdraw_my_consent(
    consent_id: uuid.UUID,
    payload: WithdrawPortalConsentRequest,
    request: Request,
    response: Response,
    settings: Annotated[Settings, Depends(get_settings)],
    current: Annotated[AuthenticatedSessionResult, Depends(_resolve_authenticated_session)],
    repository: Annotated[FamilyPortalRepositoryPort, Depends(get_family_portal_repository)],
) -> GuardianConsentResponse:
    """Withdraw a granted consent decision; explanation is optional."""
    scope = _authorize_portal_scope(
        request,
        response,
        settings,
        current,
        required_capabilities=("parent:consents:write",),
        require_csrf=True,
    )
    use_case = WithdrawPortalConsentUseCase(repository)
    with _people_errors_as_problem():
        consent = await use_case.execute(
            scope,
            consent_id=consent_id,
            withdrawal_reason=payload.withdrawal_reason,
        )
    return GuardianConsentResponse.from_domain(consent)


# ─── Protected Administrator Operations (/api/v1/admin) ─────────────────────


@admin_people_router.get(
    "/guardians",
    operation_id="listAdminGuardians",
    summary="List and filter guardian profiles (administrator aal2)",
)
async def list_admin_guardians(
    request: Request,
    response: Response,
    settings: Annotated[Settings, Depends(get_settings)],
    current: Annotated[AuthenticatedSessionResult, Depends(_resolve_authenticated_session)],
    repository: Annotated[FamilyPortalRepositoryPort, Depends(get_family_portal_repository)],
    search: Annotated[str | None, Query(max_length=100)] = None,
    identity_verified: Annotated[bool | None, Query()] = None,
    has_account: Annotated[bool | None, Query()] = None,
    page: Annotated[int, Query(ge=1)] = 1,
    page_size: Annotated[int, Query(ge=1, le=100)] = 20,
) -> PaginatedGuardianListResponse:
    """Return a paginated list of guardian profiles for an authenticated administrator."""
    scope = _authorize_portal_scope(
        request,
        response,
        settings,
        current,
        required_capabilities=("admin:people:read",),
    )
    use_case = ListGuardiansUseCase(repository)
    with _people_errors_as_problem():
        result = await use_case.execute(
            scope,
            ListGuardiansQuery(
                search=search,
                identity_verified=identity_verified,
                has_account=has_account,
                page=page,
                page_size=page_size,
            ),
        )
    return PaginatedGuardianListResponse.from_domain(result)


@admin_people_router.post(
    "/guardians",
    operation_id="createAdminGuardian",
    status_code=status.HTTP_201_CREATED,
    summary="Create a guardian profile without requiring a login account (administrator aal2)",
)
async def create_admin_guardian(
    payload: CreateGuardianProfileRequest,
    request: Request,
    response: Response,
    settings: Annotated[Settings, Depends(get_settings)],
    current: Annotated[AuthenticatedSessionResult, Depends(_resolve_authenticated_session)],
    repository: Annotated[FamilyPortalRepositoryPort, Depends(get_family_portal_repository)],
) -> GuardianProfileResponse:
    """Create a permanent guardian identity record."""
    scope = _authorize_portal_scope(
        request,
        response,
        settings,
        current,
        required_capabilities=("admin:people:write",),
        require_csrf=True,
    )
    use_case = CreateGuardianProfileUseCase(repository)
    with _people_errors_as_problem():
        profile = await use_case.execute(
            scope,
            CreateGuardianProfileInput(
                first_name=payload.first_name,
                last_name=payload.last_name,
                email=payload.email,
                phone=payload.phone,
                alternative_phone=payload.alternative_phone,
                preferred_contact_channel=payload.preferred_contact_channel,
                identity_verified=payload.identity_verified,
                notes=payload.notes,
                idempotency_key=payload.idempotency_key,
            ),
        )
    return GuardianProfileResponse.from_domain(profile)


@admin_people_router.get(
    "/guardians/{guardian_id}",
    operation_id="getAdminGuardianDetail",
    summary="Fetch complete guardian profile, relationships, and consent evidence",
)
async def get_admin_guardian_detail(
    guardian_id: uuid.UUID,
    request: Request,
    response: Response,
    settings: Annotated[Settings, Depends(get_settings)],
    current: Annotated[AuthenticatedSessionResult, Depends(_resolve_authenticated_session)],
    repository: Annotated[FamilyPortalRepositoryPort, Depends(get_family_portal_repository)],
) -> GuardianProfileDetailResponse:
    """Return a guardian profile with its relationship links, acceptances, and consents."""
    scope = _authorize_portal_scope(
        request,
        response,
        settings,
        current,
        required_capabilities=("admin:people:read",),
    )
    use_case = GetGuardianDetailUseCase(repository)
    with _people_errors_as_problem():
        detail = await use_case.execute(scope, guardian_id)
    return GuardianProfileDetailResponse.from_domain(detail)


@admin_people_router.patch(
    "/guardians/{guardian_id}",
    operation_id="updateAdminGuardian",
    summary="Update allowlisted guardian profile fields with audit evidence",
)
async def update_admin_guardian(
    guardian_id: uuid.UUID,
    payload: UpdateGuardianProfileRequest,
    request: Request,
    response: Response,
    settings: Annotated[Settings, Depends(get_settings)],
    current: Annotated[AuthenticatedSessionResult, Depends(_resolve_authenticated_session)],
    repository: Annotated[FamilyPortalRepositoryPort, Depends(get_family_portal_repository)],
) -> GuardianProfileResponse:
    """Update allowlisted contact and identity fields on a guardian profile."""
    scope = _authorize_portal_scope(
        request,
        response,
        settings,
        current,
        required_capabilities=("admin:people:write",),
        require_csrf=True,
    )
    use_case = UpdateGuardianProfileUseCase(repository)
    with _people_errors_as_problem():
        profile = await use_case.execute(
            scope,
            UpdateGuardianProfileInput(
                guardian_id=guardian_id,
                audit_notes=payload.audit_notes,
                expected_updated_at=payload.expected_updated_at,
                first_name=payload.first_name,
                last_name=payload.last_name,
                email=payload.email,
                phone=payload.phone,
                clear_phone=payload.clear_phone,
                alternative_phone=payload.alternative_phone,
                clear_alternative_phone=payload.clear_alternative_phone,
                preferred_contact_channel=payload.preferred_contact_channel,
                notes=payload.notes,
                clear_notes=payload.clear_notes,
            ),
        )
    return GuardianProfileResponse.from_domain(profile)


@admin_people_router.post(
    "/guardians/{guardian_id}/account-attachment",
    operation_id="attachAccountToGuardian",
    summary="Attach an existing approved active account to a guardian profile",
)
async def attach_admin_guardian_account(
    guardian_id: uuid.UUID,
    payload: AttachAccountRequest,
    request: Request,
    response: Response,
    settings: Annotated[Settings, Depends(get_settings)],
    current: Annotated[AuthenticatedSessionResult, Depends(_resolve_authenticated_session)],
    repository: Annotated[FamilyPortalRepositoryPort, Depends(get_family_portal_repository)],
) -> GuardianProfileResponse:
    """Attach an active portal account to a guardian profile and link pre-account acceptances."""
    scope = _authorize_portal_scope(
        request,
        response,
        settings,
        current,
        required_capabilities=("admin:accounts:attach",),
        require_csrf=True,
    )
    use_case = AttachAccountToGuardianUseCase(repository)
    with _people_errors_as_problem():
        profile = await use_case.execute(
            scope,
            guardian_id=guardian_id,
            account_id=payload.account_id,
            assignment_notes=payload.assignment_notes,
        )
    return GuardianProfileResponse.from_domain(profile)


@admin_people_router.get(
    "/learners",
    operation_id="listAdminLearners",
    summary="List and filter learner profiles (administrator aal2)",
)
async def list_admin_learners(
    request: Request,
    response: Response,
    settings: Annotated[Settings, Depends(get_settings)],
    current: Annotated[AuthenticatedSessionResult, Depends(_resolve_authenticated_session)],
    repository: Annotated[FamilyPortalRepositoryPort, Depends(get_family_portal_repository)],
    search: Annotated[str | None, Query(max_length=100)] = None,
    has_account: Annotated[bool | None, Query()] = None,
    page: Annotated[int, Query(ge=1)] = 1,
    page_size: Annotated[int, Query(ge=1, le=100)] = 20,
) -> PaginatedLearnerListResponse:
    """Return a paginated list of learner profiles for an authenticated administrator."""
    scope = _authorize_portal_scope(
        request,
        response,
        settings,
        current,
        required_capabilities=("admin:people:read",),
    )
    use_case = ListLearnersUseCase(repository)
    with _people_errors_as_problem():
        result = await use_case.execute(
            scope,
            ListLearnersQuery(
                search=search,
                has_account=has_account,
                page=page,
                page_size=page_size,
            ),
        )
    return PaginatedLearnerListResponse.from_domain(result)


@admin_people_router.post(
    "/learners",
    operation_id="createAdminLearner",
    status_code=status.HTTP_201_CREATED,
    summary="Create a learner profile without requiring a login account (administrator aal2)",
)
async def create_admin_learner(
    payload: CreateLearnerProfileRequest,
    request: Request,
    response: Response,
    settings: Annotated[Settings, Depends(get_settings)],
    current: Annotated[AuthenticatedSessionResult, Depends(_resolve_authenticated_session)],
    repository: Annotated[FamilyPortalRepositoryPort, Depends(get_family_portal_repository)],
) -> LearnerProfileResponse:
    """Create a permanent learner identity record."""
    scope = _authorize_portal_scope(
        request,
        response,
        settings,
        current,
        required_capabilities=("admin:people:write",),
        require_csrf=True,
    )
    use_case = CreateLearnerProfileUseCase(repository)
    with _people_errors_as_problem():
        profile = await use_case.execute(
            scope,
            CreateLearnerProfileInput(
                first_name=payload.first_name,
                last_name=payload.last_name,
                preferred_name=payload.preferred_name,
                date_of_birth=payload.date_of_birth,
                gender=payload.gender,
                emergency_contact_notes=payload.emergency_contact_notes,
                support_needs_notes=payload.support_needs_notes,
                idempotency_key=payload.idempotency_key,
            ),
        )
    return LearnerProfileResponse.from_domain(profile)


@admin_people_router.get(
    "/learners/{learner_id}",
    operation_id="getAdminLearnerDetail",
    summary="Fetch complete learner profile, guardian links, and consent records",
)
async def get_admin_learner_detail(
    learner_id: uuid.UUID,
    request: Request,
    response: Response,
    settings: Annotated[Settings, Depends(get_settings)],
    current: Annotated[AuthenticatedSessionResult, Depends(_resolve_authenticated_session)],
    repository: Annotated[FamilyPortalRepositoryPort, Depends(get_family_portal_repository)],
) -> LearnerProfileDetailResponse:
    """Return a learner profile with its guardian relationships and consent history."""
    scope = _authorize_portal_scope(
        request,
        response,
        settings,
        current,
        required_capabilities=("admin:people:read",),
    )
    use_case = GetLearnerDetailUseCase(repository)
    with _people_errors_as_problem():
        detail = await use_case.execute(scope, learner_id)
    return LearnerProfileDetailResponse.from_domain(detail)


@admin_people_router.patch(
    "/learners/{learner_id}",
    operation_id="updateAdminLearner",
    summary="Update allowlisted learner profile fields with audit evidence",
)
async def update_admin_learner(
    learner_id: uuid.UUID,
    payload: UpdateLearnerProfileRequest,
    request: Request,
    response: Response,
    settings: Annotated[Settings, Depends(get_settings)],
    current: Annotated[AuthenticatedSessionResult, Depends(_resolve_authenticated_session)],
    repository: Annotated[FamilyPortalRepositoryPort, Depends(get_family_portal_repository)],
) -> LearnerProfileResponse:
    """Update allowlisted fields on a learner profile."""
    scope = _authorize_portal_scope(
        request,
        response,
        settings,
        current,
        required_capabilities=("admin:people:write",),
        require_csrf=True,
    )
    use_case = UpdateLearnerProfileUseCase(repository)
    with _people_errors_as_problem():
        profile = await use_case.execute(
            scope,
            UpdateLearnerProfileInput(
                learner_id=learner_id,
                audit_notes=payload.audit_notes,
                expected_updated_at=payload.expected_updated_at,
                first_name=payload.first_name,
                last_name=payload.last_name,
                preferred_name=payload.preferred_name,
                clear_preferred_name=payload.clear_preferred_name,
                gender=payload.gender,
                clear_gender=payload.clear_gender,
                emergency_contact_notes=payload.emergency_contact_notes,
                clear_emergency_contact_notes=payload.clear_emergency_contact_notes,
                support_needs_notes=payload.support_needs_notes,
                clear_support_needs_notes=payload.clear_support_needs_notes,
            ),
        )
    return LearnerProfileResponse.from_domain(profile)


@admin_people_router.post(
    "/learners/{learner_id}/account-attachment",
    operation_id="attachAccountToLearner",
    summary="Attach an existing approved active account to a learner profile",
)
async def attach_admin_learner_account(
    learner_id: uuid.UUID,
    payload: AttachAccountRequest,
    request: Request,
    response: Response,
    settings: Annotated[Settings, Depends(get_settings)],
    current: Annotated[AuthenticatedSessionResult, Depends(_resolve_authenticated_session)],
    repository: Annotated[FamilyPortalRepositoryPort, Depends(get_family_portal_repository)],
) -> LearnerProfileResponse:
    """Attach an active portal account to a learner profile."""
    scope = _authorize_portal_scope(
        request,
        response,
        settings,
        current,
        required_capabilities=("admin:accounts:attach",),
        require_csrf=True,
    )
    use_case = AttachAccountToLearnerUseCase(repository)
    with _people_errors_as_problem():
        profile = await use_case.execute(
            scope,
            learner_id=learner_id,
            account_id=payload.account_id,
            assignment_notes=payload.assignment_notes,
        )
    return LearnerProfileResponse.from_domain(profile)


@admin_people_router.post(
    "/guardian-learner-links",
    operation_id="createAdminGuardianLearnerLink",
    status_code=status.HTTP_201_CREATED,
    summary="Create a guardian-learner relationship in pending_verification status",
)
async def create_admin_guardian_learner_link(
    payload: CreatePendingGuardianLearnerLinkRequest,
    request: Request,
    response: Response,
    settings: Annotated[Settings, Depends(get_settings)],
    current: Annotated[AuthenticatedSessionResult, Depends(_resolve_authenticated_session)],
    repository: Annotated[FamilyPortalRepositoryPort, Depends(get_family_portal_repository)],
) -> GuardianLearnerLinkResponse:
    """Create a pending guardian-learner relationship link."""
    scope = _authorize_portal_scope(
        request,
        response,
        settings,
        current,
        required_capabilities=("admin:people:write",),
        require_csrf=True,
    )
    use_case = CreatePendingGuardianLearnerLinkUseCase(repository)
    with _people_errors_as_problem():
        link = await use_case.execute(
            scope,
            CreatePendingLinkInput(
                guardian_profile_id=payload.guardian_profile_id,
                learner_profile_id=payload.learner_profile_id,
                relationship=payload.relationship,
                authority_scope=payload.authority_scope,
                is_primary_contact=payload.is_primary_contact,
                notes=payload.notes,
                idempotency_key=payload.idempotency_key,
            ),
        )
    return GuardianLearnerLinkResponse.from_domain(link)


@admin_people_router.post(
    "/guardian-learner-links/{link_id}/decisions",
    operation_id="recordAdminGuardianAuthorityDecision",
    summary="Record verification, modification, suspension, rejection, or revocation decision",
)
async def record_admin_guardian_authority_decision(
    link_id: uuid.UUID,
    payload: RecordGuardianAuthorityDecisionRequest,
    request: Request,
    response: Response,
    settings: Annotated[Settings, Depends(get_settings)],
    current: Annotated[AuthenticatedSessionResult, Depends(_resolve_authenticated_session)],
    repository: Annotated[FamilyPortalRepositoryPort, Depends(get_family_portal_repository)],
) -> GuardianAuthorityDecisionResponse:
    """Record an administrative authority verification decision and audit check."""
    scope = _authorize_portal_scope(
        request,
        response,
        settings,
        current,
        required_capabilities=("admin:authority:verify",),
        require_csrf=True,
    )
    use_case = RecordGuardianAuthorityDecisionUseCase(repository)
    with _people_errors_as_problem():
        link, latest_check = await use_case.execute(
            scope,
            RecordAuthorityDecisionInput(
                link_id=link_id,
                decision=payload.decision,
                verification_method=payload.verification_method,
                evidence_summary=payload.evidence_summary,
                expected_status=payload.expected_status,
                authority_scope=payload.authority_scope,
                can_access_records=payload.can_access_records,
                can_pickup=payload.can_pickup,
                can_authorize_medical=payload.can_authorize_medical,
                expires_at=payload.expires_at,
                adult_authorization_evidence=payload.adult_authorization_evidence,
                learner_date_of_birth=payload.learner_date_of_birth,
                metadata=payload.metadata,
                idempotency_key=payload.idempotency_key,
            ),
        )
    return GuardianAuthorityDecisionResponse(
        relationship=GuardianLearnerLinkResponse.from_domain(link),
        latest_check=GuardianAuthorityCheckResponse.from_domain(latest_check),
    )


@admin_people_router.post(
    "/applications/{application_id}/profile-match",
    operation_id="matchAdminApplicationToProfiles",
    summary="Match an enrolment application to permanent guardian and learner profiles",
)
async def match_admin_application_to_profiles(
    application_id: uuid.UUID,
    payload: MatchApplicationProfilesRequest,
    request: Request,
    response: Response,
    settings: Annotated[Settings, Depends(get_settings)],
    current: Annotated[AuthenticatedSessionResult, Depends(_resolve_authenticated_session)],
    repository: Annotated[FamilyPortalRepositoryPort, Depends(get_family_portal_repository)],
) -> ApplicationProfileMatchResponse:
    """Link an enrolment application and its pre-account evidence to permanent profiles."""
    scope = _authorize_portal_scope(
        request,
        response,
        settings,
        current,
        required_capabilities=("admin:applications:match",),
        require_csrf=True,
    )
    use_case = MatchApplicationToProfilesUseCase(repository)
    with _people_errors_as_problem():
        match = await use_case.execute(
            scope,
            application_id=application_id,
            guardian_profile_id=payload.guardian_profile_id,
            learner_profile_id=payload.learner_profile_id,
            matching_notes=payload.matching_notes,
        )
    return ApplicationProfileMatchResponse.from_domain(match)


@admin_people_router.post(
    "/applications/{application_id}/review-decision",
    operation_id="recordAdminApplicationReviewDecision",
    summary="Record a human admissions decision without creating an enrolment",
)
async def record_admin_application_review_decision(
    application_id: uuid.UUID,
    payload: RecordApplicationReviewDecisionRequest,
    request: Request,
    response: Response,
    settings: Annotated[Settings, Depends(get_settings)],
    current: Annotated[AuthenticatedSessionResult, Depends(_resolve_authenticated_session)],
    repository: Annotated[FamilyPortalRepositoryPort, Depends(get_family_portal_repository)],
) -> ApplicationReviewDecisionResponse:
    """Move an application through review.

    Approval stamps admitted_at and does not enrol the learner.
    """
    scope = _authorize_portal_scope(
        request,
        response,
        settings,
        current,
        required_capabilities=("admin:applications:match",),
        require_csrf=True,
    )
    use_case = RecordApplicationReviewDecisionUseCase(repository)
    with _people_errors_as_problem():
        decision = await use_case.execute(
            scope,
            application_id=application_id,
            decision=payload.decision,
            expected_status=payload.expected_status,
            decision_notes=payload.decision_notes,
        )
    return ApplicationReviewDecisionResponse.from_domain(decision)


@admin_people_router.get(
    "/consents",
    operation_id="listAdminConsents",
    summary="List guardian consent decisions and event history (administrator aal2)",
)
async def list_admin_consents(
    request: Request,
    response: Response,
    settings: Annotated[Settings, Depends(get_settings)],
    current: Annotated[AuthenticatedSessionResult, Depends(_resolve_authenticated_session)],
    repository: Annotated[FamilyPortalRepositoryPort, Depends(get_family_portal_repository)],
    guardian_profile_id: Annotated[uuid.UUID | None, Query()] = None,
    learner_profile_id: Annotated[uuid.UUID | None, Query()] = None,
    application_id: Annotated[uuid.UUID | None, Query()] = None,
    purpose_code: Annotated[str | None, Query(max_length=50)] = None,
    consent_status: Annotated[
        ConsentDecisionStatus | None,
        Query(alias="status"),
    ] = None,
    page: Annotated[int, Query(ge=1)] = 1,
    page_size: Annotated[int, Query(ge=1, le=100)] = 20,
) -> PaginatedConsentListResponse:
    """Return a paginated list of consent records and their audit event trails."""
    scope = _authorize_portal_scope(
        request,
        response,
        settings,
        current,
        required_capabilities=("admin:people:read",),
    )
    use_case = ListAdminConsentsUseCase(repository)
    with _people_errors_as_problem():
        result = await use_case.execute(
            scope,
            ListAdminConsentsQuery(
                guardian_profile_id=guardian_profile_id,
                learner_profile_id=learner_profile_id,
                application_id=application_id,
                purpose_code=purpose_code,
                status=consent_status,
                page=page,
                page_size=page_size,
            ),
        )
    return PaginatedConsentListResponse.from_domain(result)


@admin_people_router.get(
    "/document-acceptances",
    operation_id="listAdminDocumentAcceptances",
    summary="List legal document acceptances (administrator aal2)",
)
async def list_admin_document_acceptances(
    request: Request,
    response: Response,
    settings: Annotated[Settings, Depends(get_settings)],
    current: Annotated[AuthenticatedSessionResult, Depends(_resolve_authenticated_session)],
    repository: Annotated[FamilyPortalRepositoryPort, Depends(get_family_portal_repository)],
    guardian_profile_id: Annotated[uuid.UUID | None, Query()] = None,
    account_id: Annotated[uuid.UUID | None, Query()] = None,
    application_id: Annotated[uuid.UUID | None, Query()] = None,
    document_version_id: Annotated[uuid.UUID | None, Query()] = None,
    page: Annotated[int, Query(ge=1)] = 1,
    page_size: Annotated[int, Query(ge=1, le=100)] = 20,
) -> PaginatedDocumentAcceptanceListResponse:
    """Return a paginated list of legal document acceptances."""
    scope = _authorize_portal_scope(
        request,
        response,
        settings,
        current,
        required_capabilities=("admin:people:read",),
    )
    use_case = ListAdminDocumentAcceptancesUseCase(repository)
    with _people_errors_as_problem():
        result = await use_case.execute(
            scope,
            ListAdminDocumentAcceptancesQuery(
                guardian_profile_id=guardian_profile_id,
                account_id=account_id,
                application_id=application_id,
                document_version_id=document_version_id,
                page=page,
                page_size=page_size,
            ),
        )
    return PaginatedDocumentAcceptanceListResponse.from_domain(result)


# ─── Admin Applications Inbox & Catalogue ───────────────────────────────────


@admin_people_router.get(
    "/applications",
    operation_id="listAdminApplications",
    summary="List enrolment applications for administrative review",
    responses={
        401: {"description": "Authentication required"},
        403: {"description": "Administrator with admin:applications:match capability required"},
        503: {"description": "Persistence layer temporarily unavailable"},
    },
)
async def list_admin_applications(
    request: Request,
    response: Response,
    settings: Annotated[Settings, Depends(get_settings)],
    current: Annotated[AuthenticatedSessionResult, Depends(_resolve_authenticated_session)],
    repository: Annotated[FamilyPortalRepositoryPort, Depends(get_family_portal_repository)],
    status: Annotated[str | None, Query(description="Filter by application status")] = None,
    program_id: Annotated[uuid.UUID | None, Query(description="Filter by program ID")] = None,
    search: Annotated[str | None, Query(description="Search by applicant or learner")] = None,
    page: Annotated[int, Query(ge=1, description="Page number")] = 1,
    page_size: Annotated[int, Query(ge=1, le=100, description="Items per page")] = 20,
) -> PaginatedApplicationListResponse:
    """Return a paginated list of enrolment applications for administrative review."""
    scope = _authorize_portal_scope(
        request,
        response,
        settings,
        current,
        required_capabilities=("admin:applications:match",),
    )
    with _people_errors_as_problem():
        items, total = await repository.list_admin_applications(
            scope,
            status=status,
            program_id=program_id,
            search=search,
            page=page,
            page_size=page_size,
        )
    total_pages = 0 if total == 0 else (total + page_size - 1) // page_size
    return PaginatedApplicationListResponse(
        items=[AdminApplicationSummaryResponse.from_domain(item) for item in items],
        total=total,
        page=page,
        page_size=page_size,
        total_pages=total_pages,
    )


@admin_people_router.get(
    "/applications/{application_id}",
    operation_id="getAdminApplicationDetail",
    summary="Get complete enrolment application details for review",
    responses={
        401: {"description": "Authentication required"},
        403: {"description": "Administrator with admin:applications:match capability required"},
        404: {"description": "Application not found"},
        503: {"description": "Persistence layer temporarily unavailable"},
    },
)
async def get_admin_application_detail(
    application_id: uuid.UUID,
    request: Request,
    response: Response,
    settings: Annotated[Settings, Depends(get_settings)],
    current: Annotated[AuthenticatedSessionResult, Depends(_resolve_authenticated_session)],
    repository: Annotated[FamilyPortalRepositoryPort, Depends(get_family_portal_repository)],
) -> AdminApplicationDetailResponse:
    """Return detailed application submission data, matched profiles, and legal records."""
    scope = _authorize_portal_scope(
        request,
        response,
        settings,
        current,
        required_capabilities=("admin:applications:match",),
    )
    with _people_errors_as_problem():
        detail = await repository.get_admin_application_detail(scope, application_id)
    if detail is None:
        raise ApiProblem(
            status=status.HTTP_404_NOT_FOUND,
            title="Application Not Found",
            detail=f"Enrolment application '{application_id}' does not exist.",
        )
    return AdminApplicationDetailResponse.from_domain(detail)


@admin_people_router.get(
    "/programs",
    operation_id="listAdminPrograms",
    summary="List program catalogue for administrator view",
    responses={
        401: {"description": "Authentication required"},
        403: {"description": "Administrator with admin:programs:read capability required"},
        503: {"description": "Persistence layer temporarily unavailable"},
    },
)
async def list_admin_programs(
    request: Request,
    response: Response,
    settings: Annotated[Settings, Depends(get_settings)],
    current: Annotated[AuthenticatedSessionResult, Depends(_resolve_authenticated_session)],
    repository: Annotated[FamilyPortalRepositoryPort, Depends(get_family_portal_repository)],
) -> PaginatedProgramListResponse:
    """Return all programs, scoped to assigned programs for program-scoped administrators."""
    scope = _authorize_portal_scope(
        request,
        response,
        settings,
        current,
        required_capabilities=("admin:programs:read",),
    )
    assigned_pids: tuple[uuid.UUID, ...] | None = None
    if not current.context.has_global_administrator_role:
        assigned_pids = tuple(
            r.program_id
            for r in current.context.active_roles
            if r.role == "administrator" and r.program_id
        )
    with _people_errors_as_problem():
        programs = await repository.list_admin_programs(scope, program_ids=assigned_pids)
    return PaginatedProgramListResponse(
        items=[AdminProgramSummaryResponse.from_domain(p) for p in programs],
        total=len(programs),
    )


@admin_people_router.get(
    "/overview",
    operation_id="getAdminOverviewMetrics",
    summary="Get authoritative metrics for administrator dashboard",
    responses={
        401: {"description": "Authentication required"},
        403: {"description": "Administrator with admin:portal:access capability required"},
        503: {"description": "Persistence layer temporarily unavailable"},
    },
)
async def get_admin_overview_metrics(
    request: Request,
    response: Response,
    settings: Annotated[Settings, Depends(get_settings)],
    current: Annotated[AuthenticatedSessionResult, Depends(_resolve_authenticated_session)],
    repository: Annotated[FamilyPortalRepositoryPort, Depends(get_family_portal_repository)],
) -> AdminOverviewMetricsResponse:
    """Return dashboard metrics: applications, learner profiles, enrolments, guardians."""
    scope = _authorize_portal_scope(
        request,
        response,
        settings,
        current,
        required_capabilities=("admin:portal:access",),
    )
    assigned_pids: tuple[uuid.UUID, ...] | None = None
    if not current.context.has_global_administrator_role:
        assigned_pids = tuple(
            r.program_id
            for r in current.context.active_roles
            if r.role == "administrator" and r.program_id
        )
    with _people_errors_as_problem():
        metrics = await repository.get_admin_metrics(scope, program_ids=assigned_pids)
    return AdminOverviewMetricsResponse.from_domain(metrics)


@admin_people_router.get(
    "/accounts",
    operation_id="listAdminAccounts",
    summary="List active accounts eligible for profile attachment",
    responses={
        401: {"description": "Authentication required"},
        403: {"description": "Administrator with admin:accounts:read capability required"},
        503: {"description": "Persistence layer temporarily unavailable"},
    },
)
async def list_admin_accounts(
    request: Request,
    response: Response,
    settings: Annotated[Settings, Depends(get_settings)],
    current: Annotated[AuthenticatedSessionResult, Depends(_resolve_authenticated_session)],
    repository: Annotated[FamilyPortalRepositoryPort, Depends(get_family_portal_repository)],
    search: Annotated[str | None, Query(description="Search account email")] = None,
    page: Annotated[int, Query(ge=1, description="Page number")] = 1,
    page_size: Annotated[int, Query(ge=1, le=100, description="Items per page")] = 20,
) -> PaginatedAccountListResponse:
    """Return active accounts that can be associated with a verified guardian or learner profile."""
    scope = _authorize_portal_scope(
        request,
        response,
        settings,
        current,
        required_capabilities=("admin:accounts:read",),
    )
    with _people_errors_as_problem():
        items, total = await repository.list_attachable_accounts(
            scope,
            search=search,
            page=page,
            page_size=page_size,
        )
    total_pages = 0 if total == 0 else (total + page_size - 1) // page_size
    return PaginatedAccountListResponse(
        items=[AdminAccountSummaryResponse.from_domain(item) for item in items],
        total=total,
        page=page,
        page_size=page_size,
        total_pages=total_pages,
    )
