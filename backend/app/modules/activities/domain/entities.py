"""Activities: a private draft that is edited, and immutable published versions."""

from __future__ import annotations

import uuid
from dataclasses import dataclass
from datetime import datetime

from app.modules.activities.domain.blocks import (
    ActivityCategory,
    Block,
    BlockValidationError,
    validate_blocks,
)

TITLE_MIN, TITLE_MAX = 3, 120
SUMMARY_MAX = 500


@dataclass(frozen=True, slots=True)
class ActivityContent:
    title: str
    summary: str | None
    category: ActivityCategory
    blocks: tuple[Block, ...]

    @classmethod
    def parse(
        cls,
        title: str,
        summary: str | None,
        category: str,
        blocks: object,
        *,
        publishing: bool = False,
    ) -> ActivityContent:
        clean_title = (title or "").strip()
        if not TITLE_MIN <= len(clean_title) <= TITLE_MAX:
            raise BlockValidationError(f"The title must be {TITLE_MIN}–{TITLE_MAX} characters.")
        clean_summary = (summary or "").strip() or None
        if clean_summary is not None and len(clean_summary) > SUMMARY_MAX:
            raise BlockValidationError(f"The summary must be at most {SUMMARY_MAX} characters.")
        try:
            clean_category = ActivityCategory(category)
        except ValueError as err:
            raise BlockValidationError(f"Unknown activity category '{category}'.") from err
        return cls(
            clean_title,
            clean_summary,
            clean_category,
            validate_blocks(blocks, allow_empty=not publishing),
        )


@dataclass(frozen=True, slots=True)
class ActivityVersion:
    id: uuid.UUID
    version: int
    content: ActivityContent
    published_at: datetime


@dataclass(frozen=True, slots=True)
class ActivityDraft:
    content: ActivityContent
    updated_at: datetime


@dataclass(frozen=True, slots=True)
class ActivityDetail:
    id: uuid.UUID
    is_template: bool
    can_edit: bool
    based_on_version_id: uuid.UUID | None
    draft: ActivityDraft | None
    versions: tuple[ActivityVersion, ...]  # newest first


@dataclass(frozen=True, slots=True)
class LibraryItem:
    activity_id: uuid.UUID
    title: str
    summary: str | None
    category: ActivityCategory
    is_template: bool
    is_mine: bool
    owner_name: str
    latest_version_id: uuid.UUID | None
    latest_version: int | None
    published_at: datetime | None
    has_unpublished_changes: bool
    block_count: int
    draft_updated_at: datetime
