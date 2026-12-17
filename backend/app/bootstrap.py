"""Composition root: connect framework adapters and application capabilities."""

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from http import HTTPStatus

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from starlette.exceptions import HTTPException
from starlette.middleware.cors import CORSMiddleware
from starlette.responses import JSONResponse

from app import __version__
from app.api.middleware.exception_handler import ExceptionHandlerMiddleware
from app.api.middleware.request_context import RequestContextMiddleware
from app.api.middleware.submission_protection import SubmissionProtectionMiddleware
from app.api.problem_details import ApiProblem, ProblemDetails, problem_response
from app.api.v1.router import router
from app.config import Settings
from app.infrastructure.database.connection import (
    PostgresProbe,
    create_connection_factory,
    create_portal_connection_factory,
)
from app.modules.activities.application.ports import ActivityRepositoryPort
from app.modules.activities.infrastructure.postgres import PostgresActivityRepository
from app.modules.assessments.application.ports import ObservationRepositoryPort
from app.modules.assessments.infrastructure.postgres import PostgresObservationRepository
from app.modules.attendance.application.ports import AttendanceRepositoryPort
from app.modules.attendance.infrastructure.postgres import PostgresAttendanceRepository
from app.modules.guidance.application.ports import ReflectionRepositoryPort
from app.modules.guidance.infrastructure.postgres import PostgresReflectionRepository
from app.modules.identity.application.errors import AuthServiceUnavailableError
from app.modules.identity.application.ports import (
    AuthRateLimiterPort,
    IdentityProviderPort,
    IdentityRepositoryPort,
    TokenCipherPort,
)
from app.modules.identity.infrastructure.crypto import FernetTokenCipher
from app.modules.identity.infrastructure.jwt_verifier import SupabaseJwtVerifier
from app.modules.identity.infrastructure.postgres import (
    PostgresAuthRateLimiter,
    PostgresIdentityRepository,
)
from app.modules.identity.infrastructure.supabase_auth import SupabaseAuthAdapter
from app.modules.live_classes.application.ports import LiveClassRepositoryPort
from app.modules.live_classes.infrastructure.postgres import PostgresLiveClassRepository
from app.modules.notifications.application.ports import (
    EmailSenderPort,
    NotificationRepositoryPort,
)
from app.modules.notifications.application.use_cases import DispatchEmailsUseCase
from app.modules.notifications.infrastructure.email import LogEmailSender, ResendEmailSender
from app.modules.notifications.infrastructure.postgres import PostgresNotificationRepository
from app.modules.notifications.infrastructure.worker import EmailDispatchWorker
from app.modules.people.application.errors import PeopleServiceUnavailableError
from app.modules.people.application.parent_portal import ParentPortalRepositoryPort
from app.modules.people.application.ports import (
    FamilyPortalRepositoryPort,
    PublicLegalDocumentRepositoryPort,
)
from app.modules.people.infrastructure.parent_postgres import PostgresParentPortalRepository
from app.modules.people.infrastructure.postgres import (
    PostgresFamilyPortalRepository,
    PostgresPublicLegalDocumentRepository,
)
from app.modules.programs.application.enrolment_ports import ClassEnrolmentRepositoryPort
from app.modules.programs.application.errors import ProgramServiceUnavailableError
from app.modules.programs.application.ports import (
    ApplicationRepository,
    ProgramRepository,
)
from app.modules.programs.infrastructure.enrolment_postgres import (
    PostgresClassEnrolmentRepository,
)
from app.modules.programs.infrastructure.postgres import (
    PostgresApplicationRepository,
    PostgresProgramRepository,
)
from app.modules.reports.application.ports import ReportRepositoryPort
from app.modules.reports.infrastructure.postgres import PostgresReportRepository
from app.modules.skills.application.ports import SkillRepositoryPort
from app.modules.skills.infrastructure.postgres import PostgresSkillRepository
from app.modules.submissions.application.ports import SubmissionRepositoryPort
from app.modules.submissions.infrastructure.postgres import PostgresSubmissionRepository
from app.modules.submissions.infrastructure.retention import LearningEventRetention
from app.shared.application.database_probe import DatabaseProbe


