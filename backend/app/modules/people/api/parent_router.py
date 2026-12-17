"""Parent portal endpoints.

* ``/admin/guardians/{id}/invitation`` — an administrator invites a verified guardian.
* ``/invitations/preview`` and ``/invitations/accept`` — public: the parent opens the link and sets
  a password; the account is created active, with the parent role, attached to their profile.
* ``/parent/...`` — the family view: children, applications and one child's released and finished
  work. Every read requires a verified relationship with record access.
"""

from __future__ import annotations

import uuid
from collections.abc import Generator
from contextlib import contextmanager
from datetime import UTC, date, datetime, time
from typing import Annotated, Literal, cast

from fastapi import APIRouter, Depends, Query, Request, Response, status
from pydantic import BaseModel, Field

from app.api.dependencies import (
    get_auth_rate_limiter,
    get_identity_provider,
    get_parent_portal_repository,
    get_settings,
    get_token_cipher_optional,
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
    verify_token_against_hash,
)
from app.modules.identity.application.errors import (
    AuthServiceUnavailableError,
    CsrfValidationError,
    IdentityEmailTakenError,
    IdentityPasswordRejectedError,
)
from app.modules.identity.application.ports import (
    AuthRateLimiterPort,
    IdentityProviderPort,
    TokenCipherPort,
)
from app.modules.people.api.router import _authorize_portal_scope
from app.modules.people.application.learner_logins import (
    ChildIdentityPort,
    CreateLearnerLoginUseCase,
    LearnerLoginRepositoryPort,
    ResetLearnerSecretUseCase,
)
from app.modules.people.application.parent_portal import (
    AcceptInvitationUseCase,
    ChildOverviewUseCase,
    CreateInvitationUseCase,
    InvitedIdentityPort,
    ListChildrenUseCase,
    ListFamilyApplicationsUseCase,
    ParentPortalConflictError,
    ParentPortalForbiddenError,
    ParentPortalNotFoundError,
    ParentPortalRepositoryPort,
    ParentPortalUnavailableError,
    ParentPortalValidationError,
    PreviewInvitationUseCase,
)
from app.modules.people.application.ports import PortalTxScope
from app.modules.people.domain.family_view import ChildOverview, ChildSummary, FamilyApplication
from app.modules.people.domain.learner_logins import (
    MAX_AGE,
    MIN_AGE,
    PICTURES,
    ChildLogin,
    LoginRuleError,
    LoginStatus,
    kind_for_age,
    normalize_username,
)

admin_invitations_router = APIRouter(prefix="/admin/guardians", tags=["admin-family"])
public_invitations_router = APIRouter(prefix="/invitations", tags=["invitations"])
parent_router = APIRouter(prefix="/parent", tags=["parent-portal"])

ADMIN_INVITE = "admin:accounts:attach"
PARENT_READ = "parent:portal:access"

Repository = Annotated[ParentPortalRepositoryPort, Depends(get_parent_portal_repository)]
Session = Annotated[AuthenticatedSessionResult, Depends(_resolve_authenticated_session)]
AppSettings = Annotated[Settings, Depends(get_settings)]


@contextmanager
def _errors_as_problem(not_found: str) -> Generator[None]:
    try:
        yield
    except (ParentPortalNotFoundError, ParentPortalForbiddenError) as err:
        raise ApiProblem(
            status=status.HTTP_404_NOT_FOUND, title="Resource Not Found", detail=not_found
        ) from err
    except ParentPortalConflictError as err:
        raise ApiProblem(
            status=status.HTTP_409_CONFLICT, title="Conflict", detail=err.message
        ) from err
    except ParentPortalValidationError as err:
        raise ApiProblem(
            status=status.HTTP_422_UNPROCESSABLE_CONTENT,
            title="Validation Failed",
            detail=err.message,
        ) from err
    except (ParentPortalUnavailableError, AuthServiceUnavailableError) as err:
        raise ApiProblem(
            status=status.HTTP_503_SERVICE_UNAVAILABLE,
            title="Service Unavailable",
            detail=err.message,
            headers={"Retry-After": "5", "Cache-Control": "no-store, private"},
        ) from err


