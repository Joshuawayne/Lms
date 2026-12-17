"""Cookie lifecycle, no-store cache headers, Origin verification, and client IP resolution.

Ensures authenticated responses and Set-Cookie headers never enter shared HTTP
or ISR caches, enforces strict allowed-origin checks on state-changing requests,
and trusts forwarded client addresses only from explicitly configured proxies.
"""

from __future__ import annotations

from urllib.parse import urlsplit

from fastapi import Request, Response

from app.config import Settings
from app.modules.identity.application.commands import hash_token
from app.modules.identity.application.errors import CsrfValidationError

CSRF_HEADER_NAME = "X-CSRF-Token"


def apply_no_store_headers(response: Response) -> None:
    """Prevent shared HTTP/CDN/ISR caching of identity and portal responses."""
    response.headers["Cache-Control"] = "no-store, private"
    response.headers["Pragma"] = "no-cache"
    response.headers["Vary"] = "Cookie, Origin"


def set_pre_session_csrf_cookie(
    response: Response,
    settings: Settings,
    *,
    raw_csrf_token: str,
) -> None:
    """Set the HttpOnly cookie holding the SHA-256 hash of a pre-session CSRF token."""
    apply_no_store_headers(response)
    response.set_cookie(
        key=settings.csrf_cookie_name,
        value=hash_token(raw_csrf_token),
        httponly=True,
        secure=settings.cookie_secure,
        samesite="lax",
        path="/",
        max_age=3600,
    )


SHARED_DEVICE_COOKIE = "jjenga_shared_device"


def is_shared_device(request: Request) -> bool:
    """True when this browser signed in with "shared device" ticked."""
    return request.cookies.get(SHARED_DEVICE_COOKIE) == "1"


def set_session_cookies(
    response: Response,
    settings: Settings,
    *,
    raw_session_token: str,
    raw_csrf_token: str,
    persistent: bool = True,
) -> None:
    """Set the opaque HttpOnly session cookie and its matching CSRF digest cookie.

    ``persistent=False`` (a shared device) sets browser-session cookies that end when the browser
    closes, as well as on the shorter server-side timeout.
    """
    max_age = settings.session_absolute_timeout_seconds if persistent else None
    apply_no_store_headers(response)
    response.set_cookie(
        key=settings.session_cookie_name,
        value=raw_session_token,
        httponly=True,
        secure=settings.cookie_secure,
        samesite="lax",
        path="/",
        max_age=max_age,
    )
    response.set_cookie(
        key=settings.csrf_cookie_name,
        value=hash_token(raw_csrf_token),
        httponly=True,
        secure=settings.cookie_secure,
        samesite="lax",
        path="/",
        max_age=max_age,
    )
    if persistent:
        response.delete_cookie(key=SHARED_DEVICE_COOKIE, path="/")
    else:
        response.set_cookie(
            key=SHARED_DEVICE_COOKIE,
            value="1",
            httponly=True,
            secure=settings.cookie_secure,
            samesite="lax",
            path="/",
        )


def clear_auth_cookies(response: Response, settings: Settings) -> None:
    """Clear both session and CSRF cookies on sign-out or session invalidation."""
    apply_no_store_headers(response)
    response.delete_cookie(
        key=settings.session_cookie_name,
        httponly=True,
        secure=settings.cookie_secure,
        samesite="lax",
        path="/",
    )
    response.delete_cookie(
        key=settings.csrf_cookie_name,
        httponly=True,
        secure=settings.cookie_secure,
        samesite="lax",
        path="/",
    )
    response.delete_cookie(key=SHARED_DEVICE_COOKIE, path="/")


def enforce_allowed_origin(request: Request, settings: Settings) -> None:
    """Enforce strict allowed-origin verification on state-changing requests.

    SameSite=Lax alone is insufficient against all cross-site scenarios. When
    an Origin or Referer header is present on a state-changing request, its
    scheme://host[:port] must belong to settings.allowed_state_change_origins.
    """
    allowed = settings.allowed_state_change_origins
    if not allowed:
        return

    origin = request.headers.get("origin")
    if origin:
        normalized = origin.strip().rstrip("/")
        if normalized not in allowed:
            raise CsrfValidationError("Request origin is not permitted.")
        return

    referer = request.headers.get("referer")
    if referer:
        parsed = urlsplit(referer.strip())
        if not parsed.scheme or not parsed.netloc:
            raise CsrfValidationError("Request referer is malformed.")
        referer_origin = f"{parsed.scheme}://{parsed.netloc}"
        if referer_origin not in allowed:
            raise CsrfValidationError("Request referer origin is not permitted.")


def resolve_client_ip(request: Request, settings: Settings) -> str:
    """Resolve client IP address, trusting X-Forwarded-For only from configured proxies."""
    peer_ip = request.client.host if request.client else "unknown"
    if settings.trusted_proxy_ips and peer_ip in settings.trusted_proxy_ips:
        forwarded = request.headers.get("x-forwarded-for")
        if forwarded:
            first_hop = forwarded.split(",")[0].strip()
            if first_hop:
                return first_hop
    return peer_ip
