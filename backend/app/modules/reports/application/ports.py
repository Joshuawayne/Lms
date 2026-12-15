"""Repository contract and errors for learner reports (``lms_portal``)."""

from __future__ import annotations

import uuid
from datetime import date, datetime
from typing import Any, Literal, Protocol

from app.modules.people.application.ports import PortalTxScope
from app.modules.reports.domain.assembly import ReportAudience, ReportSection
from app.modules.reports.domain.entities import ClassReportRow, LearnerReport, ReportStatus


class ReportError(Exception):
    def __init__(self, message: str) -> None:
        super().__init__(message)
        self.message = message


class ReportNotFoundError(ReportError):
    """Not visible to this caller."""


class ReportValidationError(ReportError):
    """Breaks a report rule (422)."""


class ReportConflictError(ReportError):
    """Changed since opened, already in progress, or not in a reviewable state (409)."""


class ReportForbiddenError(ReportError):
    def __init__(
        self, message: str = "Lead-teacher or administrator authority is required."
    ) -> None:
        super().__init__(message)


class ReportUnavailableError(ReportError):
    def __init__(self) -> None:
        super().__init__("Reports are temporarily unavailable. Please try again shortly.")


class ReportRepositoryPort(Protocol):
    async def create(
        self,
        scope: PortalTxScope,
        enrolment_id: uuid.UUID,
        audience: ReportAudience,
        period_start: date,
        period_end: date,
        sections: tuple[ReportSection, ...],
        sources: dict[str, Any],
    ) -> uuid.UUID:
        """Create the next version of a report as a draft."""

    async def update(
        self,
        scope: PortalTxScope,
        report_id: uuid.UUID,
        expected_updated_at: datetime,
        sections: tuple[ReportSection, ...],
        sources: dict[str, Any] | None,
        period_start: date | None,
        period_end: date | None,
    ) -> None:
        """Save edited sections, or a refresh (with sources) of a draft or returned report."""

    async def submit(
        self, scope: PortalTxScope, report_id: uuid.UUID, expected_updated_at: datetime
    ) -> None:
        """Submit a draft or returned report for administrator review."""

    async def review(
        self,
        scope: PortalTxScope,
        report_id: uuid.UUID,
        decision: Literal["release", "return"],
        note: str | None,
    ) -> None:
        """Administrator: release a submitted report, or return it with a note."""

    async def get(self, scope: PortalTxScope, report_id: uuid.UUID) -> LearnerReport:
        """One report for its class's lead teacher or an administrator."""

    async def class_overview(
        self, scope: PortalTxScope, class_id: uuid.UUID
    ) -> list[ClassReportRow]:
        """Latest report per audience for each active learner in a class."""

    async def for_review(self, scope: PortalTxScope, status: ReportStatus) -> list[LearnerReport]:
        """Administrator: reports in a status (sections omitted)."""
