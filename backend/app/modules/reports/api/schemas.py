"""Schemas for learner report endpoints (teacher and administrator)."""

from __future__ import annotations

import uuid
from datetime import date, datetime
from typing import Any, Literal

from pydantic import BaseModel, Field

from app.modules.reports.domain.entities import ClassReportRow, LearnerReport, ReportRef

AudienceValue = Literal["teacher", "parent"]
StatusValue = Literal["draft", "submitted", "returned", "released"]
SectionKeyValue = Literal[
    "attendance",
    "projects",
    "competencies",
    "values",
    "goals",
    "conversation_prompt",
    "teacher_comment",
]


class ReportSectionResponse(BaseModel):
    key: SectionKeyValue
    title: str
    body: str


class ReportSourcesResponse(BaseModel):
    attendance_sessions: int
    observations: int
    assessments: int


class LearnerReportResponse(BaseModel):
    id: uuid.UUID
    enrolment_id: uuid.UUID
    audience: AudienceValue
    period_start: date
    period_end: date
    version: int
    previous_report_id: uuid.UUID | None = None
    status: StatusValue
    editable: bool
    sections: list[ReportSectionResponse]
    sources: ReportSourcesResponse = Field(description="How many records the draft was built from")
    review_note: str | None = None
    created_at: datetime
    updated_at: datetime
    submitted_at: datetime | None = None
    reviewed_at: datetime | None = None
    released_at: datetime | None = None
    learner_name: str
    class_id: uuid.UUID
    class_name: str
    program_title: str
    created_by: str | None = None
    submitted_by: str | None = None

    @classmethod
    def from_domain(cls, r: LearnerReport) -> LearnerReportResponse:
        src: dict[str, Any] = r.sources
        return cls(
            id=r.id,
            enrolment_id=r.enrolment_id,
            audience=r.audience.value,
            period_start=r.period_start,
            period_end=r.period_end,
            version=r.version,
            previous_report_id=r.previous_report_id,
            status=r.status.value,
            editable=r.status.editable,
            sections=[
                ReportSectionResponse(key=s.key.value, title=s.title, body=s.body)
                for s in r.sections
            ],
            sources=ReportSourcesResponse(
                attendance_sessions=len(src.get("attendance_session_ids", [])),
                observations=len(src.get("observation_ids", [])),
                assessments=len(src.get("assessment_ids", [])),
            ),
            review_note=r.review_note,
            created_at=r.created_at,
            updated_at=r.updated_at,
            submitted_at=r.submitted_at,
            reviewed_at=r.reviewed_at,
            released_at=r.released_at,
            learner_name=r.learner_name,
            class_id=r.class_id,
            class_name=r.class_name,
            program_title=r.program_title,
            created_by=r.created_by,
            submitted_by=r.submitted_by,
        )


class ReportRefResponse(BaseModel):
    id: uuid.UUID
    status: StatusValue
    version: int

    @classmethod
    def maybe(cls, ref: ReportRef | None) -> ReportRefResponse | None:
        return None if ref is None else cls(id=ref.id, status=ref.status.value, version=ref.version)


class ClassReportRowResponse(BaseModel):
    enrolment_id: uuid.UUID
    learner_name: str
    enrolled_on: date
    teacher_report: ReportRefResponse | None = None
    parent_report: ReportRefResponse | None = None

    @classmethod
    def from_domain(cls, row: ClassReportRow) -> ClassReportRowResponse:
        return cls(
            enrolment_id=row.enrolment_id,
            learner_name=row.learner_name,
            enrolled_on=row.enrolled_on,
            teacher_report=ReportRefResponse.maybe(row.teacher_report),
            parent_report=ReportRefResponse.maybe(row.parent_report),
        )


class ClassReportOverviewResponse(BaseModel):
    items: list[ClassReportRowResponse]


class ReportSummaryResponse(BaseModel):
    id: uuid.UUID
    audience: AudienceValue
    status: StatusValue
    version: int
    learner_name: str
    class_name: str
    program_title: str
    period_start: date
    period_end: date
    submitted_at: datetime | None = None
    submitted_by: str | None = None
    released_at: datetime | None = None

    @classmethod
    def from_domain(cls, r: LearnerReport) -> ReportSummaryResponse:
        return cls(
            id=r.id,
            audience=r.audience.value,
            status=r.status.value,
            version=r.version,
            learner_name=r.learner_name,
            class_name=r.class_name,
            program_title=r.program_title,
            period_start=r.period_start,
            period_end=r.period_end,
            submitted_at=r.submitted_at,
            submitted_by=r.submitted_by,
            released_at=r.released_at,
        )


class ReportSummaryListResponse(BaseModel):
    items: list[ReportSummaryResponse]


class CreateReportRequest(BaseModel):
    audience: AudienceValue
    period_start: date | None = Field(default=None, description="Defaults to the enrolment date")
    period_end: date | None = Field(default=None, description="Defaults to today")


class RefreshReportRequest(BaseModel):
    expected_updated_at: datetime
    period_start: date | None = None
    period_end: date | None = None


class SectionEditRequest(BaseModel):
    key: SectionKeyValue
    body: str = Field(max_length=6000)


class SaveSectionsRequest(BaseModel):
    expected_updated_at: datetime
    sections: list[SectionEditRequest] = Field(min_length=1, max_length=10)


class SubmitReportRequest(BaseModel):
    expected_updated_at: datetime


class ReviewReportRequest(BaseModel):
    decision: Literal["release", "return"]
    note: str | None = Field(default=None, max_length=1000)
