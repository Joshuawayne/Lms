"""API routers for authentication (/auth), current-user context (/me), and admin entry (/admin).

Maps application and domain exceptions to RFC 9457 Problem Details responses
without leaking credentials, tokens, or raw provider payloads.
"""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends, Request, Response, status

from app.api.dependencies import (
    get_auth_rate_limiter,
    get_identity_provider,
    get_identity_repository,
    get_settings,
    get_token_cipher,
)
from app.api.problem_details import ApiProblem
from app.config import Settings
from app.modules.identity.api.cookies import (
    CSRF_HEADER_NAME,
    apply_no_store_headers,
    clear_auth_cookies,
    enforce_allowed_origin,
    is_shared_device,
    resolve_client_ip,
    set_pre_session_csrf_cookie,
    set_session_cookies,
)
from app.modules.identity.api.schemas import (
    AdminPortalEntryResponse,
    CsrfTokenResponse,
    CurrentUserContextResponse,
    MfaTotpEnrolRequest,
    MfaTotpEnrolResponse,
    MfaTotpVerifyRequest,
    RoleAssignmentResponse,
    SignInRequest,
    SignOutRequest,
    SignOutResponse,
)
from app.modules.identity.application.commands import (
    AuthenticatedSessionResult,
    EnrolMfaTotpCommand,
    EnrolMfaTotpUseCase,
    SignInCommand,
    SignInUseCase,
    SignOutCommand,
    SignOutUseCase,
    VerifyMfaTotpCommand,
    VerifyMfaTotpUseCase,
    derive_session_csrf_token,
    generate_opaque_token,
    hash_token,
)
from app.modules.identity.application.errors import (
    AccountPendingApprovalError,
    AccountRevokedError,
    AccountSuspendedError,
    AuthRateLimitExceededError,
    ClientDisconnectedError,
    CsrfValidationError,
    EmailVerificationRequiredError,
    InsufficientRoleError,
    InvalidCredentialsError,
    JwtVerificationError,
    MfaRequiredError,
    MfaVerificationFailedError,
    UnauthenticatedError,
)
from app.modules.identity.application.ports import (
    AuthRateLimiterPort,
    IdentityProviderPort,
    IdentityRepositoryPort,
    TokenCipherPort,
)
from app.modules.identity.application.queries import (
    AuthorizeAdminPortalEntryUseCase,
    ResolveCurrentUserUseCase,
)
from app.modules.identity.domain.entities import ResolvedUserContext
from app.modules.identity.domain.values import MfaAssuranceLevel

auth_router = APIRouter(prefix="/auth", tags=["Identity"])
me_router = APIRouter(prefix="/me", tags=["Identity"])
admin_router = APIRouter(prefix="/admin", tags=["Admin"])

_TITLE_AUTH_REQUIRED = "Authentication Required"
_TITLE_ACCOUNT_REVOKED = "Account Access Revoked"
_TITLE_CSRF_FAILED = "CSRF Validation Failed"
_TITLE_TOO_MANY_REQUESTS = "Too Many Requests"


async def _resolve_authenticated_session(
    request: Request,
    response: Response,
    settings: Annotated[Settings, Depends(get_settings)],
    provider: Annotated[IdentityProviderPort, Depends(get_identity_provider)],
    repository: Annotated[IdentityRepositoryPort, Depends(get_identity_repository)],
    cipher: Annotated[TokenCipherPort, Depends(get_token_cipher)],
) -> AuthenticatedSessionResult:
    """Resolve the active session from the request cookie or raise a 401/403 ApiProblem."""
    apply_no_store_headers(response)
    raw_session_token = request.cookies.get(settings.session_cookie_name)
    request_id = getattr(request.state, "request_id", None)
    use_case = ResolveCurrentUserUseCase(provider, repository, cipher)
    try:
        return await use_case.execute(
            raw_session_token=raw_session_token,
            idle_timeout_seconds=settings.session_idle_timeout_seconds,
            request_id=request_id,
        )
    except UnauthenticatedError as err:
        raise ApiProblem(
            status=status.HTTP_401_UNAUTHORIZED,
            title=_TITLE_AUTH_REQUIRED,
            detail=err.message,
        ) from err
    except AccountRevokedError as err:
        raise ApiProblem(
            status=status.HTTP_403_FORBIDDEN,
            title=_TITLE_ACCOUNT_REVOKED,
            detail=err.message,
        ) from err


