"""Notification endpoints.

* ``/me/notifications`` — the signed-in person's inbox (any portal role), mark as read.
* ``/me/notification-preferences`` — switch email on or off per category.
* ``/webhooks/email/resend`` — signed delivery reports from the email provider (public).
* ``/admin/email-deliveries`` — the delivery log, and sending a failed email again.
"""

from __future__ import annotations

import uuid
from collections.abc import Generator
from contextlib import contextmanager
from datetime import UTC, datetime
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, Query, Request, Response, status
from pydantic import BaseModel, Field

from app.api.dependencies import get_notification_repository, get_settings
from app.api.problem_details import ApiProblem
from app.config import Settings
from app.modules.identity.api.cookies import apply_no_store_headers
from app.modules.identity.api.router import _resolve_authenticated_session
from app.modules.identity.application.commands import AuthenticatedSessionResult
from app.modules.notifications.application.ports import NotificationRepositoryPort, PortalScope
from app.modules.notifications.application.use_cases import (
    InboxUseCase,
    NotificationConflictError,
    NotificationForbiddenError,
    NotificationNotFoundError,
    NotificationUnavailableError,
    NotificationValidationError,
    ProcessEmailWebhookUseCase,
)
from app.modules.notifications.domain.delivery import WebhookVerificationError
from app.modules.people.api.router import _authorize_portal_scope

me_notifications_router = APIRouter(prefix="/me", tags=["notifications"])
webhooks_router = APIRouter(prefix="/webhooks", tags=["webhooks"])
admin_notifications_router = APIRouter(prefix="/admin", tags=["admin-notifications"])

Repository = Annotated[NotificationRepositoryPort, Depends(get_notification_repository)]
Session = Annotated[AuthenticatedSessionResult, Depends(_resolve_authenticated_session)]
AppSettings = Annotated[Settings, Depends(get_settings)]

ADMIN_READ = "admin:accounts:read"
ADMIN_WRITE = "admin:accounts:attach"
# Any one of these: every active portal role has its own inbox.
INBOX = (
    "admin:portal:access",
    "teacher:portal:access",
    "parent:family:read",
    "learner:portal:access",
)


@contextmanager
def _errors_as_problem(not_found: str) -> Generator[None]:
    try:
        yield
    except (NotificationNotFoundError, NotificationForbiddenError) as err:
        raise ApiProblem(
            status=status.HTTP_404_NOT_FOUND, title="Resource Not Found", detail=not_found
        ) from err
    except NotificationConflictError as err:
        raise ApiProblem(
            status=status.HTTP_409_CONFLICT, title="Conflict", detail=err.message
        ) from err
    except NotificationValidationError as err:
        raise ApiProblem(
            status=status.HTTP_422_UNPROCESSABLE_CONTENT,
            title="Validation Failed",
            detail=err.message,
        ) from err
    except NotificationUnavailableError as err:
        raise ApiProblem(
            status=status.HTTP_503_SERVICE_UNAVAILABLE,
            title="Service Unavailable",
            detail=err.message,
            headers={"Retry-After": "5", "Cache-Control": "no-store, private"},
        ) from err


def _scope(
    request: Request,
    response: Response,
    settings: Settings,
    current: AuthenticatedSessionResult,
    capabilities: tuple[str, ...] = INBOX,
    *,
    csrf: bool = False,
) -> PortalScope:
    tx = _authorize_portal_scope(
        request,
        response,
        settings,
        current,
        required_capabilities=capabilities,
        require_csrf=csrf,
    )
    return PortalScope(
        account_id=tx.account_id,
        supabase_user_id=tx.supabase_user_id,
        session_token_hash=tx.session_token_hash,
    )


# ─── inbox ──────────────────────────────────────────────────────────────────


class NotificationResponse(BaseModel):
    id: uuid.UUID
    event_type: str
    category: Literal["account", "applications", "live_classes"]
    title: str
    body: str
    link_url: str | None = None
    link_label: str | None = None
    link_is_external: bool
    created_at: datetime
    read_at: datetime | None = None


class NotificationListResponse(BaseModel):
    unread: int
    items: list[NotificationResponse]


class MarkReadRequest(BaseModel):
    ids: list[uuid.UUID] | None = Field(
        default=None, max_length=100, description="Omit to mark everything as read."
    )


class MarkReadResponse(BaseModel):
    marked: int


@me_notifications_router.get(
    "/notifications", operation_id="listMyNotifications", summary="My notification inbox"
)
async def list_my_notifications(
    request: Request,
    response: Response,
    settings: AppSettings,
    current: Session,
    repository: Repository,
    limit: Annotated[int, Query(ge=1, le=100)] = 20,
    before: Annotated[datetime | None, Query()] = None,
) -> NotificationListResponse:
    scope = _scope(request, response, settings, current)
    with _errors_as_problem("Not found."):
        unread, entries = await InboxUseCase(repository, settings.public_app_url).execute(
            scope, limit, before
        )
    return NotificationListResponse(
        unread=unread,
        items=[
            NotificationResponse(
                id=e.id,
                event_type=e.event_type,
                category=e.category,  # type: ignore[arg-type]
                title=e.title,
                body=e.body,
                link_url=e.link_url,
                link_label=e.link_label,
                link_is_external=e.link_is_external,
                created_at=e.created_at,
                read_at=e.read_at,
            )
            for e in entries
        ],
    )


