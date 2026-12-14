"""Compose the version-one API without embedding business rules."""

from fastapi import APIRouter

from app.api.v1.health import router as health_router
from app.modules.attendance.api.router import admin_attendance_router
from app.modules.attendance.api.teacher_router import teacher_router
from app.modules.identity.api import admin_router, auth_router, me_router
from app.modules.people.api import (
    admin_people_router,
    documents_router,
    me_family_router,
)
from app.modules.programs.api import admin_classes_router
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
router.include_router(admin_classes_router)
router.include_router(admin_attendance_router)
router.include_router(teacher_router)
