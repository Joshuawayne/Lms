"""Expose the identity, current-user, and protected administrator entry routers."""

from app.modules.identity.api.router import admin_router, auth_router, me_router

__all__ = ["admin_router", "auth_router", "me_router"]