# ─── administrator ──────────────────────────────────────────────────────────


class InvitationStatusResponse(BaseModel):
    state: Literal["none", "pending", "expired", "revoked", "accepted"]
    email: str
    created_at: datetime | None = None
    expires_at: datetime | None = None
    accepted_at: datetime | None = None
    can_invite: bool
    identity_verified: bool


class CreateInvitationRequest(BaseModel):
    valid_days: int | None = Field(default=None, ge=1, le=30)
    identity_note: str | None = Field(
        default=None,
        max_length=500,
        description="Required when the guardian identity is unconfirmed: how it was checked.",
    )
    send_email: bool = Field(
        default=True, description="Also email the link to the guardian (when email is set up)."
    )


class IssuedInvitationResponse(BaseModel):
    invitation_id: str
    email: str
    expires_at: datetime
    invite_path: str = Field(
        description="Path (with the token in the fragment) to send to the parent. Shown once."
    )
    email_queued: bool = Field(description="True when the link was also queued to be emailed.")


@admin_invitations_router.get(
    "/{guardian_id}/invitation",
    operation_id="getAdminGuardianInvitation",
    summary="Portal invitation state for a guardian",
)
async def get_admin_guardian_invitation(
    guardian_id: uuid.UUID,
    request: Request,
    response: Response,
    settings: AppSettings,
    current: Session,
    repository: Repository,
) -> InvitationStatusResponse:
    scope = _authorize_portal_scope(
        request, response, settings, current, required_capabilities=(ADMIN_INVITE,)
    )
    with _errors_as_problem("Guardian profile not found."):
        st = await repository.invitation_status(scope, guardian_id)
    return InvitationStatusResponse(
        state=st.state(datetime.now(tz=UTC)),  # type: ignore[arg-type]
        email=st.email,
        created_at=st.created_at,
        expires_at=st.expires_at,
        accepted_at=st.accepted_at,
        can_invite=st.can_invite,
        identity_verified=st.identity_verified,
    )


@admin_invitations_router.post(
    "/{guardian_id}/invitation",
    operation_id="createAdminGuardianInvitation",
    summary="Create a single-use portal invitation for a verified guardian",
    status_code=status.HTTP_201_CREATED,
)
async def create_admin_guardian_invitation(
    guardian_id: uuid.UUID,
    payload: CreateInvitationRequest,
    request: Request,
    response: Response,
    settings: AppSettings,
    current: Session,
    repository: Repository,
    cipher: Annotated[TokenCipherPort | None, Depends(get_token_cipher_optional)],
) -> IssuedInvitationResponse:
    scope = _authorize_portal_scope(
        request,
        response,
        settings,
        current,
        required_capabilities=(ADMIN_INVITE,),
        require_csrf=True,
    )
    with _errors_as_problem("Guardian profile not found."):
        issued = await CreateInvitationUseCase(repository, cipher, settings.public_app_url).execute(
            scope,
            guardian_id,
            payload.valid_days,
            payload.identity_note,
            send_email=payload.send_email,
        )
    return IssuedInvitationResponse(
        invitation_id=issued.invitation_id,
        email=issued.email,
        expires_at=issued.expires_at,
        invite_path=f"/invite#{issued.token}",
        email_queued=issued.email_queued,
    )


# ─── public: open and accept ────────────────────────────────────────────────


class InvitationTokenRequest(BaseModel):
    token: str = Field(min_length=1, max_length=200)


class InvitationPreviewResponse(BaseModel):
    state: Literal["valid", "used", "expired", "revoked", "invalid"]
    guardian_first_name: str | None = None
    masked_email: str | None = None
    children_first_names: list[str] = []
    expires_at: datetime | None = None


