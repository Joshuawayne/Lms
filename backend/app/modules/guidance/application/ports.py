"""Repository contract and errors for private teacher reflections (``lms_portal``)."""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import Protocol

from app.modules.guidance.domain.reflections import Reflection, ReflectionDraft, SessionToReflect
from app.modules.people.application.ports import PortalTxScope


class ReflectionError(Exception):
    def __init__(self, message: str) -> None:
        super().__init__(message)
        self.message = message


class ReflectionNotFoundError(ReflectionError):
    """Not the caller's reflection, or a link to a class they do not lead."""


class ReflectionValidationError(ReflectionError):
    """The reflection breaks a rule (422)."""


class ReflectionConflictError(ReflectionError):
    """The reflection changed since it was opened (409)."""


class ReflectionForbiddenError(ReflectionError):
    def __init__(self, message: str = "An active teacher role is required.") -> None:
        super().__init__(message)


class ReflectionUnavailableError(ReflectionError):
    def __init__(self) -> None:
        super().__init__("Reflections are temporarily unavailable. Please try again shortly.")


class ReflectionRepositoryPort(Protocol):
    async def save(
        self,
        scope: PortalTxScope,
        draft: ReflectionDraft,
        reflection_id: uuid.UUID | None,
        expected_updated_at: datetime | None,
    ) -> uuid.UUID:
        """Create a reflection, or update the text of the caller's own reflection."""

    async def archive(self, scope: PortalTxScope, reflection_id: uuid.UUID) -> None:
        """Archive one of the caller's reflections."""

    async def list_mine(
        self,
        scope: PortalTxScope,
        class_id: uuid.UUID | None,
        enrolment_id: uuid.UUID | None,
        include_archived: bool,
    ) -> list[Reflection]:
        """The caller's own reflections, newest first."""

    async def sessions_to_reflect(self, scope: PortalTxScope, days: int) -> list[SessionToReflect]:
        """Recent held sessions in the caller's classes without a session reflection by them."""
