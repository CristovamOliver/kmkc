import re
import unicodedata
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
    ModelBreakdownOut,
    ReportBulkDeleteIn,
    ReportBulkDeleteOut,
    ReportGenerateIn,
    ReportsSummaryOut,
)
from app.modules.users.models import User
from app.shared.schemas import PaginatedResponse
from app.shared.storage import LocalFileStorage


def _strip_accents(value: str) -> str:
    normalized = unicodedata.normalize("NFKD", value)
    return "".join(ch for ch in normalized if not unicodedata.combining(ch))


def map_document_filter(document_filter: str) -> tuple[str | None, str | None]:
    if document_filter == "NFE_INBOUND":
        return "NFE", "INBOUND"
    if document_filter == "NFE_OUTBOUND":
        return "NFE", "OUTBOUND"
    if document_filter == "NFSE":
        return "NFSE", None
    return None, None


def to_report_out(report: FiscalReport) -> FiscalReportOut:
    return FiscalReportOut(
        id=report.id,
        title=report.title,
        template_type=report.template_type,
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
        unit_id: UUID,
        unit_name: str,
        competence_month: date | None = None,
        period_preset: str | None = None,
        all_periods: bool = False,
        document_filter: str = "ALL",
        status_filter: str = "ALL",
    ) -> ReportsSummaryOut:
        fiscal_model, op_type = map_document_filter(document_filter)
        status_val = None if status_filter == "ALL" else status_filter
        created_from = None
        created_to_excl = None
        period_label: str | None = None
        effective_comp = (competence_month or date.today()).replace(day=1)

        if period_preset:
            created_from, created_to_excl, period_label = resolve_period_preset_bounds(
                period_preset
            )
            metrics = await self.invoice_repo.get_summary_metrics(
                unit_id=unit_id,
                competence_month=None,
                fiscal_model=fiscal_model,
                operation_type=op_type,
                status=status_val,
                created_from=created_from,
                created_to_excl=created_to_excl,
            )
        elif all_periods:
            period_label = "Todo o período"
            metrics = await self.invoice_repo.get_summary_metrics(
                unit_id=unit_id,
                competence_month=None,
                fiscal_model=fiscal_model,
                operation_type=op_type,
                status=status_val,
            )
        else:
            metrics = await self.invoice_repo.get_summary_metrics(
                unit_id=unit_id,
                competence_month=effective_comp,
                fiscal_model=fiscal_model,
                operation_type=op_type,
                status=status_val,
            )

        total_count = int(metrics["total_count"])
        nfe_in_count = int(metrics["nfe_in_count"])
        nfe_out_count = int(metrics["nfe_out_count"])
        nfe_total = nfe_in_count + nfe_out_count

        def pct(count: int) -> float:
            return round((count / nfe_total) * 100, 1) if nfe_total > 0 else 0.0

        composition = [
            ModelBreakdownOut(
                label="NF-e Entrada",
                count=nfe_in_count,
                percentage=pct(nfe_in_count),
                total_amount=Decimal(metrics["nfe_in_amount"]),
            ),
            ModelBreakdownOut(
                label="NF-e Saída",
                count=nfe_out_count,
                percentage=pct(nfe_out_count),
                total_amount=Decimal(metrics["nfe_out_amount"]),
            ),
        ]

        return ReportsSummaryOut(
            competence_month=effective_comp,
            period_label=period_label,
            unit_name=unit_name,
            total_amount=Decimal(metrics["total_amount"]),
            total_count=total_count,
            inbound_amount=Decimal(metrics["inbound_amount"]),
            inbound_count=int(metrics["inbound_count"]),
            outbound_amount=Decimal(metrics["outbound_amount"]),
            outbound_count=int(metrics["outbound_count"]),
            composition=composition,
        )

    async def enqueue_report(self, actor: User, payload: ReportGenerateIn) -> FiscalReportOut:
        """Validate and atomically enqueue a report job for background worker processing."""
        has_period_preset = payload.period_preset is not None
        all_periods = payload.competence_month is None and not has_period_preset

        competence = (
            payload.competence_month.replace(day=1)
            if payload.competence_month is not None and not has_period_preset
            else date.today().replace(day=1)
        )

        party_name: str | None = None
        party_document: str | None = None
        if payload.party_id is not None:
            party = await self.invoice_repo.get_client_party_for_unit(
                unit_id=actor.unit_id,
                party_id=payload.party_id,
            )
            if not party:
                raise NotFoundException("Cliente não encontrado ou sem notas fiscais ativas.")
            party_name = normalize_client_display_name(party.legal_name) or party.legal_name
            party_document = party.document_number

        status_val = None if payload.status_filter == "ALL" else payload.status_filter
        if payload.template_type == "PENDING_AUDIT_PDF":
            status_val = "PENDING"

        if payload.template_type == "GENERAL_CSV":
            export_format = "CSV"
            include_xml = False
            include_pdf = False
            include_csv = True
            include_xlsx = False
            include_summary_pdf = False
        elif payload.template_type == "PENDING_AUDIT_PDF":
            export_format = "PDF"
            include_xml = False
            include_pdf = False
            include_csv = False
            include_xlsx = False
            include_summary_pdf = True
        else:
            has_any = any(
                (
                    payload.include_xml,
                    payload.include_pdf,
                    payload.include_csv,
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
                and not payload.include_csv
                and not payload.include_xlsx
            )
            only_xlsx = (
                payload.include_xlsx
                and not payload.include_xml
                and not payload.include_pdf
                and not payload.include_csv
                and not payload.include_summary_pdf
            )

            if only_summary_pdf:
                export_format = "PDF"
            elif only_xlsx:
                export_format = "XLSX"
            else:
                export_format = "ZIP"

            include_xml = payload.include_xml
            include_pdf = payload.include_pdf
            include_csv = payload.include_csv
            include_xlsx = payload.include_xlsx
            include_summary_pdf = payload.include_summary_pdf

        filters_applied: dict[str, object] = {
            "status_filter": status_val or "ALL",
            "document_filter": payload.document_filter,
        }
        if payload.operation_type is not None:
            filters_applied["operation_type"] = payload.operation_type
        if payload.period_preset is not None:
            filters_applied["period_preset"] = payload.period_preset
        if all_periods:
            filters_applied["all_periods"] = True
        if payload.party_id is not None:
            filters_applied["party_id"] = str(payload.party_id)
            if party_name:
                filters_applied["party_name"] = party_name
            if party_document:
                filters_applied["party_document"] = party_document

        entity = FiscalReport(
            unit_id=actor.unit_id,
            generated_by=actor.id,
            title=payload.title.strip(),
            template_type=payload.template_type,
            export_format=export_format,
            status="PENDING",
            competence_month=competence,
            filters_applied=filters_applied,
            include_xml=include_xml,
            include_pdf=include_pdf,
            include_csv=include_csv,
            include_xlsx=include_xlsx,
            include_summary_pdf=include_summary_pdf,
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

    async def get_report_status(self, report_id: UUID, unit_id: UUID) -> FiscalReportOut:
        report = await self.report_repo.get_by_id(report_id, unit_id=unit_id)
        if not report:
            raise NotFoundException("Relatório não encontrado.")
        return to_report_out(report)

    async def list_history(
        self, unit_id: UUID, page: int, page_size: int
    ) -> PaginatedResponse[FiscalReportOut]:
        items, total = await self.report_repo.list_paginated(
            unit_id=unit_id, page=page, page_size=page_size
        )
        return PaginatedResponse.create(
            items=[to_report_out(r) for r in items],
            total=total,
            page=page,
            page_size=page_size,
        )

    async def get_report_download(self, report_id: UUID, unit_id: UUID) -> tuple[Path, str, str]:
        report = await self.report_repo.get_by_id(report_id, unit_id=unit_id)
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
            "csv": "text/csv; charset=utf-8",
            "xlsx": "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            "zip": "application/zip",
            "pdf": "application/pdf",
        }
        ascii_title = _strip_accents(report.title)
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
        if applied.get("all_periods"):
            return path, f"{safe_title}.{ext}", mime_map[ext]
        return path, f"{safe_title}_{report.competence_month.strftime('%Y_%m')}.{ext}", mime_map[ext]

    async def delete_report(self, report_id: UUID, actor: User) -> None:
        report = await self.report_repo.get_by_id(report_id, unit_id=actor.unit_id)
        if not report:
            raise NotFoundException("Relatório não encontrado.")
        storage_path = report.storage_path
        await self.report_repo.delete_many([report])
        await self.session.commit()
        if storage_path:
            self.storage.delete_if_exists(storage_path)

    async def bulk_delete_reports(
        self, payload: ReportBulkDeleteIn, actor: User
    ) -> ReportBulkDeleteOut:
        if not payload.clear_all and not payload.report_ids:
            raise ValidationAppException("Selecione ao menos um relatório para excluir.")

        if payload.clear_all:
            targets = await self.report_repo.list_all_for_unit(unit_id=actor.unit_id)
        else:
            unique_ids = list(dict.fromkeys(payload.report_ids))
            targets = await self.report_repo.list_by_ids(
                report_ids=unique_ids, unit_id=actor.unit_id
            )

        storage_paths = [r.storage_path for r in targets if r.storage_path]
        deleted_count = len(targets)

        if deleted_count > 0:
            await self.report_repo.delete_many(targets)
            await self.session.commit()
            for sp in storage_paths:
                self.storage.delete_if_exists(sp)

        if deleted_count == 0:
            msg = "Nenhum relatório encontrado para remoção."
        elif deleted_count == 1:
            msg = "1 relatório removido do histórico."
        else:
            msg = f"{deleted_count} relatórios removidos do histórico."
        return ReportBulkDeleteOut(deleted_count=deleted_count, message=msg)
