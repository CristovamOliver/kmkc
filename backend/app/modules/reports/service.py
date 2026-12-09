import re
from datetime import date
from decimal import Decimal
from pathlib import Path
from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import NotFoundException, ValidationAppException
from app.modules.invoices.repository import InvoiceRepository
from app.modules.notifications.repository import NotificationRepository
from app.modules.reports.generator import (
    build_csv_bytes,
    build_pdf_report_bytes,
    build_xlsx_bytes,
    build_zip_bytes,
)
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


def _map_document_filter(document_filter: str) -> tuple[str | None, str | None]:
    if document_filter == "NFE_INBOUND":
        return "NFE", "INBOUND"
    if document_filter == "NFE_OUTBOUND":
        return "NFE", "OUTBOUND"
    if document_filter == "NFSE":
        return "NFSE", None
    return None, None


def _to_report_out(report: FiscalReport) -> FiscalReportOut:
    return FiscalReportOut(
        id=report.id,
        title=report.title,
        template_type=report.template_type,
        export_format=report.export_format,  # type: ignore[arg-type]
        competence_month=report.competence_month,
        total_invoices=report.total_invoices,
        total_amount=report.total_amount,
        file_size_bytes=report.file_size_bytes,
        generated_by_name=report.generator.full_name,
        created_at=report.created_at,
    )


class ReportService:
    """Business logic for fiscal summaries and accounting export generation."""

    def __init__(self, session: AsyncSession, storage: LocalFileStorage | None = None) -> None:
        self.session = session
        self.invoice_repo = InvoiceRepository(session)
        self.report_repo = ReportRepository(session)
        self.notif_repo = NotificationRepository(session)
        self.storage = storage or LocalFileStorage()

    async def get_summary(
        self,
        unit_id: UUID,
        unit_name: str,
        competence_month: date,
        document_filter: str = "ALL",
        status_filter: str = "ALL",
    ) -> ReportsSummaryOut:
        fiscal_model, op_type = _map_document_filter(document_filter)
        status_val = None if status_filter == "ALL" else status_filter
        metrics = await self.invoice_repo.get_summary_metrics(
            unit_id=unit_id,
            competence_month=competence_month.replace(day=1),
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
            competence_month=competence_month.replace(day=1),
            unit_name=unit_name,
            total_amount=Decimal(metrics["total_amount"]),
            total_count=total_count,
            inbound_amount=Decimal(metrics["inbound_amount"]),
            inbound_count=int(metrics["inbound_count"]),
            outbound_amount=Decimal(metrics["outbound_amount"]),
            outbound_count=int(metrics["outbound_count"]),
            composition=composition,
        )

    async def generate_report(self, actor: User, payload: ReportGenerateIn) -> FiscalReportOut:
        competence = payload.competence_month.replace(day=1)
        fiscal_model, op_type = _map_document_filter(payload.document_filter)
        status_val = None if payload.status_filter == "ALL" else payload.status_filter
        if payload.template_type == "PENDING_AUDIT_PDF":
            status_val = "PENDING"

        invoices = await self.invoice_repo.list_for_export(
            unit_id=actor.unit_id,
            competence_month=competence,
            fiscal_model=fiscal_model,
            operation_type=op_type,
            status=status_val,
        )

        if payload.template_type == "GENERAL_CSV":
            export_format = "CSV"
            raw_bytes = build_csv_bytes(invoices)
            include_xml, include_pdf, include_csv = False, False, True
        elif payload.template_type == "PENDING_AUDIT_PDF":
            export_format = "PDF"
            raw_bytes = build_pdf_report_bytes(payload.title, competence, invoices)
            include_xml, include_pdf, include_csv = False, True, False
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
                raw_bytes = build_pdf_report_bytes(payload.title, competence, invoices)
            elif only_xlsx:
                export_format = "XLSX"
                raw_bytes = build_xlsx_bytes(payload.title, competence, invoices)
            else:
                export_format = "ZIP"
                raw_bytes = build_zip_bytes(
                    invoices,
                    storage=self.storage,
                    title=payload.title,
                    competence_month=competence,
                    include_xml=payload.include_xml,
                    include_pdf=payload.include_pdf,
                    include_csv=payload.include_csv,
                    include_xlsx=payload.include_xlsx,
                    include_summary_pdf=payload.include_summary_pdf,
                )

            include_xml = payload.include_xml
            include_pdf = payload.include_pdf or payload.include_summary_pdf
            include_csv = payload.include_csv or payload.include_xlsx

        storage_path, _, size_bytes = self.storage.save_bytes(
            subfolder=f"reports/{competence.strftime('%Y-%m')}",
            extension=export_format.lower(),
            content=raw_bytes,
        )
        total_amount = sum((Decimal(i.total_amount) for i in invoices), Decimal("0.00"))

        try:
            entity = FiscalReport(
                unit_id=actor.unit_id,
                generated_by=actor.id,
                title=payload.title.strip(),
                template_type=payload.template_type,
                export_format=export_format,
                competence_month=competence,
                filters_applied={
                    "status_filter": status_val or "ALL",
                    "document_filter": payload.document_filter,
                },
                include_xml=include_xml,
                include_pdf=include_pdf,
                include_csv=include_csv,
                total_invoices=len(invoices),
                total_amount=total_amount,
                storage_path=storage_path,
                file_size_bytes=size_bytes,
            )
            await self.report_repo.create(entity)
            await self.notif_repo.create(
                user_id=actor.id,
                invoice_id=None,
                category="REPORT_READY",
                title=f"Relatório pronto: {payload.title}",
                message=f"Exportação {export_format} ({len(invoices)} notas) disponível para download.",
            )
            await self.session.commit()
        except Exception:
            await self.session.rollback()
            self.storage.delete_if_exists(storage_path)
            raise

        saved = await self.report_repo.get_by_id(entity.id)
        assert saved is not None
        return _to_report_out(saved)

    async def list_history(
        self, unit_id: UUID, page: int, page_size: int
    ) -> PaginatedResponse[FiscalReportOut]:
        items, total = await self.report_repo.list_paginated(
            unit_id=unit_id, page=page, page_size=page_size
        )
        return PaginatedResponse.create(
            items=[_to_report_out(r) for r in items],
            total=total,
            page=page,
            page_size=page_size,
        )

    async def get_report_download(self, report_id: UUID, unit_id: UUID) -> tuple[Path, str, str]:
        report = await self.report_repo.get_by_id(report_id, unit_id=unit_id)
        if not report:
            raise NotFoundException("Relatório não encontrado.")
        path = self.storage.get_file_path(report.storage_path)
        ext = report.export_format.lower()
        mime_map = {
            "csv": "text/csv; charset=utf-8",
            "xlsx": "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            "zip": "application/zip",
            "pdf": "application/pdf",
        }
        safe_title = re.sub(r"[^a-zA-Z0-9_-]+", "_", report.title.lower()).strip("_")[:80] or "relatorio"
        return path, f"{safe_title}_{report.competence_month.strftime('%Y_%m')}.{ext}", mime_map[ext]

    async def delete_report(self, report_id: UUID, actor: User) -> None:
        report = await self.report_repo.get_by_id(report_id, unit_id=actor.unit_id)
        if not report:
            raise NotFoundException("Relatório não encontrado.")
        storage_path = report.storage_path
        await self.report_repo.delete_many([report])
        await self.session.commit()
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

        storage_paths = [r.storage_path for r in targets]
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
