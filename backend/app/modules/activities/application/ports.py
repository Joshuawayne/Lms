"""Repository contract and errors for the activity library (``lms_portal``)."""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import Protocol

from app.modules.activities.domain.entities import ActivityContent, ActivityDetail, LibraryItem
from app.modules.people.application.ports import PortalTxScope


class ActivityError(Exception):
    def __init__(self, message: str) -> None:
        super().__init__(message)
        self.message = message


class ActivityNotFoundError(ActivityError):
    pass


class ActivityValidationError(ActivityError):
    pass


class ActivityConflictError(ActivityError):
    pass


class ActivityForbiddenError(ActivityError):
    def __init__(self, message: str = "Teacher or administrator authority is required.") -> None:
        super().__init__(message)


class ActivityUnavailableError(ActivityError):
    def __init__(self) -> None:
        super().__init__("Activities are temporarily unavailable. Please try again shortly.")


class ActivityRepositoryPort(Protocol):
    async def library(self, scope: PortalTxScope) -> list[LibraryItem]:
        """Templates, published activities and the caller's own drafts."""

    async def get(self, scope: PortalTxScope, activity_id: uuid.UUID) -> ActivityDetail:
        """One activity: the draft for its owner, plus published versions."""

    async def create(
        self, scope: PortalTxScope, content: ActivityContent, based_on_version_id: uuid.UUID | None
    ) -> uuid.UUID:
        """Create a draft owned by the caller."""

    async def save_draft(
        self,
        scope: PortalTxScope,
        activity_id: uuid.UUID,
        expected_updated_at: datetime,
        content: ActivityContent,
    ) -> datetime:
        """Autosave the owner's draft; returns the new draft timestamp."""

    async def publish(
        self, scope: PortalTxScope, activity_id: uuid.UUID, expected_updated_at: datetime
    ) -> uuid.UUID:
        """Publish the draft as the next immutable version; returns the version id."""

    async def archive(self, scope: PortalTxScope, activity_id: uuid.UUID) -> None:
        """Hide an activity from the library (versions and assignments stay)."""
