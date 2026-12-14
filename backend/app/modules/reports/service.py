import re
from datetime import date
from decimal import Decimal
from pathlib import Path
from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import ConflictException, NotFoundException, ValidationAppException
from app.modules.fiscal_parties.repository import normalize_client_display_name
from app.modules.invoices.repository import InvoiceRepository, resolve_period_preset_bounds
from app.modules.reports.models import FiscalReport
from app.modules.reports.repository import ReportRepository
from app.modules.reports.schemas import (
    FiscalReportOut,
    ReportGenerateIn,
    ReportsSummaryOut,
)
from app.modules.users.models import User
from app.shared.storage import LocalFileStorage
from app.shared.utils import strip_accents


def to_report_out(report: FiscalReport) -> FiscalReportOut:
    return FiscalReportOut(
        id=report.id,
        title=report.title,
        export_format=report.export_format,  # type: ignore[arg-type]
        status=report.status,  # type: ignore[arg-type]
        competence_month=report.competence_month,
        total_invoices=report.total_invoices,
        total_amount=report.total_amount,
        file_size_bytes=report.file_size_bytes,
        error_message=report.error_message,
        generated_by_name=report.generator.full_name,
        started_at=report.started_at,
        completed_at=report.completed_at,
        created_at=report.created_at,
    )


