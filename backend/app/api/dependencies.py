"""Resolve request-scoped application dependencies."""

from typing import cast

from fastapi import Request

from app.api.problem_details import ApiProblem
from app.config import Settings
from app.modules.activities.application.ports import ActivityRepositoryPort
from app.modules.assessments.application.ports import ObservationRepositoryPort
from app.modules.attendance.application.ports import AttendanceRepositoryPort
from app.modules.guidance.application.ports import ReflectionRepositoryPort
from app.modules.identity.application.ports import (
    AuthRateLimiterPort,
    IdentityProviderPort,
    IdentityRepositoryPort,
    TokenCipherPort,
)
from app.modules.live_classes.application.ports import LiveClassRepositoryPort
from app.modules.notifications.application.ports import NotificationRepositoryPort
from app.modules.people.application.parent_portal import ParentPortalRepositoryPort
from app.modules.people.application.ports import (
    FamilyPortalRepositoryPort,
    PublicLegalDocumentRepositoryPort,
)
from app.modules.programs.application.enrolment_ports import ClassEnrolmentRepositoryPort
from app.modules.programs.application.ports import (
    ApplicationRepository,
    ProgramRepository,
)
from app.modules.reports.application.ports import ReportRepositoryPort
from app.modules.skills.application.ports import SkillRepositoryPort
from app.modules.submissions.application.ports import SubmissionRepositoryPort
from app.shared.application.database_probe import DatabaseProbe


def get_settings(request: Request) -> Settings:
    settings = getattr(request.app.state, "settings", None)
    if settings is None:
        return Settings()
    return cast(Settings, settings)


def get_database_probe(request: Request) -> DatabaseProbe | None:
    return cast(DatabaseProbe | None, getattr(request.app.state, "database_probe", None))


def get_program_repository(request: Request) -> ProgramRepository:
    repo = getattr(request.app.state, "program_repository", None)
    if repo is None:
        raise ApiProblem(
            status=503,
            title="Service Unavailable",
            detail="Program repository is not configured.",
        )
    return cast(ProgramRepository, repo)


def get_application_repository(request: Request) -> ApplicationRepository:
    repo = getattr(request.app.state, "application_repository", None)
    if repo is None:
        raise ApiProblem(
            status=503,
            title="Service Unavailable",
            detail="Application repository is not configured.",
        )
    return cast(ApplicationRepository, repo)


def get_identity_provider(request: Request) -> IdentityProviderPort:
    provider = getattr(request.app.state, "identity_provider", None)
    if provider is None:
        raise ApiProblem(
            status=503,
            title="Authentication Service Unavailable",
            detail="Authentication provider is not configured.",
        )
    return cast(IdentityProviderPort, provider)


def get_identity_repository(request: Request) -> IdentityRepositoryPort:
    repo = getattr(request.app.state, "identity_repository", None)
    if repo is None:
        raise ApiProblem(
            status=503,
            title="Authentication Service Unavailable",
            detail="Portal identity persistence is not configured.",
        )
    return cast(IdentityRepositoryPort, repo)


def get_token_cipher(request: Request) -> TokenCipherPort:
    cipher = getattr(request.app.state, "token_cipher", None)
    if cipher is None:
        raise ApiProblem(
            status=503,
            title="Authentication Service Unavailable",
            detail="Session token encryption is not configured.",
        )
    return cast(TokenCipherPort, cipher)


def get_auth_rate_limiter(request: Request) -> AuthRateLimiterPort:
    limiter = getattr(request.app.state, "auth_rate_limiter", None)
    if limiter is None:
        raise ApiProblem(
            status=503,
            title="Authentication Service Unavailable",
            detail="Authentication rate limiter is not configured.",
        )
    return cast(AuthRateLimiterPort, limiter)


def get_public_legal_document_repository(request: Request) -> PublicLegalDocumentRepositoryPort:
    repo = getattr(request.app.state, "public_legal_document_repository", None)
    if repo is None:
        raise ApiProblem(
            status=503,
            title="Service Unavailable",
            detail="Legal document repository is not configured.",
        )
    return cast(PublicLegalDocumentRepositoryPort, repo)


