"""Summaries for the administrator's program meeting view, computed from the database view."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any


@dataclass(frozen=True)
class ClassGap:
    class_id: str
    name: str
    covered: int
    missing: list[str]


def skills_without_activities(skills: list[dict[str, Any]]) -> list[str]:
    """Names of active skills that no activity is tagged with yet."""
    return [s["name"] for s in skills if not s.get("activity_count")]


def class_gaps(skills: list[dict[str, Any]], classes: list[dict[str, Any]]) -> list[ClassGap]:
    """For each class: how many skills its assigned work covers, and which it does not yet."""
    names = {str(s["skill_id"]): s["name"] for s in skills}
    out: list[ClassGap] = []
    for c in classes:
        covered = {
            str(x["skill_id"]) for x in c.get("covered") or [] if str(x["skill_id"]) in names
        }
        missing = [names[k] for k in names if k not in covered]
        out.append(ClassGap(str(c["class_id"]), str(c["name"]), len(covered), missing))
    return out


def agenda(view: dict[str, Any]) -> list[str]:
    """Plain talking points for the meeting, most useful first. Counts only, never names."""
    points: list[str] = []
    pending = len(view.get("pending") or [])
    if pending:
        points.append(f"Decide {pending} proposed skill change{'s' if pending != 1 else ''}.")
    stuck = view.get("stuck") or []
    if stuck:
        top = stuck[0]
        n = int(top["learners"])
        points.append(
            f"{n} learner{'s are' if n != 1 else ' is'} stuck on {top['name']}: "
            "what could help them?"
        )
    empty = skills_without_activities(view.get("skills") or [])
    if empty:
        listed = ", ".join(empty[:3]) + (" and more" if len(empty) > 3 else "")
        points.append(f"No activities yet for {listed}.")
    untagged = sum(
        1
        for t in view.get("new_content") or []
        for a in t.get("activities") or []
        if not a["tagged"]
    )
    if untagged:
        points.append(
            f"Tag {untagged} new activit{'ies' if untagged != 1 else 'y'} "
            "with the skills they build."
        )
    if not view.get("skills"):
        points.append("Start the framework: agree the first skills in each area.")
    return points