class AcceptInvitationRequest(BaseModel):
    token: str = Field(min_length=1, max_length=200)
    email: str = Field(min_length=5, max_length=254)
    display_name: str = Field(min_length=1, max_length=120)
    password: str = Field(min_length=1, max_length=200)


class AcceptInvitationResponse(BaseModel):
    email: str


@public_invitations_router.post(
    "/preview",
    operation_id="previewInvitation",
    summary="What an invitation link is for (first names and a masked email only)",
)
async def preview_invitation(
    payload: InvitationTokenRequest, response: Response, repository: Repository
) -> InvitationPreviewResponse:
    apply_no_store_headers(response)
    with _errors_as_problem("Invitation not found."):
        p = await PreviewInvitationUseCase(repository).execute(payload.token)
    return InvitationPreviewResponse(
        state=p.state.value,
        guardian_first_name=p.guardian_first_name,
        masked_email=p.masked_email,
        children_first_names=list(p.children_first_names),
        expires_at=p.expires_at,
    )


@public_invitations_router.post(
    "/accept",
    operation_id="acceptInvitation",
    summary="Set a password and create the parent account from an invitation",
    status_code=status.HTTP_201_CREATED,
)
async def accept_invitation(
    payload: AcceptInvitationRequest,
    request: Request,
    response: Response,
    settings: AppSettings,
    repository: Repository,
    provider: Annotated[IdentityProviderPort, Depends(get_identity_provider)],
    rate_limiter: Annotated[AuthRateLimiterPort, Depends(get_auth_rate_limiter)],
) -> AcceptInvitationResponse:
    apply_no_store_headers(response)
    try:
        enforce_allowed_origin(request, settings)
        if not verify_token_against_hash(
            request.headers.get(CSRF_HEADER_NAME),
            request.cookies.get(settings.csrf_cookie_name),
        ):
            raise CsrfValidationError()
    except CsrfValidationError as err:
        raise ApiProblem(
            status=status.HTTP_403_FORBIDDEN, title="CSRF Validation Failed", detail=err.message
        ) from err

    if settings.auth_rate_limit > 0:
        ip_key = "invite:ip:" + hash_client_identifier(resolve_client_ip(request, settings))
        retry = await rate_limiter.check_and_increment(
            ip_key, limit=settings.auth_rate_limit, window_seconds=settings.auth_rate_window_seconds
        )
        if retry is not None:
            raise ApiProblem(
                status=status.HTTP_429_TOO_MANY_REQUESTS,
                title="Too Many Requests",
                detail="Too many attempts. Please wait a moment and try again.",
                headers={"Retry-After": str(retry)},
            )

    if not isinstance(provider, InvitedIdentityPort):
        raise ApiProblem(
            status=status.HTTP_503_SERVICE_UNAVAILABLE,
            title="Service Unavailable",
            detail="Invited accounts cannot be created on this server yet.",
        )
    try:
        with _errors_as_problem("Invitation not found."):
            email = await AcceptInvitationUseCase(repository, provider).execute(
                payload.token, payload.email, payload.password, payload.display_name
            )
    except IdentityEmailTakenError as err:
        raise ApiProblem(
            status=status.HTTP_409_CONFLICT, title="Conflict", detail=err.message
        ) from err
    except IdentityPasswordRejectedError as err:
        raise ApiProblem(
            status=status.HTTP_422_UNPROCESSABLE_CONTENT,
            title="Validation Failed",
            detail=err.message,
        ) from err
    return AcceptInvitationResponse(email=email)


# ─── parent: family view ────────────────────────────────────────────────────


def _parent_scope(
    request: Request, response: Response, settings: Settings, current: AuthenticatedSessionResult
) -> PortalTxScope:
    return _authorize_portal_scope(
        request, response, settings, current, required_capabilities=(PARENT_READ,)
    )