def create_app(
    settings: Settings | None = None,
    database_probe: DatabaseProbe | None = None,
    program_repository: ProgramRepository | None = None,
    application_repository: ApplicationRepository | None = None,
    identity_provider: IdentityProviderPort | None = None,
    identity_repository: IdentityRepositoryPort | None = None,
    token_cipher: TokenCipherPort | None = None,
    auth_rate_limiter: AuthRateLimiterPort | None = None,
    public_legal_document_repository: PublicLegalDocumentRepositoryPort | None = None,
    family_portal_repository: FamilyPortalRepositoryPort | None = None,
    class_enrolment_repository: ClassEnrolmentRepositoryPort | None = None,
    attendance_repository: AttendanceRepositoryPort | None = None,
    observation_repository: ObservationRepositoryPort | None = None,
    reflection_repository: ReflectionRepositoryPort | None = None,
    report_repository: ReportRepositoryPort | None = None,
    activity_repository: ActivityRepositoryPort | None = None,
    submission_repository: SubmissionRepositoryPort | None = None,
    live_class_repository: LiveClassRepositoryPort | None = None,
    parent_portal_repository: ParentPortalRepositoryPort | None = None,
    notification_repository: NotificationRepositoryPort | None = None,
    skill_repository: SkillRepositoryPort | None = None,
    email_sender: EmailSenderPort | None = None,
) -> FastAPI:
    settings = settings if settings is not None else Settings()
    if settings.database_url is not None:
        if database_probe is None:
            database_probe = PostgresProbe(settings.database_url, settings.database_sslrootcert)
        if program_repository is None:
            factory = create_connection_factory(
                settings.database_url, settings.database_sslrootcert
            )
            program_repository = PostgresProgramRepository(factory)
        if application_repository is None:
            factory = create_connection_factory(
                settings.database_url, settings.database_sslrootcert
            )
            application_repository = PostgresApplicationRepository(factory)
        if public_legal_document_repository is None:
            factory = create_connection_factory(
                settings.database_url, settings.database_sslrootcert
            )
            public_legal_document_repository = PostgresPublicLegalDocumentRepository(factory)

    if settings.auth_token_encryption_key is not None and token_cipher is None:
        token_cipher = FernetTokenCipher(settings.auth_token_encryption_key)

    if settings.portal_database_url is not None:
        portal_factory = create_portal_connection_factory(
            settings.portal_database_url, settings.database_sslrootcert
        )
        if identity_repository is None:
            identity_repository = PostgresIdentityRepository(portal_factory)
        if auth_rate_limiter is None:
            auth_rate_limiter = PostgresAuthRateLimiter(portal_factory)
        if family_portal_repository is None:
            family_portal_repository = PostgresFamilyPortalRepository(portal_factory)
        if class_enrolment_repository is None:
            class_enrolment_repository = PostgresClassEnrolmentRepository(portal_factory)
        if attendance_repository is None:
            attendance_repository = PostgresAttendanceRepository(portal_factory)
        if observation_repository is None:
            observation_repository = PostgresObservationRepository(portal_factory)
        if reflection_repository is None:
            reflection_repository = PostgresReflectionRepository(portal_factory)
        if report_repository is None:
            report_repository = PostgresReportRepository(portal_factory)
        if activity_repository is None:
            activity_repository = PostgresActivityRepository(portal_factory)
        if submission_repository is None:
            submission_repository = PostgresSubmissionRepository(portal_factory)
        if live_class_repository is None:
            live_class_repository = PostgresLiveClassRepository(portal_factory)
        if parent_portal_repository is None:
            api_factory = (
                create_connection_factory(settings.database_url, settings.database_sslrootcert)
                if settings.database_url is not None
                else None
            )
            parent_portal_repository = PostgresParentPortalRepository(portal_factory, api_factory)
        if notification_repository is None:
            notification_repository = PostgresNotificationRepository(portal_factory)
        if skill_repository is None:
            skill_repository = PostgresSkillRepository(portal_factory)

    if (
        settings.supabase_url is not None
        and settings.supabase_publishable_key is not None
        and settings.supabase_auth_base_url is not None
        and settings.supabase_jwks_url is not None
        and settings.supabase_jwt_issuer is not None
        and identity_provider is None
    ):
        jwt_verifier = SupabaseJwtVerifier(
            issuer=settings.supabase_jwt_issuer,
            jwks_url=settings.supabase_jwks_url,
            publishable_key=settings.supabase_publishable_key,
            legacy_hs256_secret=settings.supabase_jwt_legacy_secret,
        )
        identity_provider = SupabaseAuthAdapter(
            auth_base_url=settings.supabase_auth_base_url,
            publishable_key=settings.supabase_publishable_key,
            jwt_verifier=jwt_verifier,
            secret_key=settings.supabase_secret_key,
        )

    if email_sender is None:
        if settings.email_provider == "resend" and settings.resend_api_key is not None:
            email_sender = ResendEmailSender(
                settings.resend_api_key, settings.email_from, reply_to=settings.email_reply_to
            )
        elif settings.email_provider == "log":
            email_sender = LogEmailSender()

    worker: EmailDispatchWorker | None = None
    if (
        settings.notifications_worker_enabled
        and settings.environment != "test"
        and notification_repository is not None
        and email_sender is not None
    ):
        worker = EmailDispatchWorker(
            DispatchEmailsUseCase(
                notification_repository, email_sender, token_cipher, settings.public_app_url
            ),
            interval_seconds=settings.notifications_worker_interval_seconds,
        )

    retention: LearningEventRetention | None = None
    if settings.portal_database_url is not None and settings.environment != "test":
        retention = LearningEventRetention(
            create_portal_connection_factory(
                settings.portal_database_url, settings.database_sslrootcert
            )
        )

    @asynccontextmanager
    async def lifespan(_app: FastAPI) -> AsyncIterator[None]:
        if worker is not None:
            worker.start()
        if retention is not None:
            retention.start()
        try:
            yield
        finally:
            if worker is not None:
                await worker.stop()
            if retention is not None:
                await retention.stop()

    app = FastAPI(
        lifespan=lifespan,
        title="Jjenga Code LMS API",
        version=__version__,
        description=(
            "Core catalogue, programs, enrolment applications, and authenticated portal sessions."
        ),
        docs_url="/api/docs",
        redoc_url=None,
        openapi_url="/api/openapi.json",
        debug=False,
        responses={
            status: {
                "description": HTTPStatus(status).phrase,
                "content": {
                    "application/problem+json": {"schema": ProblemDetails.model_json_schema()}
                },
            }
            for status in [404, 422, 500]
        },
    )
    app.state.settings = settings
    app.state.database_probe = database_probe
    app.state.program_repository = program_repository
    app.state.application_repository = application_repository
    app.state.identity_provider = identity_provider
    app.state.identity_repository = identity_repository
    app.state.token_cipher = token_cipher
    app.state.auth_rate_limiter = auth_rate_limiter
    app.state.public_legal_document_repository = public_legal_document_repository
    app.state.family_portal_repository = family_portal_repository
    app.state.class_enrolment_repository = class_enrolment_repository
    app.state.attendance_repository = attendance_repository
    app.state.observation_repository = observation_repository
    app.state.reflection_repository = reflection_repository
    app.state.report_repository = report_repository
    app.state.activity_repository = activity_repository
    app.state.submission_repository = submission_repository
    app.state.live_class_repository = live_class_repository
    app.state.parent_portal_repository = parent_portal_repository
    app.state.notification_repository = notification_repository
    app.state.skill_repository = skill_repository
    app.state.email_sender = email_sender

    @app.exception_handler(ApiProblem)
    async def handle_problem(request: Request, error: ApiProblem) -> JSONResponse:
        headers = dict(error.headers or {})
        if request.url.path.startswith(("/api/v1/auth", "/api/v1/me", "/api/v1/admin")):
            headers.setdefault("Cache-Control", "no-store, private")
        return problem_response(
            request,
            status=error.status,
            title=error.title,
            detail=error.detail,
            headers=headers,
        )

    @app.exception_handler(ProgramServiceUnavailableError)
    async def handle_unavailable(
        request: Request, error: ProgramServiceUnavailableError
    ) -> JSONResponse:
        # A retryable outage, deliberately distinct from 404 so clients never treat
        # "the database is down" as "this program does not exist".
        return problem_response(
            request,
            status=503,
            title="Service Unavailable",
            detail=error.message,
            headers={"Retry-After": "5"},
        )

    @app.exception_handler(AuthServiceUnavailableError)
    async def handle_auth_unavailable(
        request: Request, error: AuthServiceUnavailableError
    ) -> JSONResponse:
        return problem_response(
            request,
            status=503,
            title="Authentication Service Unavailable",
            detail=error.message,
            headers={"Retry-After": "5", "Cache-Control": "no-store, private"},
        )

    @app.exception_handler(PeopleServiceUnavailableError)
    async def handle_people_unavailable(
        request: Request, error: PeopleServiceUnavailableError
    ) -> JSONResponse:
        headers: dict[str, str] = {"Retry-After": "5"}
        if request.url.path.startswith(("/api/v1/auth", "/api/v1/me", "/api/v1/admin")):
            headers["Cache-Control"] = "no-store, private"
        return problem_response(
            request,
            status=503,
            title="Service Unavailable",
            detail=error.message,
            headers=headers,
        )

    @app.exception_handler(HTTPException)
    async def handle_http_error(request: Request, error: HTTPException) -> JSONResponse:
        return problem_response(
            request,
            status=error.status_code,
            title=HTTPStatus(error.status_code).phrase,
            detail=error.detail if isinstance(error.detail, str) else "The request failed.",
            headers=error.headers,
        )

    @app.exception_handler(RequestValidationError)
    async def handle_invalid_request(
        request: Request, error: RequestValidationError
    ) -> JSONResponse:
        return problem_response(
            request,
            status=422,
            title="Unprocessable Content",
            detail="Check the request fields and try again.",
            errors=[
                {"location": list(item["loc"]), "code": item["type"], "message": item["msg"]}
                for item in error.errors()
            ],
        )

    app.include_router(router)

    # In FastAPI / Starlette, middleware is executed in reverse order of addition.
    # CORSMiddleware is added last so it becomes the outermost layer, ensuring
    # preflights are handled and CORS headers are attached to all responses
    # (including error responses produced by inner middleware).  The submission
    # protection sits innermost so its 413/429 problems carry a request ID and CORS.
    app.add_middleware(
        SubmissionProtectionMiddleware,
        max_body_bytes=settings.max_request_body_bytes,
        rate_limit=settings.submission_rate_limit,
        window_seconds=settings.submission_rate_window_seconds,
    )
    app.add_middleware(ExceptionHandlerMiddleware)
    app.add_middleware(RequestContextMiddleware)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_credentials=True,
        # Every method a route uses must be listed, or browsers fail the preflight (PUT is used
        # by class edits and attendance registers).
        allow_methods=["GET", "POST", "PUT", "PATCH", "OPTIONS"],
        allow_headers=["Accept", "Content-Type", "X-Request-ID", "X-CSRF-Token"],
        expose_headers=["X-Request-ID", "Retry-After"],
    )
    return app
