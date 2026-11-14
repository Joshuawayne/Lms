"""Compose the version-one API without embedding business rules."""

from fastapi import APIRouter

from app.api.v1.health import router as health_router
from app.modules.identity.api import admin_router, auth_router, me_router
from app.modules.people.api import (
    admin_people_router,
    documents_router,
    me_family_router,
)
from app.modules.programs.api import router as programs_router

router = APIRouter(prefix="/api/v1")
router.include_router(health_router)
router.include_router(programs_router)
router.include_router(documents_router)
router.include_router(auth_router)
router.include_router(me_router)
router.include_router(me_family_router)
router.include_router(admin_router)
router.include_router(admin_people_router)