class ChildEnrolmentResponse(BaseModel):
    enrolment_id: str
    class_id: str
    class_name: str
    program_title: str
    enrolled_on: date | None = None
    teacher_name: str | None = None


class ChildSummaryResponse(BaseModel):
    learner_id: str
    first_name: str
    display_name: str
    relationship: str
    enrolments: list[ChildEnrolmentResponse]

    @classmethod
    def from_domain(cls, c: ChildSummary) -> ChildSummaryResponse:
        return cls(
            learner_id=c.learner_id,
            first_name=c.first_name,
            display_name=c.display_name,
            relationship=c.relationship,
            enrolments=[
                ChildEnrolmentResponse(
                    enrolment_id=e.enrolment_id,
                    class_id=e.class_id,
                    class_name=e.class_name,
                    program_title=e.program_title,
                    enrolled_on=e.enrolled_on,
                    teacher_name=e.teacher_name,
                )
                for e in c.enrolments
            ],
        )


class FamilyApplicationResponse(BaseModel):
    application_id: str
    reference: str | None = None
    program_title: str
    program_slug: str
    learner_name: str
    status: str
    stage: Literal[
        "received",
        "under_review",
        "verifying_relationship",
        "records_open",
        "not_offered",
        "withdrawn",
    ]
    stage_text: str
    submitted_at: datetime | None = None
    learner_id: str | None = None

    @classmethod
    def from_domain(cls, a: FamilyApplication) -> FamilyApplicationResponse:
        return cls(
            application_id=a.application_id,
            reference=a.reference,
            program_title=a.program_title,
            program_slug=a.program_slug,
            learner_name=a.learner_name,
            status=a.status,
            stage=a.stage.value,
            stage_text=a.stage_text,
            submitted_at=a.submitted_at,
            learner_id=a.learner_id,
        )


class FamilyHomeResponse(BaseModel):
    children: list[ChildSummaryResponse]
    applications: list[FamilyApplicationResponse]


class HeldSessionResponse(BaseModel):
    session_id: str
    class_name: str
    on: date
    topic: str | None = None
    status: Literal["present", "late", "absent", "excused"] | None = None


class UpcomingSessionResponse(BaseModel):
    session_id: str
    class_name: str
    program_title: str
    on: date
    starts_at: time | None = None
    ends_at: time | None = None
    topic: str | None = None
    live_url: str | None = None
    live_status: Literal["ready", "open", "ended"] | None = None
    recording_url: str | None = None


class ReviewedWorkResponse(BaseModel):
    submission_id: str
    assignment_title: str
    class_name: str
    category: str | None = None
    attempt: int
    status: Literal["reviewed", "revision_requested"]
    evidence_note: str | None = None
    evidence_url: str | None = None
    feedback: str | None = None
    next_step: str | None = None
    submitted_at: datetime | None = None
    reviewed_at: datetime | None = None


class FamilyReportSectionResponse(BaseModel):
    key: str
    title: str
    body: str


class ReleasedReportResponse(BaseModel):
    report_id: str
    version: int
    class_name: str
    program_title: str
    period_start: date
    period_end: date
    released_at: datetime | None = None
    sections: list[FamilyReportSectionResponse]


class FamilyAttendanceResponse(BaseModel):
    held: int
    attended: int
    late: int
    absent: int
    excused: int
    not_recorded: int
    sentence: str


class GoalResponse(BaseModel):
    text: str
    source: Literal["work", "report"]
    from_title: str
    set_on: date | None = None


