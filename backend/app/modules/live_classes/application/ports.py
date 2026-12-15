"""Repository contract and errors for live class rooms (``lms_portal``)."""

from __future__ import annotations

import uuid
from datetime import date
from typing import Protocol

from app.modules.live_classes.domain.rooms import LiveClassSession, RoomDraft
from app.modules.people.application.ports import PortalTxScope


class LiveClassError(Exception):
    def __init__(self, message: str) -> None:
        super().__init__(message)
        self.message = message


class LiveClassNotFoundError(LiveClassError):
    pass


class LiveClassValidationError(LiveClassError):
    pass


class LiveClassConflictError(LiveClassError):
    pass


class LiveClassForbiddenError(LiveClassError):
    def __init__(
        self, message: str = "Lead-teacher or administrator authority is required."
    ) -> None:
        super().__init__(message)


class LiveClassUnavailableError(LiveClassError):
    def __init__(self) -> None:
        super().__init__("Live classes are temporarily unavailable. Please try again shortly.")


class LiveClassRepositoryPort(Protocol):
    async def sessions(
        self, scope: PortalTxScope, start: date, end: date
    ) -> list[LiveClassSession]: ...

    async def session(self, scope: PortalTxScope, session_id: uuid.UUID) -> LiveClassSession: ...

    async def set_room(
        self, scope: PortalTxScope, session_id: uuid.UUID, draft: RoomDraft
    ) -> None: ...

    async def open_room(self, scope: PortalTxScope, session_id: uuid.UUID) -> None: ...

    async def end_room(
        self, scope: PortalTxScope, session_id: uuid.UUID, recording_url: str | None
    ) -> None: ...