@auth_router.get(
    "/csrf",
    operation_id="issueCsrfToken",
    summary="Issue a CSRF token for sign-in",
)
async def issue_csrf_token(
    response: Response,
    settings: Annotated[Settings, Depends(get_settings)],
) -> CsrfTokenResponse:
    """Issue a pre-session CSRF token and set its SHA-256 digest cookie."""
    token = generate_opaque_token()
    set_pre_session_csrf_cookie(response, settings, raw_csrf_token=token)
    return CsrfTokenResponse(csrf_token=token)


@auth_router.post(
    "/sign-in",
    operation_id="signInWithPassword",
    summary="Sign in with email and password",
    responses={
        401: {"description": "Invalid email or password"},
        403: {"description": "CSRF validation failed or account access revoked"},
        429: {"description": "Too many sign-in attempts; see Retry-After"},
        503: {"description": "Authentication service temporarily unavailable"},
    },
)
async def sign_in(
    payload: SignInRequest,
    request: Request,
    response: Response,
    settings: Annotated[Settings, Depends(get_settings)],
    provider: Annotated[IdentityProviderPort, Depends(get_identity_provider)],
    repository: Annotated[IdentityRepositoryPort, Depends(get_identity_repository)],
    cipher: Annotated[TokenCipherPort, Depends(get_token_cipher)],
    rate_limiter: Annotated[AuthRateLimiterPort, Depends(get_auth_rate_limiter)],
) -> CurrentUserContextResponse:
    """Authenticate with Supabase Auth and establish a revocable server session."""
    apply_no_store_headers(response)
    try:
        enforce_allowed_origin(request, settings)
        use_case = SignInUseCase(provider, repository, cipher, rate_limiter)
        # Learners sign in with a username; their identity uses an internal address.
        identifier = payload.email.strip().lower()
        if "@" not in identifier:
            identifier = f"{identifier}@{settings.learner_login_domain}"
        shared = payload.shared_device
        result = await use_case.execute(
            SignInCommand(
                email=identifier,
                password=payload.password,
                csrf_header_token=request.headers.get(CSRF_HEADER_NAME),
                csrf_cookie_hash=request.cookies.get(settings.csrf_cookie_name),
                client_ip=resolve_client_ip(request, settings),
                user_agent=request.headers.get("user-agent"),
                request_id=getattr(request.state, "request_id", None),
                idle_timeout_seconds=(
                    min(
                        settings.shared_device_idle_timeout_seconds,
                        settings.session_idle_timeout_seconds,
                    )
                    if shared
                    else settings.session_idle_timeout_seconds
                ),
                absolute_timeout_seconds=(
                    min(
                        settings.shared_device_absolute_timeout_seconds,
                        settings.session_absolute_timeout_seconds,
                    )
                    if shared
                    else settings.session_absolute_timeout_seconds
                ),
                rate_limit=settings.auth_rate_limit,
                rate_window_seconds=settings.auth_rate_window_seconds,
                is_aborted=request.is_disconnected,
            )
        )
    except ClientDisconnectedError as err:
        raise ApiProblem(
            status=499,
            title="Client Closed Request",
            detail=err.message,
        ) from err
    except CsrfValidationError as err:
        raise ApiProblem(
            status=status.HTTP_403_FORBIDDEN,
            title=_TITLE_CSRF_FAILED,
            detail=err.message,
        ) from err
    except InvalidCredentialsError as err:
        raise ApiProblem(
            status=status.HTTP_401_UNAUTHORIZED,
            title="Invalid Credentials",
            detail=err.message,
        ) from err
    except JwtVerificationError as err:
        raise ApiProblem(
            status=status.HTTP_503_SERVICE_UNAVAILABLE,
            title="Authentication Service Unavailable",
            detail="Authentication token verification failed. Please try again shortly.",
        ) from err
    except AccountRevokedError as err:
        raise ApiProblem(
            status=status.HTTP_403_FORBIDDEN,
            title=_TITLE_ACCOUNT_REVOKED,
            detail=err.message,
        ) from err
    except AuthRateLimitExceededError as err:
        raise ApiProblem(
            status=status.HTTP_429_TOO_MANY_REQUESTS,
            title=_TITLE_TOO_MANY_REQUESTS,
            detail=err.message,
            headers={"Retry-After": str(err.retry_after_seconds)},
        ) from err

    set_session_cookies(
        response,
        settings,
        raw_session_token=result.raw_session_token,
        raw_csrf_token=result.raw_csrf_token,
        persistent=not shared,
    )
    return CurrentUserContextResponse.from_result(result)


