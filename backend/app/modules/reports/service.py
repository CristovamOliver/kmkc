from datetime import date
from decimal import Decimal
from pathlib import Path
from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import NotFoundException, ValidationAppException
from app.modules.invoices.repository import InvoiceRepository
from app.modules.notifications.repository import NotificationRepository
from app.modules.reports.generator import build_csv_bytes, build_pdf_report_bytes, build_zip_bytes
from app.modules.reports.models import FiscalReport
from app.modules.reports.repository import ReportRepository
from app.modules.reports.schemas import (
    FiscalReportOut,
    ModelBreakdownOut,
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
        invoices = await self.invoice_repo.list_for_export(
            unit_id=unit_id,
            competence_month=competence_month.replace(day=1),
            fiscal_model=fiscal_model,
            operation_type=op_type,
            status=status_val,
        )

        total_amount = sum((Decimal(i.total_amount) for i in invoices), Decimal("0.00"))
        inbound = [i for i in invoices if i.operation_type == "INBOUND"]
        outbound = [i for i in invoices if i.operation_type == "OUTBOUND"]

        inbound_amount = sum((Decimal(i.total_amount) for i in inbound), Decimal("0.00"))
        outbound_amount = sum((Decimal(i.total_amount) for i in outbound), Decimal("0.00"))

        total_count = len(invoices)
        nfe_out = [i for i in invoices if i.fiscal_model == "NFE" and i.operation_type == "OUTBOUND"]
        nfe_in = [i for i in invoices if i.fiscal_model == "NFE" and i.operation_type == "INBOUND"]
        nfse = [i for i in invoices if i.fiscal_model == "NFSE"]

        def pct(count: int) -> float:
            return round((count / total_count) * 100, 1) if total_count > 0 else 0.0

        composition = [
            ModelBreakdownOut(
                label="NF-e Saída (Transporte e Fretamento)",
                count=len(nfe_out),
                percentage=pct(len(nfe_out)),
                total_amount=sum((Decimal(i.total_amount) for i in nfe_out), Decimal("0.00")),
            ),
            ModelBreakdownOut(
                label="NF-e Entrada (Peças e Combustível)",
                count=len(nfe_in),
                percentage=pct(len(nfe_in)),
                total_amount=sum((Decimal(i.total_amount) for i in nfe_in), Decimal("0.00")),
            ),
            ModelBreakdownOut(
                label="NFS-e Serviços",
                count=len(nfse),
                percentage=pct(len(nfse)),
                total_amount=sum((Decimal(i.total_amount) for i in nfse), Decimal("0.00")),
            ),
        ]

        return ReportsSummaryOut(
            competence_month=competence_month.replace(day=1),
            unit_name=unit_name,
            total_amount=total_amount,
            total_count=total_count,
            inbound_amount=inbound_amount,
            inbound_count=len(inbound),
            outbound_amount=outbound_amount,
            outbound_count=len(outbound),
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
            if not (payload.include_xml or payload.include_pdf or payload.include_csv):
                raise ValidationAppException(
                    "Selecione ao menos um tipo de conteúdo (XML, PDF ou CSV) para exportar."
                )
            export_format = "ZIP"
            raw_bytes = build_zip_bytes(
                invoices,
                storage=self.storage,
                include_xml=payload.include_xml,
                include_pdf=payload.include_pdf,
                include_csv=payload.include_csv,
            )
            include_xml, include_pdf, include_csv = (
                payload.include_xml,
                payload.include_pdf,
                payload.include_csv,
            )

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

    async def get_report_download(self, report_id: UUID) -> tuple[Path, str, str]:
        report = await self.report_repo.get_by_id(report_id)
        if not report:
            raise NotFoundException("Relatório não encontrado.")
        path = self.storage.get_file_path(report.storage_path)
        ext = report.export_format.lower()
        mime_map = {
            "csv": "text/csv; charset=utf-8",
            "zip": "application/zip",
            "pdf": "application/pdf",
        }
        safe_title = report.title.lower().replace(" ", "_")
        return path, f"{safe_title}_{report.competence_month.strftime('%Y_%m')}.{ext}", mime_map[ext]
