import json
from datetime import date, datetime
from decimal import Decimal
from typing import Literal
from uuid import UUID

from fastapi import APIRouter, Depends, File, Form, Query, UploadFile, status
from fastapi.responses import FileResponse
from pydantic import ValidationError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.database import get_db_session
from app.core.dependencies import get_current_user, require_permission
from app.core.exceptions import AppException, ForbiddenException, ValidationAppException
from app.modules.invoices.schemas import (
    BatchInvoiceItemMetadataIn,
    BatchInvoiceItemResultOut,
    BatchInvoiceUploadOut,
    DashboardOut,
    InvoiceDetailOut,
    InvoiceOut,
    InvoiceParsePreviewOut,
    InvoiceStatusUpdateIn,
    InvoiceUpdateIn,
)
from app.modules.invoices.service import InvoiceService, UploadActorSnapshot, format_max_upload_mb
from app.modules.users.models import User
from app.modules.users.service import resolve_effective_permissions
from app.shared.schemas import MessageResponse, PaginatedResponse

router = APIRouter(prefix="/invoices", tags=["Notas Fiscais"])


async def _read_upload_bounded(file: UploadFile) -> bytes:
    """Read an uploaded file in chunks and reject payloads exceeding the max size before buffering."""
    max_bytes = get_settings().max_upload_size_bytes
    max_mb = format_max_upload_mb(max_bytes)
    chunks: list[bytes] = []
    total = 0
    chunk_size = 64 * 1024
    while True:
        chunk = await file.read(chunk_size)
        if not chunk:
            break
        total += len(chunk)
        if total > max_bytes:
            raise ValidationAppException(f"O arquivo excede o limite máximo de {max_mb} MB.")
        chunks.append(chunk)
    return b"".join(chunks)


@router.get("/dashboard", response_model=DashboardOut)
async def get_dashboard(
    current_user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db_session),
) -> DashboardOut:
    """Return KPI indicators, weekly volume series, and recent invoices."""
    return await InvoiceService(session).get_dashboard(unit_id=current_user.unit_id)


@router.post("/parse-preview", response_model=InvoiceParsePreviewOut)
async def preview_invoice_file(
    file: UploadFile = File(...),
    _: User = Depends(require_permission("invoices:upload")),
    session: AsyncSession = Depends(get_db_session),
) -> InvoiceParsePreviewOut:
    """Extract metadata from PDF DANFE or XML without persisting to the database."""
    content = await _read_upload_bounded(file)
    return InvoiceService(session).preview_file(
        filename=file.filename or "documento.pdf",
        content_type=file.content_type,
        content=content,
    )


@router.get("", response_model=PaginatedResponse[InvoiceOut])
async def list_invoices(
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=10, ge=1, le=100),
    operation_type: str | None = Query(default=None, pattern="^(INBOUND|OUTBOUND)$"),
    status_filter: str | None = Query(default=None, alias="status", pattern="^(PAID|PENDING|CANCELLED)$"),
    fiscal_model: str | None = Query(default=None, pattern="^(NFE|NFSE)$"),
    competence_month: date | None = Query(default=None),
    invoice_number: str | None = Query(default=None),
    search: str | None = Query(default=None),
    sort_by: str = Query(default="issue_date", pattern="^(issue_date|total_amount|created_at|invoice_number)$"),
    sort_dir: str = Query(default="desc", pattern="^(asc|desc)$"),
    current_user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db_session),
) -> PaginatedResponse[InvoiceOut]:
    """List paginated invoices with filters and sorting."""
    return await InvoiceService(session).list_invoices(
        unit_id=current_user.unit_id,
        page=page,
        page_size=page_size,
        operation_type=operation_type,
        status=status_filter,
        fiscal_model=fiscal_model,
        competence_month=competence_month,
        invoice_number=invoice_number,
        search=search,
        sort_by=sort_by,
        sort_dir=sort_dir,
    )


