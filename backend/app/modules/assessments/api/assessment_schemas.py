"""Response and request schemas for rubrics and project assessments (teacher portal)."""

from __future__ import annotations

import uuid
from datetime import date, datetime
from typing import Literal

from pydantic import BaseModel, Field

from app.modules.assessments.domain.projects import (
    LEVEL_LABELS,
    AssessmentSummary,
    ProjectAssessment,
    Rubric,
)

LevelValue = Literal["beginning", "developing", "achieving", "exceeding"]
StepStatusValue = Literal["open", "done", "dropped"]


class RubricLevelResponse(BaseModel):
    value: LevelValue
    label: str


RUBRIC_LEVELS = [RubricLevelResponse(value=k.value, label=v) for k, v in LEVEL_LABELS.items()]


class RubricCriterionResponse(BaseModel):
    id: uuid.UUID
    position: int
    label: str
    look_for: str


class RubricResponse(BaseModel):
    id: uuid.UUID
    family_id: uuid.UUID
    version: int
    is_latest: bool
    title: str
    description: str | None = None
    created_at: datetime
    criteria: list[RubricCriterionResponse]

    @classmethod
    def from_domain(cls, r: Rubric) -> RubricResponse:
        return cls(
            id=r.id,
            family_id=r.family_id,
            version=r.version,
            is_latest=r.is_latest,
            title=r.title,
            description=r.description,
            created_at=r.created_at,
            criteria=[
                RubricCriterionResponse(
                    id=c.id, position=c.position, label=c.label, look_for=c.look_for
                )
                for c in r.criteria
            ],
        )


class RubricListResponse(BaseModel):
    levels: list[RubricLevelResponse] = Field(
        description="Example scale; each criterion is judged on its own, never totalled"
    )
    items: list[RubricResponse]


class CriterionDraftRequest(BaseModel):
    label: str = Field(min_length=1, max_length=80)
    look_for: str = Field(min_length=1, max_length=300)


class PublishRubricRequest(BaseModel):
    title: str = Field(min_length=1, max_length=120)
    description: str | None = Field(default=None, max_length=500)
    criteria: list[CriterionDraftRequest] = Field(min_length=1, max_length=12)
    based_on_rubric_id: uuid.UUID | None = Field(
        default=None, description="Publish as the next version of this rubric's family"
    )


class CriterionResultResponse(BaseModel):
    criterion_id: uuid.UUID
    position: int
    label: str
    look_for: str
    level: LevelValue | None = Field(default=None, description="null means not assessed")
    comment: str | None = None


class ProjectAssessmentResponse(BaseModel):
    id: uuid.UUID
    enrolment_id: uuid.UUID
    learner_name: str
    class_id: uuid.UUID
    class_name: str
    session_id: uuid.UUID | None = None
    assessed_on: date
    project_title: str
    group_project: bool
    contribution: str | None = None
    overall_feedback: str | None = None
    evidence_note: str | None = None
    next_step: str | None = None
    next_step_status: StepStatusValue | None = None
    follow_up_note: str | None = None
    followed_up_at: datetime | None = None
    recorded_at: datetime
    recorded_by: str | None = None
    rubric_id: uuid.UUID
    rubric_title: str
    rubric_version: int
    rated: int
    criteria: list[CriterionResultResponse]

    @classmethod
    def from_domain(cls, a: ProjectAssessment) -> ProjectAssessmentResponse:
        return cls(
            id=a.id,
            enrolment_id=a.enrolment_id,
            learner_name=a.learner_name,
            class_id=a.class_id,
            class_name=a.class_name,
            session_id=a.session_id,
            assessed_on=a.assessed_on,
            project_title=a.project_title,
            group_project=a.group_project,
            contribution=a.contribution,
            overall_feedback=a.overall_feedback,
            evidence_note=a.evidence_note,
            next_step=a.next_step,
            next_step_status=a.next_step_status.value if a.next_step_status else None,
            follow_up_note=a.follow_up_note,
            followed_up_at=a.followed_up_at,
            recorded_at=a.recorded_at,
            recorded_by=a.recorded_by,
            rubric_id=a.rubric_id,
            rubric_title=a.rubric_title,
            rubric_version=a.rubric_version,
            rated=a.rated,
            criteria=[
                CriterionResultResponse(
                    criterion_id=c.criterion_id,
                    position=c.position,
                    label=c.label,
                    look_for=c.look_for,
                    level=c.level.value if c.level else None,
                    comment=c.comment,
                )
                for c in a.criteria
            ],
        )


class AssessmentSummaryResponse(BaseModel):
    id: uuid.UUID
    enrolment_id: uuid.UUID
    learner_name: str
    class_id: uuid.UUID
    class_name: str
    project_title: str
    assessed_on: date
    rubric_title: str
    rubric_version: int
    rated: int
    criteria: int
    next_step_status: StepStatusValue | None = None

    @classmethod
    def from_domain(cls, s: AssessmentSummary) -> AssessmentSummaryResponse:
        return cls(
            id=s.id,
            enrolment_id=s.enrolment_id,
            learner_name=s.learner_name,
            class_id=s.class_id,
            class_name=s.class_name,
            project_title=s.project_title,
            assessed_on=s.assessed_on,
            rubric_title=s.rubric_title,
            rubric_version=s.rubric_version,
            rated=s.rated,
            criteria=s.criteria,
            next_step_status=s.next_step_status.value if s.next_step_status else None,
        )


class AssessmentSummaryListResponse(BaseModel):
    items: list[AssessmentSummaryResponse]


class RatingRequest(BaseModel):
    criterion_id: uuid.UUID
    level: LevelValue
    comment: str | None = Field(default=None, max_length=300)


class RecordAssessmentRequest(BaseModel):
    rubric_id: uuid.UUID
    session_id: uuid.UUID | None = None
    project_title: str = Field(min_length=1, max_length=120)
    ratings: list[RatingRequest] = Field(
        min_length=1, max_length=12, description="Criteria left out were not assessed"
    )
    group_project: bool = False
    contribution: str | None = Field(default=None, max_length=500)
    overall_feedback: str | None = Field(default=None, max_length=1000)
    evidence_note: str | None = Field(default=None, max_length=500)
    next_step: str | None = Field(default=None, max_length=300)
