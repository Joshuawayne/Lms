"""Use cases for learner reports: assemble, edit, refresh, submit, review."""

from __future__ import annotations

import uuid
from datetime import date, datetime
from typing import Literal

from app.modules.assessments.application.ports import ObservationRepositoryPort
from app.modules.people.application.ports import PortalTxScope
from app.modules.reports.application.ports import (
    ReportConflictError,
    ReportRepositoryPort,
    ReportValidationError,
)
from app.modules.reports.domain.assembly import (
    ReportAudience,
    ReportInputError,
    SectionKey,
    assemble_report,
    teacher_comment_ready,
    validate_period,
    validate_sections,
)
from app.modules.reports.domain.entities import ClassReportRow, LearnerReport, ReportStatus


def _validation(err: ReportInputError) -> ReportValidationError:
    return ReportValidationError(str(err))


class CreateReportDraftUseCase:
    """Assemble a new draft from the learner's records and save it as the next version."""

    def __init__(self, reports: ReportRepositoryPort, evidence: ObservationRepositoryPort) -> None:
        self._reports = reports
        self._evidence = evidence

    async def execute(
        self,
        scope: PortalTxScope,
        enrolment_id: uuid.UUID,
        audience: ReportAudience,
        period_start: date | None,
        period_end: date | None,
        today: date,
    ) -> LearnerReport:
        growth = await self._evidence.learner_growth(scope, enrolment_id)
        start = period_start or growth.enrolled_on
        end = period_end or today
        try:
            validate_period(start, end, today)
        except ReportInputError as err:
            raise _validation(err) from err
        assembled = assemble_report(growth, audience, start, end)
        report_id = await self._reports.create(
            scope,
            enrolment_id,
            audience,
            start,
            end,
            assembled.sections,
            assembled.sources.as_json(),
        )
        return await self._reports.get(scope, report_id)


class RefreshReportDraftUseCase:
    """Re-assemble a draft from current records, keeping the teacher's own comment."""

    def __init__(self, reports: ReportRepositoryPort, evidence: ObservationRepositoryPort) -> None:
        self._reports = reports
        self._evidence = evidence

    async def execute(
        self,
        scope: PortalTxScope,
        report_id: uuid.UUID,
        expected_updated_at: datetime,
        period_start: date | None,
        period_end: date | None,
        today: date,
    ) -> LearnerReport:
        report = await self._reports.get(scope, report_id)
        if not report.status.editable:
            raise ReportConflictError("Only a draft or returned report can be refreshed.")
        start = period_start or report.period_start
        end = period_end or report.period_end
        try:
            validate_period(start, end, today)
        except ReportInputError as err:
            raise _validation(err) from err
        growth = await self._evidence.learner_growth(scope, report.enrolment_id)
        comment = next((s.body for s in report.sections if s.key is SectionKey.TEACHER_COMMENT), "")
        assembled = assemble_report(growth, report.audience, start, end, comment)
        await self._reports.update(
            scope,
            report_id,
            expected_updated_at,
            assembled.sections,
            assembled.sources.as_json(),
            start,
            end,
        )
        return await self._reports.get(scope, report_id)


class SaveReportSectionsUseCase:
    def __init__(self, reports: ReportRepositoryPort) -> None:
        self._reports = reports

    async def execute(
        self,
        scope: PortalTxScope,
        report_id: uuid.UUID,
        expected_updated_at: datetime,
        sections: list[tuple[str, str]],
    ) -> LearnerReport:
        report = await self._reports.get(scope, report_id)
        try:
            clean = validate_sections(sections, report.audience)
        except ReportInputError as err:
            raise _validation(err) from err
        await self._reports.update(scope, report_id, expected_updated_at, clean, None, None, None)
        return await self._reports.get(scope, report_id)


class SubmitReportUseCase:
    def __init__(self, reports: ReportRepositoryPort) -> None:
        self._reports = reports

    async def execute(
        self, scope: PortalTxScope, report_id: uuid.UUID, expected_updated_at: datetime
    ) -> LearnerReport:
        report = await self._reports.get(scope, report_id)
        if report.status.editable and not teacher_comment_ready(report.sections):
            raise ReportValidationError(
                "Write your own comment (at least a sentence) before submitting."
            )
        await self._reports.submit(scope, report_id, expected_updated_at)
        return await self._reports.get(scope, report_id)


class ReviewReportUseCase:
    def __init__(self, reports: ReportRepositoryPort) -> None:
        self._reports = reports

    async def execute(
        self,
        scope: PortalTxScope,
        report_id: uuid.UUID,
        decision: Literal["release", "return"],
        note: str | None,
    ) -> LearnerReport:
        clean = (note or "").strip() or None
        if decision == "return" and (clean is None or len(clean) < 5):
            raise ReportValidationError("Say what to change when returning a report.")
        if clean is not None and len(clean) > 1000:
            raise ReportValidationError("The note must be at most 1000 characters.")
        await self._reports.review(scope, report_id, decision, clean)
        return await self._reports.get(scope, report_id)


class GetReportUseCase:
    def __init__(self, reports: ReportRepositoryPort) -> None:
        self._reports = reports

    async def execute(self, scope: PortalTxScope, report_id: uuid.UUID) -> LearnerReport:
        return await self._reports.get(scope, report_id)


class ClassReportOverviewUseCase:
    def __init__(self, reports: ReportRepositoryPort) -> None:
        self._reports = reports

    async def execute(self, scope: PortalTxScope, class_id: uuid.UUID) -> list[ClassReportRow]:
        return await self._reports.class_overview(scope, class_id)


class ListReportsForReviewUseCase:
    def __init__(self, reports: ReportRepositoryPort) -> None:
        self._reports = reports

    async def execute(self, scope: PortalTxScope, status: ReportStatus) -> list[LearnerReport]:
        return await self._reports.for_review(scope, status)
