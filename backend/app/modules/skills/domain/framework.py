"""Rules for program skill frameworks that do not need the database.

Skills sit in five fixed areas. A change is an add, an edit, a merge or a retire; the database
checks the same rules again, so these give fast, friendly feedback and keep the API honest.
"""

from __future__ import annotations

import re
import uuid
from dataclasses import dataclass
from enum import StrEnum
from typing import Any


class SkillArea(StrEnum):
    TECHNICAL = "technical"
    CREATIVE = "creative"
    COMMUNICATION = "communication"
    BUSINESS = "business"
    TEAMWORK = "teamwork"


AREA_LABELS: dict[SkillArea, str] = {
    SkillArea.TECHNICAL: "Technical",
    SkillArea.CREATIVE: "Creative",
    SkillArea.COMMUNICATION: "Communication",
    SkillArea.BUSINESS: "Business",
    SkillArea.TEAMWORK: "Teamwork",
}


class ChangeKind(StrEnum):
    ADD = "add"
    EDIT = "edit"
    MERGE = "merge"
    RETIRE = "retire"


class SkillRuleError(ValueError):
    def __init__(self, message: str) -> None:
        super().__init__(message)
        self.message = message


BLOCK_ID = re.compile(r"^[A-Za-z0-9_-]{1,40}$")
MAX_TAGS_PER_PART = 8


@dataclass(frozen=True)
class ChangeRequest:
    kind: ChangeKind
    skill_id: uuid.UUID | None = None
    name: str | None = None
    area: SkillArea | None = None
    description: str | None = None
    builds_on_skill_id: uuid.UUID | None = None
    clear_builds_on: bool = False
    into_skill_id: uuid.UUID | None = None
    reason: str | None = None

    def payload(self) -> dict[str, Any]:
        """The JSON payload stored with the change, after checking the request makes sense."""
        reason = (self.reason or "").strip()
        if len(reason) > 500:
            raise SkillRuleError("Keep the reason under 500 characters.")
        if (self.kind is ChangeKind.ADD) == (self.skill_id is not None):
            raise SkillRuleError("Name the skill to change (but not for a new skill).")

        if self.kind is ChangeKind.MERGE:
            if self.into_skill_id is None or self.into_skill_id == self.skill_id:
                raise SkillRuleError("Choose another skill to merge into.")
            return {"into_skill_id": str(self.into_skill_id)}
        if self.kind is ChangeKind.RETIRE:
            return {}

        out: dict[str, Any] = {}
        if self.name is not None:
            name = " ".join(self.name.split())
            if not 2 <= len(name) <= 80:
                raise SkillRuleError("A skill name needs 2 to 80 characters.")
            out["name"] = name
        if self.area is not None:
            out["area"] = self.area.value
        if self.description is not None:
            desc = self.description.strip()
            if len(desc) > 500:
                raise SkillRuleError("Keep the description under 500 characters.")
            out["description"] = desc or None
        if self.builds_on_skill_id is not None:
            if self.builds_on_skill_id == self.skill_id:
                raise SkillRuleError("A skill cannot build on itself.")
            out["builds_on_skill_id"] = str(self.builds_on_skill_id)
        elif self.clear_builds_on:
            out["builds_on_skill_id"] = None

        if self.kind is ChangeKind.ADD and ("name" not in out or "area" not in out):
            raise SkillRuleError("A new skill needs a name and an area.")
        if self.kind is ChangeKind.EDIT and not out:
            raise SkillRuleError("Nothing to change.")
        return out


def check_tag_request(block_id: str, skill_ids: list[uuid.UUID]) -> list[uuid.UUID]:
    """Validate one tag replacement; returns the skill ids without duplicates, in order."""
    if block_id and not BLOCK_ID.match(block_id):
        raise SkillRuleError("That part of the activity does not exist.")
    unique = list(dict.fromkeys(skill_ids))
    if len(unique) > MAX_TAGS_PER_PART:
        raise SkillRuleError(f"Tag at most {MAX_TAGS_PER_PART} skills on one part of an activity.")
    return unique
