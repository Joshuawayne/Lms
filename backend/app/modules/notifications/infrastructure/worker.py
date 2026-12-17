"""Background email dispatcher.

Runs inside the API process: every few seconds it sends due emails from the outbox. Several API
processes can run it at once — rows are claimed with ``FOR UPDATE SKIP LOCKED``, and a row left
mid-send by a crashed process is picked up again when its lease expires.
"""

from __future__ import annotations

import asyncio
import contextlib
import logging

from app.modules.notifications.application.use_cases import (
    DispatchEmailsUseCase,
    NotificationUnavailableError,
)

logger = logging.getLogger("app.notifications.worker")


class EmailDispatchWorker:
    def __init__(self, use_case: DispatchEmailsUseCase, interval_seconds: float = 10.0) -> None:
        self._use_case = use_case
        self._interval = interval_seconds
        self._task: asyncio.Task[None] | None = None
        self._stopping = asyncio.Event()

    async def _loop(self) -> None:
        while not self._stopping.is_set():
            try:
                result = await self._use_case.execute()
                busy = result.sent + result.retried + result.failed > 0
            except NotificationUnavailableError:
                busy = False
                logger.warning("email outbox unavailable; will retry")
            except Exception:  # keep the loop alive whatever one batch does
                busy = False
                logger.exception("email dispatch batch failed")
            if busy:
                continue  # drain a backlog without waiting
            with contextlib.suppress(TimeoutError):
                await asyncio.wait_for(self._stopping.wait(), timeout=self._interval)

    def start(self) -> None:
        if self._task is None:
            self._stopping.clear()
            self._task = asyncio.create_task(self._loop(), name="email-dispatch")

    async def stop(self) -> None:
        self._stopping.set()
        if self._task is not None:
            with contextlib.suppress(asyncio.CancelledError):
                await self._task
            self._task = None
