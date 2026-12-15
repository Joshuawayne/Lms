"""Use cases for live class rooms."""

from __future__ import annotations

import uuid
from datetime import date

from app.modules.live_classes.application.ports import (
    LiveClassRepositoryPort,
    LiveClassValidationError,
)
from app.modules.live_classes.domain.rooms import (
    LiveClassSession,
    LiveRoomInputError,
    RoomDraft,
    clean_https,
    default_window,
    validate_window,
)
from app.modules.people.application.ports import PortalTxScope


class ListLiveClassesUseCase:
    def __init__(self, repo: LiveClassRepositoryPort) -> None:
        self._repo = repo

    async def execute(
        self, scope: PortalTxScope, today: date, start: date | None, end: date | None
    ) -> list[LiveClassSession]:
        default_start, default_end = default_window(today)
        start, end = start or default_start, end or default_end
        try:
            validate_window(start, end)
        except LiveRoomInputError as err:
            raise LiveClassValidationError(str(err)) from err
        return await self._repo.sessions(scope, start, end)


async def _reload(
    repo: LiveClassRepositoryPort, scope: PortalTxScope, session_id: uuid.UUID
) -> LiveClassSession:
    return await repo.session(scope, session_id)


class SetRoomUseCase:
    def __init__(self, repo: LiveClassRepositoryPort, bbb_configured: bool = False) -> None:
        self._repo = repo
        self._bbb = bbb_configured

    async def execute(
        self, scope: PortalTxScope, session_id: uuid.UUID, draft: RoomDraft, today: date
    ) -> LiveClassSession:
        try:
            clean = draft.validated(self._bbb)
        except LiveRoomInputError as err:
            raise LiveClassValidationError(str(err)) from err
        await self._repo.set_room(scope, session_id, clean)
        return await _reload(self._repo, scope, session_id)


class OpenRoomUseCase:
    def __init__(self, repo: LiveClassRepositoryPort) -> None:
        self._repo = repo

    async def execute(
        self, scope: PortalTxScope, session_id: uuid.UUID, today: date
    ) -> LiveClassSession:
        await self._repo.open_room(scope, session_id)
        return await _reload(self._repo, scope, session_id)


class EndRoomUseCase:
    def __init__(self, repo: LiveClassRepositoryPort) -> None:
        self._repo = repo

    async def execute(
        self, scope: PortalTxScope, session_id: uuid.UUID, recording_url: str | None, today: date
    ) -> LiveClassSession:
        try:
            recording = clean_https(recording_url, "The recording link", required=False)
        except LiveRoomInputError as err:
            raise LiveClassValidationError(str(err)) from err
        await self._repo.end_room(scope, session_id, recording)
        return await _reload(self._repo, scope, session_id)
