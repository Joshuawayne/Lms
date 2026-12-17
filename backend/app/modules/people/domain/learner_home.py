"""What a learner sees on their home page (pure data)."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime, time


@dataclass(frozen=True, slots=True)
class LearnerClass:
    class_id: str
    class_name: str
    program_title: str
    teacher_name: str | None


@dataclass(frozen=True, slots=True)
class LearnerSession:
    session_id: str
    class_name: str
    on: date
    starts_at: time | None
    ends_at: time | None
    topic: str | None
    live_url: str | None
    live_status: str | None


@dataclass(frozen=True, slots=True)
class LearnerFeedback:
    submission_id: str
    assignment_title: str
    status: str
    feedback: str | None
    next_step: str | None
    reviewed_at: datetime | None


@dataclass(frozen=True, slots=True)
class LearnerHome:
    learner_id: str
    first_name: str
    age_years: int | None
    classes: tuple[LearnerClass, ...]
    upcoming_sessions: tuple[LearnerSession, ...]
    recent_feedback: tuple[LearnerFeedback, ...]

    @property
    def greeting(self) -> str:
        if self.recent_feedback:
            latest = self.recent_feedback[0]
            if latest.status == "revision_requested":
                return (
                    f"Welcome back, {self.first_name}. Your teacher left ideas to make "
                    f"“{latest.assignment_title}” even better."
                )
            return (
                f"Welcome back, {self.first_name}. Your teacher reviewed "
                f"“{latest.assignment_title}”."
            )
        if self.upcoming_sessions:
            return f"Hi {self.first_name}! Your next class is coming up."
        return f"Hi {self.first_name}! Ready to build something today?"
