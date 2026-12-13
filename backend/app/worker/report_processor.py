import asyncio
import logging
from datetime import UTC, datetime
from decimal import Decimal
from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.invoices.models import Invoice
from app.modules.invoices.repository import InvoiceRepository, resolve_period_preset_bounds
from app.modules.notifications.repository import NotificationRepository
from app.modules.reports.generator import (
    build_csv_bytes,
    build_pdf_report_bytes,
    build_xlsx_bytes,
    build_zip_bytes,
)
from app.modules.reports.models import FiscalReport
from app.modules.reports.repository import ReportRepository
from app.modules.reports.service import map_document_filter
from app.shared.storage import LocalFileStorage

logger = logging.getLogger("kmkc.worker.reports")

MAX_REPORT_ATTEMPTS = 3


def _render_report_bytes(
    report: FiscalReport,
    invoices: list[Invoice],
    storage: LocalFileStorage,
    period_label: str | None = None,
    client_subtitle: str | None = None,
) -> bytes:
    """CPU-bound report generation (executed off the asyncio event loop via asyncio.to_thread)."""
    if report.export_format == "CSV":
        return build_csv_bytes(invoices)
    if report.export_format == "XLSX":
        return build_xlsx_bytes(
            report.title,
            report.competence_month,
            invoices,
            period_label=period_label,
            client_subtitle=client_subtitle,
        )
    if report.export_format == "PDF":
        return build_pdf_report_bytes(
            report.title,
            report.competence_month,
            invoices,
            period_label=period_label,
            client_subtitle=client_subtitle,
        )
    return build_zip_bytes(
        invoices,
        storage=storage,
        title=report.title,
        competence_month=report.competence_month,
        include_xml=report.include_xml,
        include_pdf=report.include_pdf,
        include_csv=report.include_csv,
        include_xlsx=report.include_xlsx,
        include_summary_pdf=report.include_summary_pdf,
        period_label=period_label,
        client_subtitle=client_subtitle,
    )


async def execute_report_job(
    session: AsyncSession,
    report_id: UUID,
    storage: LocalFileStorage | None = None,
) -> FiscalReport | None:
    """Process a single claimed FiscalReport job, persisting the file and notifying the requester."""
    file_storage = storage or LocalFileStorage()
    report_repo = ReportRepository(session)
    invoice_repo = InvoiceRepository(session)
    notif_repo = NotificationRepository(session)

    report = await report_repo.get_by_id(report_id)
    if not report:
        logger.warning("Report job %s not found; skipping.", report_id)
        return None

    if report.status == "PENDING":
        report.status = "PROCESSING"
        report.started_at = datetime.now(UTC)
        report.attempts = (report.attempts or 0) + 1
        report.error_message = None
        await session.commit()
    elif report.status != "PROCESSING":
        return report

    storage_path: str | None = None
    try:
        filters = report.filters_applied or {}
        doc_filter = str(filters.get("document_filter") or "ALL")
        raw_status = str(filters.get("status_filter") or "ALL")
        status_val = None if raw_status == "ALL" else raw_status
        all_periods = bool(filters.get("all_periods"))
        period_preset = filters.get("period_preset")
        party_id_raw = filters.get("party_id")
        party_id = UUID(str(party_id_raw)) if party_id_raw else None
        party_name = filters.get("party_name")
        explicit_op_type = filters.get("operation_type")
        fiscal_model, op_type = map_document_filter(doc_filter)
        if explicit_op_type in ("INBOUND", "OUTBOUND"):
            op_type = str(explicit_op_type)

        created_from = None
        created_to_excl = None
        period_label: str | None = None
        if period_preset in ("LAST_7_DAYS", "LAST_14_DAYS"):
            created_from, created_to_excl, period_label = resolve_period_preset_bounds(
                str(period_preset)
            )
        elif all_periods:
            period_label = "Todo o período"

        grouped_party_ids: list[UUID] | None = None
        if party_id is not None:
            _, grouped_party_ids = await invoice_repo.get_grouped_client_parties_for_unit(
                unit_id=report.unit_id,
                party_id=party_id,
            )
            if not grouped_party_ids:
                grouped_party_ids = [party_id]

        invoices = await invoice_repo.list_for_export(
            unit_id=report.unit_id,
            competence_month=None if (all_periods or period_preset) else report.competence_month,
            fiscal_model=fiscal_model,
            operation_type=op_type,
            status=status_val,
            party_id=party_id,
            party_ids=grouped_party_ids,
            exclude_cancelled=party_id is not None,
            created_from=created_from,
            created_to_excl=created_to_excl,
        )

        client_subtitle: str | None = None
        if party_name:
            client_subtitle = f"Cliente: {party_name}"

        # Offload CPU-heavy Excel/PDF/ZIP rendering to a thread pool
        raw_bytes = await asyncio.to_thread(
            _render_report_bytes,
            report,
            invoices,
            file_storage,
            period_label,
            client_subtitle,
        )

        subfolder = f"reports/{report.competence_month.strftime('%Y-%m')}"
        storage_path, _, size_bytes = await asyncio.to_thread(
            file_storage.save_bytes,
            subfolder,
            report.export_format.lower(),
            raw_bytes,
        )

        total_amount = sum((Decimal(inv.total_amount) for inv in invoices), Decimal("0.00"))

        report.storage_path = storage_path
        report.file_size_bytes = size_bytes
        report.total_invoices = len(invoices)
        report.total_amount = total_amount
        report.status = "COMPLETED"
        report.completed_at = datetime.now(UTC)
        report.error_message = None

        await notif_repo.create(
            user_id=report.generated_by,
            invoice_id=None,
            category="REPORT_READY",
            title=f"Relatório pronto: {report.title}",
            message=(
                f"Exportação {report.export_format} ({len(invoices)} notas) "
                "processada e disponível para download."
            ),
        )
        await session.commit()

        logger.info(
            "Report job %s completed (%s, %d invoices, %d bytes).",
            report.id,
            report.export_format,
            len(invoices),
            size_bytes,
        )
        return await report_repo.get_by_id(report.id)
    except Exception as exc:
        await session.rollback()
        if storage_path:
            file_storage.delete_if_exists(storage_path)

        logger.exception("Error processing report job %s: %s", report_id, exc)
        failed_report = await report_repo.get_by_id(report_id)
        if failed_report:
            if (failed_report.attempts or 0) < MAX_REPORT_ATTEMPTS:
                failed_report.status = "PENDING"
                failed_report.started_at = None
                failed_report.error_message = "Erro temporário; reenfileirado automaticamente."
                await report_repo.notify_worker(failed_report.id)
            else:
                failed_report.status = "FAILED"
                failed_report.completed_at = datetime.now(UTC)
                failed_report.error_message = (
                    "Não foi possível gerar o relatório em segundo plano. Tente novamente."
                )
                await notif_repo.create(
                    user_id=failed_report.generated_by,
                    invoice_id=None,
                    category="SYSTEM",
                    title=f"Falha ao gerar relatório: {failed_report.title}",
                    message="Ocorreu um erro ao processar o relatório solicitado. Tente gerar novamente.",
                )
            await session.commit()
            return await report_repo.get_by_id(report_id)
        return None


async def process_next_pending_report(
    session: AsyncSession,
    storage: LocalFileStorage | None = None,
) -> FiscalReport | None:
    """Claim the next PENDING report job and execute it end-to-end."""
    repo = ReportRepository(session)
    claimed = await repo.claim_next_pending()
    if not claimed:
        return None
    claimed_id = claimed.id
    await session.commit()
    return await execute_report_job(session, claimed_id, storage=storage)