def get_family_portal_repository(request: Request) -> FamilyPortalRepositoryPort:
    repo = getattr(request.app.state, "family_portal_repository", None)
    if repo is None:
        raise ApiProblem(
            status=503,
            title="Service Unavailable",
            detail="Family and consent repository is not configured.",
        )
    return cast(FamilyPortalRepositoryPort, repo)


def get_class_enrolment_repository(request: Request) -> ClassEnrolmentRepositoryPort:
    repo = getattr(request.app.state, "class_enrolment_repository", None)
    if repo is None:
        raise ApiProblem(
            status=503,
            title="Service Unavailable",
            detail="Class and enrolment repository is not configured.",
        )
    return cast(ClassEnrolmentRepositoryPort, repo)


def get_attendance_repository(request: Request) -> AttendanceRepositoryPort:
    repo = getattr(request.app.state, "attendance_repository", None)
    if repo is None:
        raise ApiProblem(
            status=503,
            title="Service Unavailable",
            detail="Attendance repository is not configured.",
        )
    return cast(AttendanceRepositoryPort, repo)


def get_observation_repository(request: Request) -> ObservationRepositoryPort:
    repo = getattr(request.app.state, "observation_repository", None)
    if repo is None:
        raise ApiProblem(
            status=503,
            title="Service Unavailable",
            detail="Observation repository is not configured.",
        )
    return cast(ObservationRepositoryPort, repo)


def get_reflection_repository(request: Request) -> ReflectionRepositoryPort:
    repo = getattr(request.app.state, "reflection_repository", None)
    if repo is None:
        raise ApiProblem(
            status=503,
            title="Service Unavailable",
            detail="Reflection repository is not configured.",
        )
    return cast(ReflectionRepositoryPort, repo)


def get_report_repository(request: Request) -> ReportRepositoryPort:
    repo = getattr(request.app.state, "report_repository", None)
    if repo is None:
        raise ApiProblem(
            status=503,
            title="Service Unavailable",
            detail="Report repository is not configured.",
        )
    return cast(ReportRepositoryPort, repo)


def get_activity_repository(request: Request) -> ActivityRepositoryPort:
    repo = getattr(request.app.state, "activity_repository", None)
    if repo is None:
        raise ApiProblem(
            status=503,
            title="Service Unavailable",
            detail="Activity repository is not configured.",
        )
    return cast(ActivityRepositoryPort, repo)


def get_submission_repository(request: Request) -> SubmissionRepositoryPort:
    repo = getattr(request.app.state, "submission_repository", None)
    if repo is None:
        raise ApiProblem(
            status=503,
            title="Service Unavailable",
            detail="Submission repository is not configured.",
        )
    return cast(SubmissionRepositoryPort, repo)


def get_live_class_repository(request: Request) -> LiveClassRepositoryPort:
    repo = getattr(request.app.state, "live_class_repository", None)
    if repo is None:
        raise ApiProblem(
            status=503,
            title="Service Unavailable",
            detail="Live class repository is not configured.",
        )
    return cast(LiveClassRepositoryPort, repo)


def get_parent_portal_repository(request: Request) -> ParentPortalRepositoryPort:
    repo = getattr(request.app.state, "parent_portal_repository", None)
    if repo is None:
        raise ApiProblem(
            status=503,
            title="Service Unavailable",
            detail="Parent portal repository is not configured.",
        )
    return cast(ParentPortalRepositoryPort, repo)


def get_notification_repository(request: Request) -> NotificationRepositoryPort:
    repo = getattr(request.app.state, "notification_repository", None)
    if repo is None:
        raise ApiProblem(
            status=503,
            title="Service Unavailable",
            detail="Notification repository is not configured.",
        )
    return cast(NotificationRepositoryPort, repo)


def get_token_cipher_optional(request: Request) -> TokenCipherPort | None:
    """The secret cipher, or None when no encryption key is configured."""
    return cast("TokenCipherPort | None", getattr(request.app.state, "token_cipher", None))


def get_skill_repository(request: Request) -> SkillRepositoryPort:
    repo = getattr(request.app.state, "skill_repository", None)
    if repo is None:
        raise ApiProblem(
            status=503,
            title="Service Unavailable",
            detail="Skill repository is not configured.",
        )
    return cast(SkillRepositoryPort, repo)
