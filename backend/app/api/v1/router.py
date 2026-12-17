"""Compose the version-one API without embedding business rules."""

from fastapi import APIRouter

from app.api.v1.health import router as health_router
from app.modules.activities.api.router import activities_router
from app.modules.assessments.api.teacher_assessments_router import teacher_assessments_router
from app.modules.assessments.api.teacher_router import teacher_growth_router
from app.modules.attendance.api.router import admin_attendance_router
from app.modules.attendance.api.teacher_router import teacher_router
from app.modules.guidance.api.teacher_router import teacher_reflections_router
from app.modules.identity.api import admin_router, auth_router, me_router
from app.modules.live_classes.api.router import live_classes_router
from app.modules.notifications.api.router import (
    admin_notifications_router,
    me_notifications_router,
    webhooks_router,
)
from app.modules.people.api import (
    admin_people_router,
    documents_router,
    me_family_router,
)
from app.modules.people.api.learner_router import learner_router
from app.modules.people.api.parent_router import (
    admin_invitations_router,
    parent_router,
    public_invitations_router,
)
from app.modules.programs.api import admin_classes_router
from app.modules.programs.api import router as programs_router
from app.modules.reports.api.router import admin_reports_router, teacher_reports_router
from app.modules.skills.api.router import admin_skills_router, skills_router
from app.modules.submissions.api.learner_router import learner_work_router
from app.modules.submissions.api.router import assignments_router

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
router.include_router(teacher_growth_router)
router.include_router(teacher_assessments_router)
router.include_router(teacher_reflections_router)
router.include_router(teacher_reports_router)
router.include_router(admin_reports_router)
router.include_router(activities_router)
router.include_router(assignments_router)
router.include_router(live_classes_router)
router.include_router(admin_invitations_router)
router.include_router(public_invitations_router)
router.include_router(parent_router)
router.include_router(learner_router)
router.include_router(learner_work_router)
router.include_router(skills_router)
router.include_router(admin_skills_router)
router.include_router(me_notifications_router)
router.include_router(webhooks_router)
router.include_router(admin_notifications_router)
