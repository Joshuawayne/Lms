"""People, guardian authority, and consent API routers."""

from app.modules.people.api.router import (
    admin_people_router,
    documents_router,
    me_family_router,
)

__all__ = [
    "admin_people_router",
    "documents_router",
    "me_family_router",
]
