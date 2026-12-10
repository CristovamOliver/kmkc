from datetime import date
from uuid import UUID

from fastapi import APIRouter, Depends, Query, status
from fastapi.responses import FileResponse
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db_session
from app.core.dependencies import get_current_user, require_admin, require_permission
from app.modules.reports.schemas import (
    FiscalReportOut,
    ReportBulkDeleteIn,
    ReportBulkDeleteOut,
    ReportGenerateIn,
    ReportsSummaryOut,
)
from app.modules.reports.service import ReportService
from app.modules.users.models import User
from app.shared.schemas import MessageResponse, PaginatedResponse

router = APIRouter(prefix="/reports", tags=["Relatórios Fiscais"])


@router.get("/summary", response_model=ReportsSummaryOut)
async def get_reports_summary(
    competence_month: date | None = Query(default=None),
    period_preset: str | None = Query(default=None, pattern="^(LAST_7_DAYS|LAST_14_DAYS)$"),
    all_periods: bool = Query(default=False),
    document_filter: str = Query(default="ALL", pattern="^(ALL|NFE_INBOUND|NFE_OUTBOUND|NFSE)$"),
    status_filter: str = Query(default="ALL", alias="status", pattern="^(ALL|PAID|PENDING|CANCELLED)$"),
    current_user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db_session),
) -> ReportsSummaryOut:
    """Return consolidated monetary KPIs and fiscal model breakdown for a month, preset, or all periods."""
    return await ReportService(session).get_summary(
        unit_id=current_user.unit_id,
        unit_name=current_user.unit.trade_name,
        competence_month=competence_month,
        period_preset=period_preset,
        all_periods=all_periods,
        document_filter=document_filter,
        status_filter=status_filter,
    )


@router.get("", response_model=PaginatedResponse[FiscalReportOut])
async def list_report_history(
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=10, ge=1, le=50),
    current_user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db_session),
) -> PaginatedResponse[FiscalReportOut]:
    """List persisted fiscal report export history."""
    return await ReportService(session).list_history(
        unit_id=current_user.unit_id,
        page=page,
        page_size=page_size,
    )


@router.post("/export", response_model=FiscalReportOut, status_code=status.HTTP_202_ACCEPTED)
async def enqueue_report(
    payload: ReportGenerateIn,
    current_user: User = Depends(require_permission("invoices:export")),
    session: AsyncSession = Depends(get_db_session),
) -> FiscalReportOut:
    """Enqueue an Excel, PDF, CSV, or ZIP fiscal report for background worker processing."""
    return await ReportService(session).enqueue_report(actor=current_user, payload=payload)


@router.get("/{report_id}", response_model=FiscalReportOut)
async def get_report_status(
    report_id: UUID,
    current_user: User = Depends(require_permission("invoices:export")),
    session: AsyncSession = Depends(get_db_session),
) -> FiscalReportOut:
    """Poll the background processing status of a requested fiscal report."""
    return await ReportService(session).get_report_status(
        report_id=report_id,
        unit_id=current_user.unit_id,
    )


@router.get("/{report_id}/download")
async def download_report(
    report_id: UUID,
    current_user: User = Depends(require_permission("invoices:export")),
    session: AsyncSession = Depends(get_db_session),
) -> FileResponse:
    """Download a previously generated fiscal report file."""
    path, filename, media_type = await ReportService(session).get_report_download(
        report_id=report_id,
        unit_id=current_user.unit_id,
    )
    return FileResponse(path=path, filename=filename, media_type=media_type)


@router.post("/bulk-delete", response_model=ReportBulkDeleteOut)
async def bulk_delete_reports(
    payload: ReportBulkDeleteIn,
    current_user: User = Depends(require_admin),
    session: AsyncSession = Depends(get_db_session),
) -> ReportBulkDeleteOut:
    """Remove selected reports or clear the unit's report history (admin only)."""
    return await ReportService(session).bulk_delete_reports(payload=payload, actor=current_user)


@router.delete("/{report_id}", response_model=MessageResponse)
async def delete_report(
    report_id: UUID,
    current_user: User = Depends(require_admin),
    session: AsyncSession = Depends(get_db_session),
) -> MessageResponse:
    """Remove a single report from history and delete its stored file (admin only)."""
    await ReportService(session).delete_report(report_id=report_id, actor=current_user)
    return MessageResponse(message="Relatório removido do histórico com sucesso.")