@me_notifications_router.post(
    "/notifications/read", operation_id="markMyNotificationsRead", summary="Mark as read"
)
async def mark_my_notifications_read(
    payload: MarkReadRequest,
    request: Request,
    response: Response,
    settings: AppSettings,
    current: Session,
    repository: Repository,
) -> MarkReadResponse:
    scope = _scope(request, response, settings, current, csrf=True)
    with _errors_as_problem("Not found."):
        marked = await repository.mark_read(scope, payload.ids)
    return MarkReadResponse(marked=marked)


class PreferenceResponse(BaseModel):
    category: Literal["applications", "live_classes"]
    email_enabled: bool


class PreferenceListResponse(BaseModel):
    items: list[PreferenceResponse]


class SetPreferenceRequest(BaseModel):
    email_enabled: bool


@me_notifications_router.get(
    "/notification-preferences",
    operation_id="getMyNotificationPreferences",
    summary="Which categories I receive by email",
)
async def get_my_notification_preferences(
    request: Request,
    response: Response,
    settings: AppSettings,
    current: Session,
    repository: Repository,
) -> PreferenceListResponse:
    scope = _scope(request, response, settings, current)
    with _errors_as_problem("Not found."):
        prefs = await repository.preferences(scope)
    return PreferenceListResponse(
        items=[
            PreferenceResponse(category=p.category, email_enabled=p.email_enabled)  # type: ignore[arg-type]
            for p in prefs
        ]
    )


@me_notifications_router.put(
    "/notification-preferences/{category}",
    operation_id="setMyNotificationPreference",
    summary="Switch email on or off for one category",
)
async def set_my_notification_preference(
    category: Literal["applications", "live_classes"],
    payload: SetPreferenceRequest,
    request: Request,
    response: Response,
    settings: AppSettings,
    current: Session,
    repository: Repository,
) -> PreferenceListResponse:
    scope = _scope(request, response, settings, current, csrf=True)
    with _errors_as_problem("Not found."):
        await repository.set_preference(scope, category, payload.email_enabled)
        prefs = await repository.preferences(scope)
    return PreferenceListResponse(
        items=[
            PreferenceResponse(category=p.category, email_enabled=p.email_enabled)  # type: ignore[arg-type]
            for p in prefs
        ]
    )


# ─── provider webhook ───────────────────────────────────────────────────────


class WebhookAck(BaseModel):
    received: bool
    duplicate: bool


@webhooks_router.post(
    "/email/resend",
    operation_id="receiveResendWebhook",
    summary="Email delivery reports from Resend (signed)",
)
async def receive_resend_webhook(
    request: Request, settings: AppSettings, repository: Repository
) -> WebhookAck:
    if settings.email_webhook_secret is None:
        raise ApiProblem(
            status=status.HTTP_503_SERVICE_UNAVAILABLE,
            title="Service Unavailable",
            detail="Email webhooks are not configured.",
        )
    body = await request.body()
    headers = {k.lower(): v for k, v in request.headers.items()}
    try:
        with _errors_as_problem("Not found."):
            fresh = await ProcessEmailWebhookUseCase(
                repository, settings.email_webhook_secret.get_secret_value()
            ).execute(headers, body, datetime.now(tz=UTC))
    except WebhookVerificationError as err:
        raise ApiProblem(
            status=status.HTTP_401_UNAUTHORIZED, title="Unauthorized", detail=str(err)
        ) from err
    return WebhookAck(received=True, duplicate=not fresh)


# ─── administrator ──────────────────────────────────────────────────────────


class DeliveryResponse(BaseModel):
    id: uuid.UUID
    event_type: str
    recipient_email: str
    email_status: str
    email_attempts: int
    last_error: str | None = None
    created_at: datetime
    sent_at: datetime | None = None
    delivered_at: datetime | None = None
    suppressed: bool


class DeliveryListResponse(BaseModel):
    items: list[DeliveryResponse]


@admin_notifications_router.get(
    "/email-deliveries",
    operation_id="listAdminEmailDeliveries",
    summary="Email delivery log",
)
async def list_admin_email_deliveries(
    request: Request,
    response: Response,
    settings: AppSettings,
    current: Session,
    repository: Repository,
    status_filter: Annotated[
        Literal[
            "pending",
            "sending",
            "sent",
            "delivered",
            "bounced",
            "complained",
            "failed",
            "suppressed",
            "skipped",
            "cancelled",
        ]
        | None,
        Query(alias="status"),
    ] = None,
    limit: Annotated[int, Query(ge=1, le=200)] = 50,
) -> DeliveryListResponse:
    scope = _scope(request, response, settings, current, (ADMIN_READ,))
    apply_no_store_headers(response)
    with _errors_as_problem("Not found."):
        rows = await repository.deliveries(scope, status_filter, limit)
    return DeliveryListResponse(
        items=[
            DeliveryResponse(
                id=r.id,
                event_type=r.event_type,
                recipient_email=r.recipient_email,
                email_status=r.email_status,
                email_attempts=r.email_attempts,
                last_error=r.last_error,
                created_at=r.created_at,
                sent_at=r.sent_at,
                delivered_at=r.delivered_at,
                suppressed=r.suppressed,
            )
            for r in rows
        ]
    )


@admin_notifications_router.post(
    "/email-deliveries/{notification_id}/retry",
    operation_id="retryAdminEmailDelivery",
    summary="Send a failed email again",
    status_code=status.HTTP_204_NO_CONTENT,
)
async def retry_admin_email_delivery(
    notification_id: uuid.UUID,
    request: Request,
    response: Response,
    settings: AppSettings,
    current: Session,
    repository: Repository,
) -> Response:
    scope = _scope(request, response, settings, current, (ADMIN_WRITE,), csrf=True)
    with _errors_as_problem("Email not found."):
        await repository.retry(scope, notification_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