@router.post("", response_model=InvoiceDetailOut, status_code=status.HTTP_201_CREATED)
async def upload_and_create_invoice(
    file: UploadFile = File(...),
    operation_type: str | None = Form(default=None),
    fiscal_model: str | None = Form(default=None),
    invoice_number: str | None = Form(default=None),
    series: str | None = Form(default=None),
    issuer_document: str | None = Form(default=None),
    issuer_name: str | None = Form(default=None),
    recipient_document: str | None = Form(default=None),
    recipient_name: str | None = Form(default=None),
    access_key: str | None = Form(default=None),
    issue_date: datetime | None = Form(default=None),
    operation_nature: str | None = Form(default=None),
    total_amount: Decimal | None = Form(default=None),
    receivable_percentage: Decimal | None = Form(default=None),
    initial_status: str = Form(default="PENDING"),
    notes: str | None = Form(default=None),
    current_user: User = Depends(require_permission("invoices:upload")),
    session: AsyncSession = Depends(get_db_session),
) -> InvoiceDetailOut:
    """Upload a PDF DANFE or XML file and persist the invoice transactionally."""
    content = await _read_upload_bounded(file)
    return await InvoiceService(session).create_from_upload(
        actor=current_user,
        filename=file.filename or "nota.pdf",
        content_type=file.content_type,
        content=content,
        operation_type=operation_type,
        fiscal_model=fiscal_model,
        invoice_number=invoice_number,
        series=series,
        issuer_document=issuer_document,
        issuer_name=issuer_name,
        recipient_document=recipient_document,
        recipient_name=recipient_name,
        access_key=access_key,
        issue_date=issue_date,
        operation_nature=operation_nature,
        total_amount=total_amount,
        receivable_percentage=receivable_percentage,
        initial_status=initial_status,
        notes=notes,
    )


@router.post("/batch", response_model=BatchInvoiceUploadOut)
async def upload_and_create_invoices_batch(
    files: list[UploadFile] = File(...),
    initial_status: str = Form(default="PENDING"),
    receivable_percentage: Decimal | None = Form(default=None),
    items_metadata: str | None = Form(default=None),
    current_user: User = Depends(require_permission("invoices:upload")),
    session: AsyncSession = Depends(get_db_session),
) -> BatchInvoiceUploadOut:
    """Upload up to 10 PDF DANFE / XML files at once and return per-file outcomes."""
    settings = get_settings()
    if not files:
        raise ValidationAppException("Selecione ao menos um arquivo PDF ou XML para envio.")
    if len(files) > settings.max_batch_upload_files:
        for upload in files:
            await upload.close()
        raise ValidationAppException(
            f"É permitido enviar no máximo {settings.max_batch_upload_files} arquivos por vez."
        )
    if initial_status not in ("PAID", "PENDING"):
        for upload in files:
            await upload.close()
        raise ValidationAppException("Status inicial inválido. Utilize Pendente ou Pago.")

    parsed_metadata: list[BatchInvoiceItemMetadataIn | None] = [None] * len(files)
    if items_metadata:
        try:
            raw_list = json.loads(items_metadata)
            if not isinstance(raw_list, list) or len(raw_list) != len(files):
                raise ValidationAppException(
                    "Os metadados enviados não correspondem à quantidade de arquivos."
                )
            parsed_metadata = [
                BatchInvoiceItemMetadataIn.model_validate(item or {}) for item in raw_list
            ]
        except ValidationAppException:
            for upload in files:
                await upload.close()
            raise
        except (json.JSONDecodeError, ValidationError) as exc:
            for upload in files:
                await upload.close()
            raise ValidationAppException("Metadados de envio em lote inválidos.") from exc

    service = InvoiceService(session)
    actor_snapshot = UploadActorSnapshot.from_user(current_user)
    results: list[BatchInvoiceItemResultOut] = []

    for index, upload in enumerate(files):
        filename = upload.filename or f"nota_{index + 1}.pdf"
        try:
            content = await _read_upload_bounded(upload)
        except AppException as exc:
            results.append(
                BatchInvoiceItemResultOut(
                    index=index,
                    filename=filename,
                    success=False,
                    error=exc.message,
                )
            )
            continue
        finally:
            await upload.close()

        item_result = await service.process_batch_item(
            index=index,
            actor_snapshot=actor_snapshot,
            filename=filename,
            content_type=upload.content_type,
            content=content,
            default_initial_status=initial_status,
            default_receivable_percentage=receivable_percentage,
            metadata=parsed_metadata[index],
        )
        results.append(item_result)

    return service.build_batch_response(results)


