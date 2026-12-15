"""Unit tests for live class room rules."""

from __future__ import annotations

from datetime import date

import pytest

from app.modules.live_classes.domain.rooms import (
    LiveRoomInputError,
    RoomDraft,
    RoomProvider,
    clean_https,
    default_window,
    validate_window,
)


def test_meeting_links_must_be_https() -> None:
    ok = RoomDraft(RoomProvider.EXTERNAL_LINK, " https://meet.example/abc ", "  ").validated(False)
    assert ok.join_url == "https://meet.example/abc" and ok.notes is None
    for bad in ("http://meet.example/abc", "javascript:alert(1)", "", "meet.example"):
        with pytest.raises(LiveRoomInputError):
            RoomDraft(RoomProvider.EXTERNAL_LINK, bad, None).validated(False)


def test_bigbluebutton_is_refused_until_configured() -> None:
    draft = RoomDraft(RoomProvider.BIGBLUEBUTTON, "https://bbb.example/room", None)
    with pytest.raises(LiveRoomInputError, match="not configured"):
        draft.validated(False)
    assert draft.validated(True).provider is RoomProvider.BIGBLUEBUTTON


def test_recording_link_is_optional_but_https() -> None:
    assert clean_https(" ", "Recording", required=False) is None
    with pytest.raises(LiveRoomInputError, match="https"):
        clean_https("ftp://x/y", "Recording", required=False)


def test_window() -> None:
    assert default_window(date(2026, 12, 15)) == (date(2026, 12, 8), date(2027, 1, 12))
    validate_window(date(2026, 12, 1), date(2027, 3, 3))
    with pytest.raises(LiveRoomInputError, match="at most"):
        validate_window(date(2026, 1, 1), date(2026, 12, 1))
    with pytest.raises(LiveRoomInputError, match="on or before"):
        validate_window(date(2026, 12, 2), date(2026, 12, 1))