class ChildOverviewResponse(BaseModel):
    learner_id: str
    first_name: str
    display_name: str
    attendance: FamilyAttendanceResponse
    held_sessions: list[HeldSessionResponse]
    upcoming_sessions: list[UpcomingSessionResponse]
    work: list[ReviewedWorkResponse]
    reports: list[ReleasedReportResponse]
    goals: list[GoalResponse]
    conversation_prompts: list[str]

    @classmethod
    def from_domain(cls, o: ChildOverview) -> ChildOverviewResponse:
        r = o.records
        a = o.attendance
        return cls(
            learner_id=r.learner_id,
            first_name=r.first_name,
            display_name=r.display_name,
            attendance=FamilyAttendanceResponse(
                held=a.held,
                attended=a.attended,
                late=a.late,
                absent=a.absent,
                excused=a.excused,
                not_recorded=a.not_recorded,
                sentence=a.sentence,
            ),
            held_sessions=[
                HeldSessionResponse(
                    session_id=s.session_id,
                    class_name=s.class_name,
                    on=s.on,
                    topic=s.topic,
                    status=s.status,  # type: ignore[arg-type]
                )
                for s in r.held_sessions
            ],
            upcoming_sessions=[
                UpcomingSessionResponse(
                    session_id=s.session_id,
                    class_name=s.class_name,
                    program_title=s.program_title,
                    on=s.on,
                    starts_at=s.starts_at,
                    ends_at=s.ends_at,
                    topic=s.topic,
                    live_url=s.live_url,
                    live_status=s.live_status,  # type: ignore[arg-type]
                    recording_url=s.recording_url,
                )
                for s in r.upcoming_sessions
            ],
            work=[
                ReviewedWorkResponse(
                    submission_id=w.submission_id,
                    assignment_title=w.assignment_title,
                    class_name=w.class_name,
                    category=w.category,
                    attempt=w.attempt,
                    status=w.status,  # type: ignore[arg-type]
                    evidence_note=w.evidence_note,
                    evidence_url=w.evidence_url,
                    feedback=w.feedback,
                    next_step=w.next_step,
                    submitted_at=w.submitted_at,
                    reviewed_at=w.reviewed_at,
                )
                for w in r.work
            ],
            reports=[
                ReleasedReportResponse(
                    report_id=rep.report_id,
                    version=rep.version,
                    class_name=rep.class_name,
                    program_title=rep.program_title,
                    period_start=rep.period_start,
                    period_end=rep.period_end,
                    released_at=rep.released_at,
                    sections=[
                        FamilyReportSectionResponse(key=s.key, title=s.title, body=s.body)
                        for s in rep.sections
                    ],
                )
                for rep in r.reports
            ],
            goals=[
                GoalResponse(
                    text=g.text,
                    source=g.source,  # type: ignore[arg-type]
                    from_title=g.from_title,
                    set_on=g.set_on,
                )
                for g in o.goals
            ],
            conversation_prompts=list(o.prompts),
        )


@parent_router.get(
    "/family", operation_id="getParentFamily", summary="My children and my applications"
)
async def get_parent_family(
    request: Request,
    response: Response,
    settings: AppSettings,
    current: Session,
    repository: Repository,
) -> FamilyHomeResponse:
    scope = _parent_scope(request, response, settings, current)
    with _errors_as_problem("Not found."):
        children = await ListChildrenUseCase(repository).execute(scope)
        applications = await ListFamilyApplicationsUseCase(repository).execute(scope)
    return FamilyHomeResponse(
        children=[ChildSummaryResponse.from_domain(c) for c in children],
        applications=[FamilyApplicationResponse.from_domain(a) for a in applications],
    )


@parent_router.get(
    "/children/{learner_id}",
    operation_id="getParentChild",
    summary="One child's attendance, upcoming sessions, reviewed work, goals and reports",
)
async def get_parent_child(
    learner_id: uuid.UUID,
    request: Request,
    response: Response,
    settings: AppSettings,
    current: Session,
    repository: Repository,
) -> ChildOverviewResponse:
    scope = _parent_scope(request, response, settings, current)
    with _errors_as_problem("This child is not linked to your account."):
        overview = await ChildOverviewUseCase(repository).execute(scope, learner_id)
    return ChildOverviewResponse.from_domain(overview)


# ─── parent: child sign-in ──────────────────────────────────────────────────