@router.post("/{invoice_id}/files", response_model=InvoiceDetailOut)
async def attach_complementary_file(
    invoice_id: UUID,
    file: UploadFile = File(...),
    current_user: User = Depends(require_permission("invoices:upload")),
    session: AsyncSession = Depends(get_db_session),
) -> InvoiceDetailOut:
    """Attach the complementary PDF or XML file to an existing invoice."""
    content = await _read_upload_bounded(file)
    return await InvoiceService(session).attach_file(
        invoice_id=invoice_id,
        actor=current_user,
        filename=file.filename or "complemento.xml",
        content_type=file.content_type,
        content=content,
    )


@router.get("/{invoice_id}", response_model=InvoiceDetailOut)
async def get_invoice_detail(
    invoice_id: UUID,
    current_user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db_session),
) -> InvoiceDetailOut:
    """Get full details and status audit history for an invoice."""
    return await InvoiceService(session).get_invoice_detail(
        invoice_id=invoice_id, unit_id=current_user.unit_id
    )


@router.patch("/{invoice_id}", response_model=InvoiceDetailOut)
async def update_invoice(
    invoice_id: UUID,
    payload: InvoiceUpdateIn,
    current_user: User = Depends(require_permission("invoices:upload")),
    session: AsyncSession = Depends(get_db_session),
) -> InvoiceDetailOut:
    """Update editable fiscal metadata on an active invoice."""
    return await InvoiceService(session).update_invoice(
        invoice_id=invoice_id,
        payload=payload,
        actor=current_user,
    )


@router.patch("/{invoice_id}/status", response_model=InvoiceDetailOut)
async def update_invoice_status(
    invoice_id: UUID,
    payload: InvoiceStatusUpdateIn,
    current_user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db_session),
) -> InvoiceDetailOut:
    """Transition invoice status between PAID, PENDING, and CANCELLED with RBAC checks."""
    effective_perms = set(resolve_effective_permissions(current_user))
    required = "invoices:cancel" if payload.status == "CANCELLED" else "invoices:update_status"
    if required not in effective_perms:
        raise ForbiddenException()

    return await InvoiceService(session).update_status(
        invoice_id=invoice_id,
        new_status=payload.status,
        reason=payload.reason,
        actor=current_user,
    )


@router.delete("/{invoice_id}", response_model=MessageResponse)
async def delete_invoice(
    invoice_id: UUID,
    current_user: User = Depends(require_permission("invoices:cancel")),
    session: AsyncSession = Depends(get_db_session),
) -> MessageResponse:
    """Logically archive an invoice while retaining audit trail."""
    await InvoiceService(session).soft_delete_invoice(invoice_id=invoice_id, actor=current_user)
    return MessageResponse(message="Nota fiscal arquivada com sucesso.")


@router.get("/{invoice_id}/files/PDF/view")
async def view_invoice_pdf(
    invoice_id: UUID,
    current_user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db_session),
) -> FileResponse:
    """Stream the stored PDF DANFE inline for browser viewing (unit-scoped)."""
    path, original_name, mime_type = await InvoiceService(session).get_download_file(
        invoice_id=invoice_id, file_type="PDF", unit_id=current_user.unit_id
    )
    return FileResponse(
        path=path,
        filename=original_name,
        media_type=mime_type,
        content_disposition_type="inline",
    )


@router.get("/{invoice_id}/files/{file_type}/download")
async def download_invoice_file(
    invoice_id: UUID,
    file_type: Literal["PDF", "XML", "pdf", "xml"],
    current_user: User = Depends(require_permission("invoices:export")),
    session: AsyncSession = Depends(get_db_session),
) -> FileResponse:
    """Download the stored PDF DANFE or XML file for an invoice."""
    path, original_name, mime_type = await InvoiceService(session).get_download_file(
        invoice_id=invoice_id, file_type=file_type, unit_id=current_user.unit_id
    )
    return FileResponse(path=path, filename=original_name, media_type=mime_type)