@me_router.get(
    "",
    operation_id="getCurrentUserContext",
    summary="Get current authenticated user and session context",
    responses={
        401: {"description": "No active session or session expired"},
        403: {"description": "Account access has been revoked"},
        503: {"description": "Authentication service temporarily unavailable"},
    },
)
async def get_current_user_context(
    request: Request,
    response: Response,
    settings: Annotated[Settings, Depends(get_settings)],
    current: Annotated[AuthenticatedSessionResult, Depends(_resolve_authenticated_session)],
) -> CurrentUserContextResponse:
    """Return the authenticated user's account status, roles, MFA state, and session summary."""
    set_session_cookies(
        response,
        settings,
        raw_session_token=current.raw_session_token,
        raw_csrf_token=current.raw_csrf_token,
        persistent=not is_shared_device(request),
    )
    return CurrentUserContextResponse.from_result(current)


@auth_router.post(
    "/mfa/totp/enrol",
    operation_id="enrolMfaTotp",
    summary="Enrol a TOTP authenticator factor",
    responses={
        401: {"description": "Authentication required"},
        403: {"description": "CSRF validation failed or account suspended/revoked"},
        422: {"description": "Unable to enrol TOTP factor"},
        429: {"description": "Too many MFA requests"},
    },
)
async def enrol_mfa_totp(
    payload: MfaTotpEnrolRequest,
    request: Request,
    response: Response,
    settings: Annotated[Settings, Depends(get_settings)],
    current: Annotated[AuthenticatedSessionResult, Depends(_resolve_authenticated_session)],
    provider: Annotated[IdentityProviderPort, Depends(get_identity_provider)],
    repository: Annotated[IdentityRepositoryPort, Depends(get_identity_repository)],
    cipher: Annotated[TokenCipherPort, Depends(get_token_cipher)],
    rate_limiter: Annotated[AuthRateLimiterPort, Depends(get_auth_rate_limiter)],
) -> MfaTotpEnrolResponse:
    """Start TOTP authenticator enrolment for the signed-in user."""
    apply_no_store_headers(response)
    try:
        enforce_allowed_origin(request, settings)
        use_case = EnrolMfaTotpUseCase(provider, repository, cipher, rate_limiter)
        enrolment = await use_case.execute(
            EnrolMfaTotpCommand(
                current=current,
                friendly_name=payload.friendly_name,
                csrf_header_token=request.headers.get(CSRF_HEADER_NAME),
                request_id=getattr(request.state, "request_id", None),
                rate_limit=settings.auth_rate_limit,
                rate_window_seconds=settings.auth_rate_window_seconds,
            )
        )
    except CsrfValidationError as err:
        raise ApiProblem(
            status=status.HTTP_403_FORBIDDEN,
            title=_TITLE_CSRF_FAILED,
            detail=err.message,
        ) from err
    except (AccountRevokedError, AccountSuspendedError) as err:
        raise ApiProblem(
            status=status.HTTP_403_FORBIDDEN,
            title="Access Denied",
            detail=err.message,
        ) from err
    except MfaVerificationFailedError as err:
        raise ApiProblem(
            status=status.HTTP_422_UNPROCESSABLE_CONTENT,
            title="MFA Enrolment Failed",
            detail=err.message,
        ) from err
    except AuthRateLimitExceededError as err:
        raise ApiProblem(
            status=status.HTTP_429_TOO_MANY_REQUESTS,
            title=_TITLE_TOO_MANY_REQUESTS,
            detail=err.message,
            headers={"Retry-After": str(err.retry_after_seconds)},
        ) from err

    return MfaTotpEnrolResponse(
        factor_id=enrolment.factor_id,
        friendly_name=enrolment.friendly_name,
        qr_code=enrolment.qr_code,
        secret=enrolment.secret,
        uri=enrolment.uri,
    )


