"""Live class rooms for scheduled sessions.

A room is the online meeting for one class session. Until a BigBlueButton server is configured,
the teacher pastes a meeting link (Meet, Zoom, a BBB room). The register remains the record of
attendance: joining a room records nothing about a learner.
"""

from __future__ import annotations

import re
import uuid
from dataclasses import dataclass
from datetime import date, datetime, time, timedelta
from enum import StrEnum

HTTPS = re.compile(r"^https://[^\s]{3,490}$", re.IGNORECASE)
NOTES_MAX = 500
MAX_RANGE_DAYS = 92


class LiveRoomInputError(ValueError):
    pass


class RoomProvider(StrEnum):
    EXTERNAL_LINK = "external_link"
    BIGBLUEBUTTON = "bigbluebutton"


class RoomStatus(StrEnum):
    READY = "ready"
    OPEN = "open"
    ENDED = "ended"


def clean_https(value: str | None, label: str, *, required: bool) -> str | None:
    text = (value or "").strip()
    if not text:
        if required:
            raise LiveRoomInputError(f"{label} is required.")
        return None
    if not HTTPS.match(text):
        raise LiveRoomInputError(f"{label} must be a secure link starting with https://.")
    return text


@dataclass(frozen=True, slots=True)
class RoomDraft:
    provider: RoomProvider
    join_url: str
    notes: str | None

    def validated(self, bbb_configured: bool) -> RoomDraft:
        if self.provider is RoomProvider.BIGBLUEBUTTON and not bbb_configured:
            raise LiveRoomInputError(
                "BigBlueButton is not configured yet — paste the meeting link instead."
            )
        url = clean_https(self.join_url, "The meeting link", required=True)
        assert url is not None
        notes = (self.notes or "").strip() or None
        if notes is not None and len(notes) > NOTES_MAX:
            raise LiveRoomInputError(f"Notes must be at most {NOTES_MAX} characters.")
        return RoomDraft(self.provider, url, notes)


@dataclass(frozen=True, slots=True)
class LiveRoom:
    id: uuid.UUID
    provider: RoomProvider
    join_url: str
    notes: str | None
    status: RoomStatus
    opened_at: datetime | None
    ended_at: datetime | None
    recording_url: str | None


@dataclass(frozen=True, slots=True)
class LiveClassSession:
    session_id: uuid.UUID
    class_id: uuid.UUID
    class_name: str
    scheduled_on: date
    starts_at: time | None
    ends_at: time | None
    topic: str | None
    session_status: str
    room: LiveRoom | None


def default_window(today: date) -> tuple[date, date]:
    """Recent week (to add recordings) through the next four weeks."""
    return today - timedelta(days=7), today + timedelta(days=28)


def validate_window(start: date, end: date) -> None:
    if start > end:
        raise LiveRoomInputError("The start date must be on or before the end date.")
    if (end - start).days > MAX_RANGE_DAYS:
        raise LiveRoomInputError(f"Choose at most {MAX_RANGE_DAYS} days.")
