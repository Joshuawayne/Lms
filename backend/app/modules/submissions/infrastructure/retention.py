"""Daily deletion of learning events older than 12 months (the agreed retention period)."""

from __future__ import annotations

import asyncio
import contextlib
import logging

import psycopg

from app.infrastructure.database.connection import AsyncConnectionFactory

logger = logging.getLogger("app.learning_events.retention")


async def purge_learning_events(factory: AsyncConnectionFactory) -> int:
    async with factory() as conn, conn.transaction(), conn.cursor() as cur:
        await cur.execute("SELECT lms.purge_learning_events()")
        row = await cur.fetchone()
        return int(row[0]) if row else 0


class LearningEventRetention:
    def __init__(self, factory: AsyncConnectionFactory, interval_seconds: float = 86_400) -> None:
        self._factory = factory
        self._interval = interval_seconds
        self._task: asyncio.Task[None] | None = None
        self._stopping = asyncio.Event()

    async def _loop(self) -> None:
        while not self._stopping.is_set():
            try:
                removed = await purge_learning_events(self._factory)
                if removed:
                    logger.info("deleted %s learning events older than 12 months", removed)
            except (psycopg.Error, OSError):
                logger.warning("learning event retention run failed; will retry")
            with contextlib.suppress(TimeoutError):
                await asyncio.wait_for(self._stopping.wait(), timeout=self._interval)

    def start(self) -> None:
        if self._task is None:
            self._stopping.clear()
            self._task = asyncio.create_task(self._loop(), name="learning-event-retention")

    async def stop(self) -> None:
        self._stopping.set()
        if self._task is not None:
            with contextlib.suppress(asyncio.CancelledError):
                await self._task
            self._task = None