@auth_router.post(
    "/mfa/totp/verify",
    operation_id="verifyMfaTotp",
    summary="Verify a TOTP code and elevate session assurance to aal2",
    responses={
        401: {"description": "Authentication required"},
        403: {"description": "CSRF validation failed or account suspended/revoked"},
        422: {"description": "Invalid or expired TOTP verification code"},
        429: {"description": "Too many MFA verification attempts"},
    },
)
async def verify_mfa_totp(
    payload: MfaTotpVerifyRequest,
    request: Request,
    response: Response,
    settings: Annotated[Settings, Depends(get_settings)],
    current: Annotated[AuthenticatedSessionResult, Depends(_resolve_authenticated_session)],
    provider: Annotated[IdentityProviderPort, Depends(get_identity_provider)],
    repository: Annotated[IdentityRepositoryPort, Depends(get_identity_repository)],
    cipher: Annotated[TokenCipherPort, Depends(get_token_cipher)],
    rate_limiter: Annotated[AuthRateLimiterPort, Depends(get_auth_rate_limiter)],
) -> CurrentUserContextResponse:
    """Verify a 6-digit TOTP code, elevate session to aal2, and rotate session identifiers."""
    apply_no_store_headers(response)
    try:
        enforce_allowed_origin(request, settings)
        use_case = VerifyMfaTotpUseCase(provider, repository, cipher, rate_limiter)
        rotated = await use_case.execute(
            VerifyMfaTotpCommand(
                current=current,
                factor_id=payload.factor_id,
                code=payload.code,
                csrf_header_token=request.headers.get(CSRF_HEADER_NAME),
                client_ip=resolve_client_ip(request, settings),
                user_agent=request.headers.get("user-agent"),
                request_id=getattr(request.state, "request_id", None),
                idle_timeout_seconds=settings.session_idle_timeout_seconds,
                rate_limit=settings.auth_rate_limit,
                rate_window_seconds=settings.auth_rate_window_seconds,
            )
        )
    except CsrfValidationError as err:
        raise ApiProblem(
            status=status.HTTP_403_FORBIDDEN,
            title=_TITLE_CSRF_FAILED,
            detail=err.message,
        ) from err
    except (AccountRevokedError, AccountSuspendedError) as err:
        raise ApiProblem(
            status=status.HTTP_403_FORBIDDEN,
            title="Access Denied",
            detail=err.message,
        ) from err
    except MfaVerificationFailedError as err:
        raise ApiProblem(
            status=status.HTTP_422_UNPROCESSABLE_CONTENT,
            title="MFA Verification Failed",
            detail=err.message,
        ) from err
    except AuthRateLimitExceededError as err:
        raise ApiProblem(
            status=status.HTTP_429_TOO_MANY_REQUESTS,
            title=_TITLE_TOO_MANY_REQUESTS,
            detail=err.message,
            headers={"Retry-After": str(err.retry_after_seconds)},
        ) from err

    set_session_cookies(
        response,
        settings,
        raw_session_token=rotated.raw_session_token,
        raw_csrf_token=rotated.raw_csrf_token,
        persistent=not is_shared_device(request),
    )
    return CurrentUserContextResponse.from_result(rotated)


async def _resolve_session_for_sign_out(
    request: Request,
    response: Response,
    settings: Annotated[Settings, Depends(get_settings)],
    repository: Annotated[IdentityRepositoryPort, Depends(get_identity_repository)],
) -> AuthenticatedSessionResult:
    """Resolve session for sign-out locally from database without contacting provider."""
    apply_no_store_headers(response)
    raw_session_token = request.cookies.get(settings.session_cookie_name)
    if not raw_session_token or not raw_session_token.strip():
        clear_auth_cookies(response, settings)
        raise ApiProblem(
            status=status.HTTP_401_UNAUTHORIZED,
            title=_TITLE_AUTH_REQUIRED,
            detail="Authentication required to sign out.",
        )
    token_hash = hash_token(raw_session_token.strip())
    found = await repository.get_session_context_by_token_hash(token_hash)
    if found is None:
        clear_auth_cookies(response, settings)
        raise ApiProblem(
            status=status.HTTP_401_UNAUTHORIZED,
            title=_TITLE_AUTH_REQUIRED,
            detail="Session not found or already ended.",
        )
    account, roles, session = found
    context = ResolvedUserContext(
        account=account,
        roles=roles,
        session=session,
        mfa_enrolled=session.aal == MfaAssuranceLevel.AAL2,
    )
    return AuthenticatedSessionResult(
        context=context,
        raw_session_token=raw_session_token.strip(),
        raw_csrf_token=derive_session_csrf_token(raw_session_token.strip()),
    )


