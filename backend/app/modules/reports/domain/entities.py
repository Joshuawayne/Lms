"""Learner report entities: a versioned, reviewed document with the evidence it was built from."""

from __future__ import annotations

import uuid
from dataclasses import dataclass
from datetime import date, datetime
from enum import StrEnum
from typing import Any

from app.modules.reports.domain.assembly import ReportAudience, ReportSection


class ReportStatus(StrEnum):
    DRAFT = "draft"
    SUBMITTED = "submitted"
    RETURNED = "returned"
    RELEASED = "released"

    @property
    def editable(self) -> bool:
        return self in (ReportStatus.DRAFT, ReportStatus.RETURNED)


@dataclass(frozen=True, slots=True)
class LearnerReport:
    id: uuid.UUID
    enrolment_id: uuid.UUID
    audience: ReportAudience
    period_start: date
    period_end: date
    version: int
    previous_report_id: uuid.UUID | None
    status: ReportStatus
    sections: tuple[ReportSection, ...]
    sources: dict[str, Any]
    review_note: str | None
    created_at: datetime
    updated_at: datetime
    submitted_at: datetime | None
    reviewed_at: datetime | None
    released_at: datetime | None
    learner_name: str
    class_id: uuid.UUID
    class_name: str
    program_title: str
    created_by: str | None
    submitted_by: str | None


@dataclass(frozen=True, slots=True)
class ReportRef:
    id: uuid.UUID
    status: ReportStatus
    version: int


@dataclass(frozen=True, slots=True)
class ClassReportRow:
    enrolment_id: uuid.UUID
    learner_name: str
    enrolled_on: date
    teacher_report: ReportRef | None
    parent_report: ReportRef | None
