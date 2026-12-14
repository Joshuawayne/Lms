"""API endpoints and schemas for the programs module."""

from app.modules.programs.api.admin_enrolment_router import admin_classes_router
from app.modules.programs.api.router import router

__all__ = ["admin_classes_router", "router"]