@auth_router.post(
    "/sign-out",
    operation_id="signOut",
    summary="Revoke the active session (or all account sessions) and clear cookies",
    responses={
        401: {"description": "Authentication required"},
        403: {"description": "CSRF validation failed"},
    },
)
async def sign_out(
    payload: SignOutRequest,
    request: Request,
    response: Response,
    settings: Annotated[Settings, Depends(get_settings)],
    current: Annotated[AuthenticatedSessionResult, Depends(_resolve_session_for_sign_out)],
    provider: Annotated[IdentityProviderPort, Depends(get_identity_provider)],
    repository: Annotated[IdentityRepositoryPort, Depends(get_identity_repository)],
    cipher: Annotated[TokenCipherPort, Depends(get_token_cipher)],
) -> SignOutResponse:
    """Revoke local LMS session(s), sign out of Supabase Auth, and clear browser cookies."""
    apply_no_store_headers(response)
    try:
        enforce_allowed_origin(request, settings)
        use_case = SignOutUseCase(provider, repository, cipher)
        revoked_count = await use_case.execute(
            SignOutCommand(
                current=current,
                scope=payload.scope,
                csrf_header_token=request.headers.get(CSRF_HEADER_NAME),
                request_id=getattr(request.state, "request_id", None),
            )
        )
    except CsrfValidationError as err:
        raise ApiProblem(
            status=status.HTTP_403_FORBIDDEN,
            title=_TITLE_CSRF_FAILED,
            detail=err.message,
        ) from err

    clear_auth_cookies(response, settings)
    return SignOutResponse(
        scope=payload.scope,
        revoked_session_count=revoked_count,
    )


@admin_router.get(
    "/entry",
    operation_id="getAdminPortalEntry",
    summary="Protected administrator portal entry resource",
    responses={
        401: {"description": "Authentication required"},
        403: {
            "description": (
                "Account pending approval, suspended, revoked, non-admin, or MFA (aal2) required"
            )
        },
        503: {"description": "Authentication service temporarily unavailable"},
    },
)
async def get_admin_portal_entry(
    response: Response,
    current: Annotated[AuthenticatedSessionResult, Depends(_resolve_authenticated_session)],
) -> AdminPortalEntryResponse:
    """Verify active administrator standing and aal2 MFA assurance before entry."""
    apply_no_store_headers(response)
    use_case = AuthorizeAdminPortalEntryUseCase()
    try:
        verified_ctx = use_case.execute(current.context)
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
            title=_TITLE_ACCOUNT_REVOKED,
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

    assert verified_ctx.session.mfa_verified_at is not None
    return AdminPortalEntryResponse(
        account_id=verified_ctx.account.id,
        email=verified_ctx.account.email,
        display_name=verified_ctx.account.display_name,
        roles=[
            RoleAssignmentResponse(role=r.role, program_id=r.program_id)
            for r in verified_ctx.active_roles
        ],
        mfa_assurance=verified_ctx.session.aal,
        mfa_verified_at=verified_ctx.session.mfa_verified_at,
        session_id=verified_ctx.session.id,
        idle_expires_at=verified_ctx.session.idle_expires_at,
        absolute_expires_at=verified_ctx.session.absolute_expires_at,
        granted_permissions=list(verified_ctx.allowed_capabilities),
        portal_status="ready",
        notice=(
            "Authenticated administrator entry confirmed (aal2). Application review "
            "and invitation management workflows are scheduled for the next milestone."
        ),
    )