class ReportService:
    """Business logic for fiscal summaries and asynchronous report job scheduling."""

    def __init__(self, session: AsyncSession, storage: LocalFileStorage | None = None) -> None:
        self.session = session
        self.invoice_repo = InvoiceRepository(session)
        self.report_repo = ReportRepository(session)
        self.storage = storage or LocalFileStorage()

    async def get_summary(
        self,
        competence_month: date | None = None,
        period_preset: str | None = None,
        all_periods: bool = False,
        status_filter: str = "ALL",
    ) -> ReportsSummaryOut:
        status_val = None if status_filter == "ALL" else status_filter
        period_label: str | None = None
        effective_comp: date | None = None

        if period_preset:
            created_from, created_to_excl, period_label = resolve_period_preset_bounds(
                period_preset
            )
            metrics = await self.invoice_repo.get_summary_metrics(
                competence_month=None,
                status=status_val,
                created_from=created_from,
                created_to_excl=created_to_excl,
            )
        elif all_periods:
            period_label = "Todo o período"
            metrics = await self.invoice_repo.get_summary_metrics(
                competence_month=None,
                status=status_val,
            )
        else:
            effective_comp = (competence_month or date.today()).replace(day=1)
            metrics = await self.invoice_repo.get_summary_metrics(
                competence_month=effective_comp,
                status=status_val,
            )

        return ReportsSummaryOut(
            competence_month=effective_comp,
            period_label=period_label,
            total_amount=Decimal(metrics["total_amount"]),
            total_count=int(metrics["total_count"]),
        )

    async def enqueue_report(self, actor: User, payload: ReportGenerateIn) -> FiscalReportOut:
        """Validate and atomically enqueue a report job for background worker processing."""
        has_period_preset = payload.period_preset is not None
        all_periods = payload.competence_month is None and not has_period_preset

        competence: date | None = (
            payload.competence_month.replace(day=1)
            if payload.competence_month is not None and not has_period_preset
            else None
        )

        party_name: str | None = None
        if payload.party_id is not None:
            party = await self.invoice_repo.get_client_party(party_id=payload.party_id)
            if not party:
                raise NotFoundException("Cliente não encontrado ou sem notas fiscais ativas.")
            party_name = normalize_client_display_name(party.legal_name) or party.legal_name

        has_any = any(
            (
                payload.include_xml,
                payload.include_pdf,
                payload.include_xlsx,
                payload.include_summary_pdf,
            )
        )
        if not has_any:
            raise ValidationAppException(
                "Selecione ao menos um tipo de conteúdo (XML, DANFE PDF, Excel ou PDF resumo) para exportar."
            )

        only_summary_pdf = (
            payload.include_summary_pdf
            and not payload.include_xml
            and not payload.include_pdf
            and not payload.include_xlsx
        )
        only_xlsx = (
            payload.include_xlsx
            and not payload.include_xml
            and not payload.include_pdf
            and not payload.include_summary_pdf
        )

        if only_summary_pdf:
            export_format = "PDF"
        elif only_xlsx:
            export_format = "XLSX"
        else:
            export_format = "ZIP"

        status_val = None if payload.status_filter == "ALL" else payload.status_filter
        filters_applied: dict[str, object] = {
            "status_filter": status_val or "ALL",
        }
        if payload.period_preset is not None:
            filters_applied["period_preset"] = payload.period_preset
        if all_periods:
            filters_applied["all_periods"] = True
        if payload.party_id is not None:
            filters_applied["party_id"] = str(payload.party_id)
            if party_name:
                filters_applied["party_name"] = party_name

        entity = FiscalReport(
            generated_by=actor.id,
            title=payload.title.strip(),
            export_format=export_format,
            status="PENDING",
            competence_month=competence,
            filters_applied=filters_applied,
            include_xml=payload.include_xml,
            include_pdf=payload.include_pdf,
            include_xlsx=payload.include_xlsx,
            include_summary_pdf=payload.include_summary_pdf,
            total_invoices=0,
            total_amount=Decimal("0.00"),
            storage_path=None,
            file_size_bytes=0,
            attempts=0,
        )
        await self.report_repo.create(entity)
        await self.report_repo.notify_worker(entity.id)
        await self.session.commit()

        saved = await self.report_repo.get_by_id(entity.id)
        assert saved is not None
        return to_report_out(saved)

    async def get_report_status(self, report_id: UUID) -> FiscalReportOut:
        report = await self.report_repo.get_by_id(report_id)
        if not report:
            raise NotFoundException("Relatório não encontrado.")
        return to_report_out(report)

    async def get_report_download(self, report_id: UUID) -> tuple[Path, str, str]:
        report = await self.report_repo.get_by_id(report_id)
        if not report:
            raise NotFoundException("Relatório não encontrado.")
        if report.status in ("PENDING", "PROCESSING"):
            raise ConflictException(
                "O relatório ainda está sendo processado em segundo plano. Aguarde a conclusão."
            )
        if report.status == "FAILED":
            raise ConflictException(
                report.error_message or "Falha ao processar este relatório em segundo plano."
            )
        if not report.storage_path:
            raise NotFoundException("Arquivo do relatório não disponível.")

        path = self.storage.get_file_path(report.storage_path)
        ext = report.export_format.lower()
        mime_map = {
            "xlsx": "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            "zip": "application/zip",
            "pdf": "application/pdf",
        }
        ascii_title = strip_accents(report.title)
        safe_title = re.sub(r"[^a-zA-Z0-9_-]+", "_", ascii_title).strip("_")[:80] or "relatorio"
        applied = report.filters_applied or {}
        preset = applied.get("period_preset")
        if preset == "LAST_7_DAYS":
            suffix = "_ultimos_7_dias"
            filename = (
                f"{safe_title}.{ext}"
                if safe_title.lower().endswith(suffix)
                else f"{safe_title}{suffix}.{ext}"
            )
            return path, filename, mime_map[ext]
        if preset == "LAST_14_DAYS":
            suffix = "_ultimos_14_dias"
            filename = (
                f"{safe_title}.{ext}"
                if safe_title.lower().endswith(suffix)
                else f"{safe_title}{suffix}.{ext}"
            )
            return path, filename, mime_map[ext]
        if applied.get("all_periods") or report.competence_month is None:
            return path, f"{safe_title}.{ext}", mime_map[ext]
        return path, f"{safe_title}_{report.competence_month.strftime('%Y_%m')}.{ext}", mime_map[ext]
