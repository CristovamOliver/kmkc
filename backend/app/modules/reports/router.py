from datetime import date
from uuid import UUID

from fastapi import APIRouter, Depends, Query, status
from fastapi.responses import FileResponse
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db_session
from app.core.dependencies import get_current_user, require_permission
from app.modules.reports.schemas import (
    FiscalReportOut,
    ReportGenerateIn,
    ReportsSummaryOut,
)
from app.modules.reports.service import ReportService
from app.modules.users.models import User

router = APIRouter(prefix="/reports", tags=["Relatórios"])


@router.get("/summary", response_model=ReportsSummaryOut)
async def get_reports_summary(
    competence_month: date | None = Query(default=None),
    period_preset: str | None = Query(default=None, pattern="^(LAST_7_DAYS|LAST_14_DAYS)$"),
    all_periods: bool = Query(default=False),
    status_filter: str = Query(default="ALL", alias="status", pattern="^(ALL|PAID|PENDING)$"),
    _: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db_session),
) -> ReportsSummaryOut:
    """Return consolidated monetary KPIs for a month, quick preset, or all periods."""
    return await ReportService(session).get_summary(
        competence_month=competence_month,
        period_preset=period_preset,
        all_periods=all_periods,
        status_filter=status_filter,
    )


@router.post("/export", response_model=FiscalReportOut, status_code=status.HTTP_202_ACCEPTED)
async def enqueue_report(
    payload: ReportGenerateIn,
    current_user: User = Depends(require_permission("invoices:export")),
    session: AsyncSession = Depends(get_db_session),
) -> FiscalReportOut:
    """Enqueue an Excel, PDF, or ZIP fiscal report for background worker processing."""
    return await ReportService(session).enqueue_report(actor=current_user, payload=payload)


@router.get("/{report_id}", response_model=FiscalReportOut)
async def get_report_status(
    report_id: UUID,
    _: User = Depends(require_permission("invoices:export")),
    session: AsyncSession = Depends(get_db_session),
) -> FiscalReportOut:
    """Poll the background processing status of a requested fiscal report."""
    return await ReportService(session).get_report_status(report_id=report_id)


@router.get("/{report_id}/download")
async def download_report(
    report_id: UUID,
    _: User = Depends(require_permission("invoices:export")),
    session: AsyncSession = Depends(get_db_session),
) -> FileResponse:
    """Download a previously generated fiscal report file."""
    path, filename, media_type = await ReportService(session).get_report_download(
        report_id=report_id,
    )
    return FileResponse(path=path, filename=filename, media_type=media_type)