class ChildLoginResponse(BaseModel):
    learner_id: str
    first_name: str
    age_years: int | None = None
    eligible: bool
    reason: str | None = None
    username: str | None = None
    credential_kind: Literal["picture_pin", "password"] | None = None
    status: Literal["active", "paused"] | None = None
    created_at: datetime | None = None
    secret_changed_at: datetime | None = None
    required_kind: Literal["picture_pin", "password"] | None = Field(
        default=None, description="Which kind of secret this child's age calls for."
    )

    @classmethod
    def from_domain(cls, c: ChildLogin) -> ChildLoginResponse:
        required: str | None = None
        if c.age_years is not None and MIN_AGE <= c.age_years <= MAX_AGE:
            required = kind_for_age(c.age_years).value
        return cls(
            learner_id=c.learner_id,
            first_name=c.first_name,
            age_years=c.age_years,
            eligible=c.eligible,
            reason=c.reason,
            username=c.username,
            credential_kind=c.credential_kind.value if c.credential_kind else None,
            status=c.status.value if c.status else None,
            created_at=c.created_at,
            secret_changed_at=c.secret_changed_at,
            required_kind=required,  # type: ignore[arg-type]
        )


class ChildLoginListResponse(BaseModel):
    items: list[ChildLoginResponse]
    pictures: list[str] = Field(description="The picture set for picture PINs, in order.")


class CreateChildLoginRequest(BaseModel):
    username: str = Field(min_length=3, max_length=30)
    password: str | None = Field(default=None, max_length=128)
    pictures: list[str] | None = Field(default=None, max_length=8)


class ChildSecretRequest(BaseModel):
    password: str | None = Field(default=None, max_length=128)
    pictures: list[str] | None = Field(default=None, max_length=8)


class ChildLoginStatusRequest(BaseModel):
    status: Literal["active", "paused"]


class UsernameAvailableResponse(BaseModel):
    username: str
    available: bool
    reason: str | None = None


def _child_identity(provider: IdentityProviderPort) -> ChildIdentityPort:
    if not isinstance(provider, ChildIdentityPort):
        raise ApiProblem(
            status=status.HTTP_503_SERVICE_UNAVAILABLE,
            title="Service Unavailable",
            detail="Child sign-in cannot be set up on this server yet.",
        )
    return provider


def _child_login(items: list[ChildLogin], learner_id: uuid.UUID) -> ChildLoginResponse:
    for c in items:
        if c.learner_id == str(learner_id):
            return ChildLoginResponse.from_domain(c)
    raise ApiProblem(
        status=status.HTTP_404_NOT_FOUND,
        title="Resource Not Found",
        detail="This child is not linked to your account.",
    )


@parent_router.get(
    "/learner-logins",
    operation_id="listParentLearnerLogins",
    summary="Each child's sign-in: whether it can be set up, and its state",
)
async def list_parent_learner_logins(
    request: Request,
    response: Response,
    settings: AppSettings,
    current: Session,
    repository: Repository,
) -> ChildLoginListResponse:
    scope = _parent_scope(request, response, settings, current)
    repo = cast(LearnerLoginRepositoryPort, repository)
    with _errors_as_problem("Not found."):
        items = await repo.learner_logins(scope)
    return ChildLoginListResponse(
        items=[ChildLoginResponse.from_domain(c) for c in items], pictures=list(PICTURES)
    )


@parent_router.get(
    "/username-available",
    operation_id="checkLearnerUsername",
    summary="Is this username free for a child's sign-in?",
)
async def check_learner_username(
    username: Annotated[str, Query(min_length=1, max_length=40)],
    request: Request,
    response: Response,
    settings: AppSettings,
    current: Session,
    repository: Repository,
) -> UsernameAvailableResponse:
    scope = _parent_scope(request, response, settings, current)
    try:
        name = normalize_username(username)
    except LoginRuleError as err:
        return UsernameAvailableResponse(username=username, available=False, reason=str(err))
    repo = cast(LearnerLoginRepositoryPort, repository)
    with _errors_as_problem("Not found."):
        free = await repo.username_available(scope, name)
    return UsernameAvailableResponse(
        username=name, available=free, reason=None if free else "That username is taken."
    )


