"""The observation framework: the seven KICD core competencies and the eight values.

The "look for" lines are Jjenga Code's own examples of observable behaviour (plan.md, "Values
observations" and "Competencies"). They are prompts for the teacher, not official KICD scoring
descriptors, and nothing in the system turns them into a score.
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum


class ObservationDomain(StrEnum):
    COMPETENCY = "competency"
    VALUE = "value"
    PROCESS = "process"


@dataclass(frozen=True, slots=True)
class FocusArea:
    domain: ObservationDomain
    code: str
    label: str
    look_for: str

    @property
    def key(self) -> str:
        return f"{self.domain.value}:{self.code}"


COMPETENCIES: tuple[FocusArea, ...] = (
    FocusArea(
        ObservationDomain.COMPETENCY,
        "communication_collaboration",
        "Communication and collaboration",
        "Explains how their code or circuit works; listens and builds on a partner's idea.",
    ),
    FocusArea(
        ObservationDomain.COMPETENCY,
        "self_efficacy",
        "Self-efficacy",
        "Tries again after an error; says what they can now do that they could not before.",
    ),
    FocusArea(
        ObservationDomain.COMPETENCY,
        "critical_thinking_problem_solving",
        "Critical thinking and problem solving",
        "Finds where a bug is, tests one change at a time and explains the decision.",
    ),
    FocusArea(
        ObservationDomain.COMPETENCY,
        "creativity_imagination",
        "Creativity and imagination",
        "Adds an original, useful feature or chooses their own theme for the project.",
    ),
    FocusArea(
        ObservationDomain.COMPETENCY,
        "citizenship",
        "Citizenship",
        "Connects a project to a need in their school, family or community.",
    ),
    FocusArea(
        ObservationDomain.COMPETENCY,
        "digital_literacy",
        "Digital literacy",
        "Uses tools, files and devices purposefully and safely; saves and names work.",
    ),
    FocusArea(
        ObservationDomain.COMPETENCY,
        "learning_to_learn",
        "Learning to learn",
        "Uses an example, hint or documentation to get unstuck; reflects on what worked.",
    ),
)

VALUES: tuple[FocusArea, ...] = (
    FocusArea(
        ObservationDomain.VALUE,
        "love",
        "Love",
        "Shows care and consideration toward another learner.",
    ),
    FocusArea(
        ObservationDomain.VALUE,
        "responsibility",
        "Responsibility",
        "Handles equipment carefully and completes an assigned task.",
    ),
    FocusArea(
        ObservationDomain.VALUE,
        "respect",
        "Respect",
        "Listens and considers a different idea.",
    ),
    FocusArea(
        ObservationDomain.VALUE,
        "unity",
        "Unity",
        "Works cooperatively toward a shared goal.",
    ),
    FocusArea(
        ObservationDomain.VALUE,
        "peace",
        "Peace",
        "Helps resolve a disagreement constructively.",
    ),
    FocusArea(
        ObservationDomain.VALUE,
        "patriotism",
        "Patriotism",
        "Explores how technology could help a Kenyan community.",
    ),
    FocusArea(
        ObservationDomain.VALUE,
        "social_justice",
        "Social justice",
        "Supports fair and inclusive participation.",
    ),
    FocusArea(
        ObservationDomain.VALUE,
        "integrity",
        "Integrity",
        "Describes their work honestly and credits others.",
    ),
)

PROCESS_GENERAL = FocusArea(
    ObservationDomain.PROCESS,
    "general",
    "How they worked",
    "Iteration, persistence, curiosity, asking for help, or a change since last time.",
)

FOCUS_AREAS: tuple[FocusArea, ...] = (*COMPETENCIES, *VALUES, PROCESS_GENERAL)
_BY_KEY: dict[str, FocusArea] = {area.key: area for area in FOCUS_AREAS}


def find_focus(domain: ObservationDomain | str, code: str) -> FocusArea | None:
    """Return the focus area for a domain and code, or None if not in the framework."""
    try:
        domain_value = ObservationDomain(domain)
    except ValueError:
        return None
    return _BY_KEY.get(f"{domain_value.value}:{code}")