@parent_router.post(
    "/children/{learner_id}/sign-in",
    operation_id="createChildSignIn",
    summary="Switch on a child's own sign-in (ages 6–17)",
    status_code=status.HTTP_201_CREATED,
)
async def create_child_sign_in(
    learner_id: uuid.UUID,
    payload: CreateChildLoginRequest,
    request: Request,
    response: Response,
    settings: AppSettings,
    current: Session,
    repository: Repository,
    provider: Annotated[IdentityProviderPort, Depends(get_identity_provider)],
) -> ChildLoginResponse:
    scope = _authorize_portal_scope(
        request,
        response,
        settings,
        current,
        required_capabilities=(PARENT_READ,),
        require_csrf=True,
    )
    repo = cast(LearnerLoginRepositoryPort, repository)
    try:
        with _errors_as_problem("This child is not linked to your account."):
            login = await CreateLearnerLoginUseCase(
                repo, _child_identity(provider), settings.learner_login_domain
            ).execute(scope, learner_id, payload.username, payload.password, payload.pictures)
    except IdentityEmailTakenError as err:
        raise ApiProblem(
            status=status.HTTP_409_CONFLICT,
            title="Conflict",
            detail="That username is taken. Try another.",
        ) from err
    except IdentityPasswordRejectedError as err:
        raise ApiProblem(
            status=status.HTTP_422_UNPROCESSABLE_CONTENT,
            title="Validation Failed",
            detail=err.message,
        ) from err
    return ChildLoginResponse.from_domain(login)


@parent_router.put(
    "/children/{learner_id}/sign-in/secret",
    operation_id="resetChildSignInSecret",
    summary="Set a new picture PIN or password for a child (signs them out everywhere)",
)
async def reset_child_sign_in_secret(
    learner_id: uuid.UUID,
    payload: ChildSecretRequest,
    request: Request,
    response: Response,
    settings: AppSettings,
    current: Session,
    repository: Repository,
    provider: Annotated[IdentityProviderPort, Depends(get_identity_provider)],
) -> ChildLoginResponse:
    scope = _authorize_portal_scope(
        request,
        response,
        settings,
        current,
        required_capabilities=(PARENT_READ,),
        require_csrf=True,
    )
    repo = cast(LearnerLoginRepositoryPort, repository)
    try:
        with _errors_as_problem("This child is not linked to your account."):
            login = await ResetLearnerSecretUseCase(repo, _child_identity(provider)).execute(
                scope, learner_id, payload.password, payload.pictures
            )
    except IdentityPasswordRejectedError as err:
        raise ApiProblem(
            status=status.HTTP_422_UNPROCESSABLE_CONTENT,
            title="Validation Failed",
            detail=err.message,
        ) from err
    return ChildLoginResponse.from_domain(login)


@parent_router.post(
    "/children/{learner_id}/sign-in/status",
    operation_id="setChildSignInStatus",
    summary="Pause or resume a child's sign-in (pausing signs them out; work is kept)",
)
async def set_child_sign_in_status(
    learner_id: uuid.UUID,
    payload: ChildLoginStatusRequest,
    request: Request,
    response: Response,
    settings: AppSettings,
    current: Session,
    repository: Repository,
) -> ChildLoginResponse:
    scope = _authorize_portal_scope(
        request,
        response,
        settings,
        current,
        required_capabilities=(PARENT_READ,),
        require_csrf=True,
    )
    repo = cast(LearnerLoginRepositoryPort, repository)
    with _errors_as_problem("This child is not linked to your account."):
        await repo.set_learner_login_status(scope, learner_id, LoginStatus(payload.status))
        items = await repo.learner_logins(scope)
    return _child_login(items, learner_id)
