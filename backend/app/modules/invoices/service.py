from dataclasses import dataclass
from datetime import UTC, date, datetime, timedelta
from decimal import ROUND_HALF_UP, Decimal
from pathlib import Path
from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.exceptions import (
    AppException,
    ConflictException,
    NotFoundException,
    ValidationAppException,
)
from app.modules.fiscal_parties.repository import FiscalPartyRepository
from app.modules.fiscal_parties.schemas import FiscalPartyOut
from app.modules.invoices.models import Invoice, InvoiceFile, InvoiceStatusHistory
from app.modules.invoices.parser import ParsedInvoiceData, parse_pdf_invoice, parse_xml_invoice
from app.modules.invoices.repository import BRT, InvoiceRepository, compute_week_bounds
from app.modules.invoices.schemas import (
    BatchInvoiceItemMetadataIn,
    BatchInvoiceItemResultOut,
    BatchInvoiceUploadOut,
    DashboardKpiOut,
    DashboardOut,
    InvoiceDetailOut,
    InvoiceFileOut,
    InvoiceOut,
    InvoiceParsePreviewOut,
    InvoiceStatusHistoryOut,
    InvoiceUpdateIn,
    WeeklyVolumePointOut,
)
from app.modules.notifications.repository import NotificationRepository
from app.modules.users.models import User
from app.shared.schemas import PaginatedResponse
from app.shared.storage import LocalFileStorage

DAY_LABELS_PT = ["Seg", "Ter", "Qua", "Qui", "Sex", "Sáb", "Dom"]
STATUS_LABELS_PT = {"PAID": "Pago", "PENDING": "Pendente", "CANCELLED": "Cancelada"}
MODEL_LABELS_PT = {"NFE": "NF-e", "NFSE": "NFS-e"}


def _format_brl(value: Decimal) -> str:
    formatted = f"{value:,.2f}".replace(",", "_").replace(".", ",").replace("_", ".")
    return f"R$ {formatted}"


def format_max_upload_mb(max_bytes: int) -> int:
    return max(1, max_bytes // (1024 * 1024))


@dataclass(frozen=True)
class UploadActorSnapshot:
    """Detached snapshot of actor/unit fields safe to reuse across session rollbacks."""

    id: UUID
    unit_id: UUID
    unit_cnpj: str
    unit_legal_name: str

    @classmethod
    def from_user(cls, user: User) -> "UploadActorSnapshot":
        return cls(
            id=user.id,
            unit_id=user.unit_id,
            unit_cnpj=user.unit.cnpj,
            unit_legal_name=user.unit.legal_name,
        )


def _detect_file_type(filename: str, content_type: str | None, content: bytes | None = None) -> str:
    ext = Path(filename or "").suffix.lower()
    if ext == ".pdf" or (not ext and content_type and "pdf" in content_type.lower()):
        file_type = "PDF"
    elif ext == ".xml" or (not ext and content_type and "xml" in content_type.lower()):
        file_type = "XML"
    else:
        raise ValidationAppException("Formato de arquivo não suportado. Envie apenas PDF ou XML.")

    if content is not None:
        head = content[:2048].lstrip(b"\xef\xbb\xbf \t\r\n")
        if file_type == "PDF" and not head.startswith(b"%PDF-"):
            raise ValidationAppException("Conteúdo inválido: o arquivo não possui assinatura PDF válida.")
        if file_type == "XML" and not head.startswith(b"<"):
            raise ValidationAppException("Conteúdo inválido: o arquivo não possui estrutura XML válida.")
    return file_type


DEFAULT_RECEIVABLE_PERCENTAGE = Decimal("5.00")


def _normalize_receivable_percentage(value: Decimal | None) -> Decimal:
    if value is None:
        return DEFAULT_RECEIVABLE_PERCENTAGE
    pct = Decimal(value)
    if pct < Decimal("0") or pct > Decimal("100"):
        raise ValidationAppException("A porcentagem de valor a receber deve estar entre 0% e 100%.")
    return pct.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


def _to_invoice_out(inv: Invoice) -> InvoiceOut:
    return InvoiceOut(
        id=inv.id,
        fiscal_model=inv.fiscal_model,  # type: ignore[arg-type]
        operation_type=inv.operation_type,  # type: ignore[arg-type]
        status=inv.status,  # type: ignore[arg-type]
        invoice_number=inv.invoice_number,
        series=inv.series,
        access_key=inv.access_key,
        verification_code=inv.verification_code,
        issue_date=inv.issue_date,
        competence_month=inv.competence_month,
        operation_nature=inv.operation_nature,
        total_amount=inv.total_amount,
        receivable_percentage=(
            inv.receivable_percentage
            if inv.receivable_percentage is not None
            else DEFAULT_RECEIVABLE_PERCENTAGE
        ),
        notes=inv.notes,
        paid_at=inv.paid_at,
        cancelled_at=inv.cancelled_at,
        cancellation_reason=inv.cancellation_reason,
        issuer=FiscalPartyOut.model_validate(inv.issuer),
        recipient=FiscalPartyOut.model_validate(inv.recipient) if inv.recipient else None,
        files=[InvoiceFileOut.model_validate(f) for f in inv.files],
        uploaded_by_name=inv.uploader.full_name,
        created_at=inv.created_at,
    )


def _to_invoice_detail(inv: Invoice) -> InvoiceDetailOut:
    base = _to_invoice_out(inv)
    history = sorted(inv.status_history, key=lambda h: h.created_at, reverse=True)
    return InvoiceDetailOut(
        **base.model_dump(),
        status_history=[
            InvoiceStatusHistoryOut(
                id=h.id,
                previous_status=h.previous_status,  # type: ignore[arg-type]
                new_status=h.new_status,  # type: ignore[arg-type]
                changed_by_name=h.changed_by_user.full_name,
                reason=h.reason,
                created_at=h.created_at,
            )
            for h in history
        ],
    )


class InvoiceService:
    """Business logic for invoice upload, PDF/XML parsing, lifecycle status, and dashboard."""

    def __init__(self, session: AsyncSession, storage: LocalFileStorage | None = None) -> None:
        self.session = session
        self.repo = InvoiceRepository(session)
        self.party_repo = FiscalPartyRepository(session)
        self.notif_repo = NotificationRepository(session)
        self.storage = storage or LocalFileStorage()
        self.settings = get_settings()

    def preview_file(self, filename: str, content_type: str | None, content: bytes) -> InvoiceParsePreviewOut:
        if len(content) > self.settings.max_upload_size_bytes:
            max_mb = format_max_upload_mb(self.settings.max_upload_size_bytes)
            raise ValidationAppException(f"O arquivo excede o limite máximo de {max_mb} MB.")
        file_type = _detect_file_type(filename, content_type, content=content)
        parsed = (
            parse_xml_invoice(content, own_cnpj=self.settings.matriz_cnpj)
            if file_type == "XML"
            else parse_pdf_invoice(content, own_cnpj=self.settings.matriz_cnpj)
        )
        return InvoiceParsePreviewOut(
            file_type=file_type,  # type: ignore[arg-type]
            extraction_status=parsed.extraction_status,
            fiscal_model=parsed.fiscal_model,  # type: ignore[arg-type]
            operation_type=parsed.operation_type,  # type: ignore[arg-type]
            invoice_number=parsed.invoice_number,
            series=parsed.series,
            access_key=parsed.access_key,
            verification_code=parsed.verification_code,
            issue_date=parsed.issue_date,
            operation_nature=parsed.operation_nature,
            total_amount=parsed.total_amount,
            issuer_document=parsed.issuer.document_number,
            issuer_name=parsed.issuer.legal_name,
            recipient_document=parsed.recipient.document_number,
            recipient_name=parsed.recipient.legal_name,
        )

    async def create_from_upload(
        self,
        actor: User | UploadActorSnapshot,
        filename: str,
        content_type: str | None,
        content: bytes,
        operation_type: str | None = None,
        fiscal_model: str | None = None,
        invoice_number: str | None = None,
        series: str | None = None,
        issuer_document: str | None = None,
        issuer_name: str | None = None,
        recipient_document: str | None = None,
        recipient_name: str | None = None,
        access_key: str | None = None,
        issue_date: datetime | None = None,
        operation_nature: str | None = None,
        total_amount: Decimal | None = None,
        receivable_percentage: Decimal | None = None,
        initial_status: str = "PENDING",
        notes: str | None = None,
    ) -> InvoiceDetailOut:
        actor_snapshot = (
            actor if isinstance(actor, UploadActorSnapshot) else UploadActorSnapshot.from_user(actor)
        )
        if len(content) > self.settings.max_upload_size_bytes:
            max_mb = format_max_upload_mb(self.settings.max_upload_size_bytes)
            raise ValidationAppException(f"O arquivo excede o limite máximo de {max_mb} MB.")
        if initial_status not in ("PAID", "PENDING"):
            raise ValidationAppException("Status inicial inválido. Utilize Pendente ou Pago.")

        file_type = _detect_file_type(filename, content_type, content=content)
        parsed: ParsedInvoiceData = (
            parse_xml_invoice(content, own_cnpj=actor_snapshot.unit_cnpj)
            if file_type == "XML"
            else parse_pdf_invoice(content, own_cnpj=actor_snapshot.unit_cnpj)
        )

        final_model = (fiscal_model or parsed.fiscal_model or "NFE").upper()
        if final_model not in ("NFE", "NFSE"):
            raise ValidationAppException("Modelo fiscal deve ser NFE ou NFSE.")

        final_op = (operation_type or parsed.operation_type or "INBOUND").upper()
        if final_op not in ("INBOUND", "OUTBOUND"):
            raise ValidationAppException("Tipo de operação deve ser INBOUND ou OUTBOUND.")

        final_number = (invoice_number or parsed.invoice_number or "").strip()
        if not final_number:
            raise ValidationAppException(
                "Não foi possível extrair o número da nota. Informe manualmente."
            )

        final_series = (series or parsed.series or ("U" if final_model == "NFSE" else "1")).strip()

        final_issuer_doc = (issuer_document or parsed.issuer.document_number or "").strip()
        if not final_issuer_doc:
            if final_op == "OUTBOUND":
                final_issuer_doc = actor_snapshot.unit_cnpj
                issuer_name = issuer_name or actor_snapshot.unit_legal_name
            else:
                raise ValidationAppException(
                    "Não foi possível identificar o CNPJ/CPF do emitente. Informe manualmente."
                )

        final_amount = total_amount if total_amount is not None else parsed.total_amount
        if final_amount is None or final_amount < 0:
            raise ValidationAppException(
                "Não foi possível identificar o valor total da nota. Informe manualmente."
            )

        final_receivable_pct = _normalize_receivable_percentage(receivable_percentage)

        final_access_key = (access_key or parsed.access_key or "").strip() or None
        if final_access_key and (not final_access_key.isdigit() or len(final_access_key) != 44):
            raise ValidationAppException("Chave de acesso deve conter exatamente 44 dígitos numéricos.")

        if final_access_key and await self.repo.get_by_access_key(final_access_key):
            raise ConflictException("Já existe uma nota fiscal registrada com esta chave de acesso.")

        issuer_party = await self.party_repo.upsert_party(
            raw_document=final_issuer_doc,
            legal_name=issuer_name or parsed.issuer.legal_name,
            trade_name=parsed.issuer.trade_name,
            state_registration=parsed.issuer.state_registration,
            city=parsed.issuer.city,
            state=parsed.issuer.state,
        )

        recipient_party = None
        final_recipient_doc = (recipient_document or parsed.recipient.document_number or "").strip()
        final_recipient_name = (recipient_name or parsed.recipient.legal_name or "").strip() or None

        if final_recipient_doc:
            recipient_party = await self.party_repo.upsert_party(
                raw_document=final_recipient_doc,
                legal_name=final_recipient_name,
                city=parsed.recipient.city,
                state=parsed.recipient.state,
            )
        elif final_recipient_name:
            recipient_party = await self.party_repo.upsert_party_by_name(
                legal_name=final_recipient_name,
                city=parsed.recipient.city,
                state=parsed.recipient.state,
            )

        if await self.repo.get_by_natural_key(issuer_party.id, final_model, final_number, final_series):
            raise ConflictException(
                "Já existe uma nota fiscal cadastrada com este emitente, modelo, número e série."
            )

        final_issue_date = issue_date or parsed.issue_date or datetime.now(UTC)
        if final_issue_date.tzinfo is None:
            final_issue_date = final_issue_date.replace(tzinfo=UTC)

        now = datetime.now(UTC)
        competence = now.astimezone(BRT).date().replace(day=1)
        subfolder = f"invoices/{competence.strftime('%Y-%m')}"
        storage_path, sha256_hex, size_bytes = self.storage.save_bytes(
            subfolder=subfolder,
            extension=file_type.lower(),
            content=content,
        )

        try:
            invoice = Invoice(
                unit_id=actor_snapshot.unit_id,
                uploaded_by=actor_snapshot.id,
                issuer_id=issuer_party.id,
                recipient_id=recipient_party.id if recipient_party else None,
                fiscal_model=final_model,
                operation_type=final_op,
                status=initial_status,
                invoice_number=final_number,
                series=final_series,
                access_key=final_access_key,
                verification_code=parsed.verification_code,
                issue_date=final_issue_date,
                competence_month=competence,
                operation_nature=(operation_nature or parsed.operation_nature or None),
                total_amount=final_amount,
                receivable_percentage=final_receivable_pct,
                notes=notes,
                paid_at=now if initial_status == "PAID" else None,
            )
            await self.repo.create_invoice(invoice)

            extraction_status = parsed.extraction_status
            if extraction_status == "FAILED" and invoice_number:
                extraction_status = "MANUAL"

            mime_type = "application/pdf" if file_type == "PDF" else "application/xml"
            await self.repo.add_file(
                InvoiceFile(
                    invoice_id=invoice.id,
                    file_type=file_type,
                    original_filename=Path(filename).name[:255],
                    storage_path=storage_path,
                    mime_type=mime_type,
                    file_size_bytes=size_bytes,
                    sha256_hash=sha256_hex,
                    extraction_status=extraction_status,
                    extracted_payload=parsed.raw_fields,
                    uploaded_by=actor_snapshot.id,
                )
            )

            await self.repo.add_status_history(
                InvoiceStatusHistory(
                    invoice_id=invoice.id,
                    previous_status=None,
                    new_status=initial_status,
                    changed_by=actor_snapshot.id,
                    reason="Registro inicial via upload de documento fiscal.",
                )
            )

            model_label = MODEL_LABELS_PT.get(final_model, final_model)
            status_label = STATUS_LABELS_PT.get(initial_status, initial_status)
            await self.notif_repo.create(
                user_id=actor_snapshot.id,
                invoice_id=invoice.id,
                category="INVOICE_UPLOADED",
                title=f"{model_label} {final_number} registrada",
                message=f"Nota de {issuer_party.legal_name} no valor de {_format_brl(final_amount)} registrada como {status_label}.",
            )
            await self.session.commit()
        except Exception:
            await self.session.rollback()
            self.storage.delete_if_exists(storage_path)
            raise

        created = await self.repo.get_by_id(invoice.id)
        assert created is not None
        return _to_invoice_detail(created)

    async def process_batch_item(
        self,
        index: int,
        actor_snapshot: UploadActorSnapshot,
        filename: str,
        content_type: str | None,
        content: bytes,
        default_initial_status: str = "PENDING",
        default_receivable_percentage: Decimal | None = None,
        metadata: BatchInvoiceItemMetadataIn | None = None,
    ) -> BatchInvoiceItemResultOut:
        """Process one item of a multi-file upload batch with isolated rollback on error."""
        meta = metadata or BatchInvoiceItemMetadataIn()
        item_receivable_pct = (
            meta.receivable_percentage
            if meta.receivable_percentage is not None
            else default_receivable_percentage
        )
        try:
            invoice = await self.create_from_upload(
                actor=actor_snapshot,
                filename=filename,
                content_type=content_type,
                content=content,
                operation_type=meta.operation_type,
                fiscal_model=meta.fiscal_model,
                invoice_number=meta.invoice_number,
                series=meta.series,
                issuer_document=meta.issuer_document,
                issuer_name=meta.issuer_name,
                recipient_document=meta.recipient_document,
                recipient_name=meta.recipient_name,
                access_key=meta.access_key,
                issue_date=meta.issue_date,
                operation_nature=meta.operation_nature,
                total_amount=meta.total_amount,
                receivable_percentage=item_receivable_pct,
                initial_status=meta.initial_status or default_initial_status,
                notes=meta.notes,
            )
            return BatchInvoiceItemResultOut(
                index=index,
                filename=filename,
                success=True,
                invoice=invoice,
            )
        except AppException as exc:
            await self.session.rollback()
            return BatchInvoiceItemResultOut(
                index=index,
                filename=filename,
                success=False,
                error=exc.message,
            )
        except Exception:
            await self.session.rollback()
            return BatchInvoiceItemResultOut(
                index=index,
                filename=filename,
                success=False,
                error="Não foi possível processar este documento fiscal.",
            )

    @staticmethod
    def build_batch_response(results: list[BatchInvoiceItemResultOut]) -> BatchInvoiceUploadOut:
        succeeded = sum(1 for item in results if item.success)
        failed = len(results) - succeeded
        return BatchInvoiceUploadOut(
            total=len(results),
            succeeded=succeeded,
            failed=failed,
            results=results,
        )

    async def attach_file(
        self,
        invoice_id: UUID,
        actor: User,
        filename: str,
        content_type: str | None,
        content: bytes,
    ) -> InvoiceDetailOut:
        if len(content) > self.settings.max_upload_size_bytes:
            max_mb = format_max_upload_mb(self.settings.max_upload_size_bytes)
            raise ValidationAppException(f"O arquivo excede o limite máximo de {max_mb} MB.")
        file_type = _detect_file_type(filename, content_type, content=content)
        own_cnpj = actor.unit.cnpj
        invoice = await self.repo.get_by_id(invoice_id, unit_id=actor.unit_id, for_update=True)
        if not invoice:
            raise NotFoundException("Nota fiscal não encontrada.")
        if await self.repo.get_file(invoice_id, file_type):
            raise ConflictException(f"Esta nota já possui um arquivo {file_type} anexado.")

        parsed = (
            parse_xml_invoice(content, own_cnpj=own_cnpj)
            if file_type == "XML"
            else parse_pdf_invoice(content, own_cnpj=own_cnpj)
        )
        subfolder = f"invoices/{invoice.competence_month.strftime('%Y-%m')}"
        storage_path, sha256_hex, size_bytes = self.storage.save_bytes(
            subfolder=subfolder,
            extension=file_type.lower(),
            content=content,
        )
        try:
            mime_type = "application/pdf" if file_type == "PDF" else "application/xml"
            await self.repo.add_file(
                InvoiceFile(
                    invoice_id=invoice.id,
                    file_type=file_type,
                    original_filename=Path(filename).name[:255],
                    storage_path=storage_path,
                    mime_type=mime_type,
                    file_size_bytes=size_bytes,
                    sha256_hash=sha256_hex,
                    extraction_status=parsed.extraction_status,
                    extracted_payload=parsed.raw_fields,
                    uploaded_by=actor.id,
                )
            )
            await self.session.commit()
        except Exception:
            await self.session.rollback()
            self.storage.delete_if_exists(storage_path)
            raise

        refreshed = await self.repo.get_by_id(invoice.id, unit_id=actor.unit_id)
        assert refreshed is not None
        return _to_invoice_detail(refreshed)

    async def list_invoices(
        self,
        unit_id: UUID,
        page: int,
        page_size: int,
        operation_type: str | None = None,
        status: str | None = None,
        fiscal_model: str | None = None,
        competence_month: date | None = None,
        invoice_number: str | None = None,
        search: str | None = None,
        sort_by: str = "created_at",
        sort_dir: str = "desc",
    ) -> PaginatedResponse[InvoiceOut]:
        items, total = await self.repo.list_paginated(
            unit_id=unit_id,
            page=page,
            page_size=page_size,
            operation_type=operation_type,
            status=status,
            fiscal_model=fiscal_model,
            competence_month=competence_month,
            invoice_number=invoice_number,
            search=search,
            sort_by=sort_by,
            sort_dir=sort_dir,
        )
        return PaginatedResponse.create(
            items=[_to_invoice_out(inv) for inv in items],
            total=total,
            page=page,
            page_size=page_size,
        )

    async def get_invoice_detail(self, invoice_id: UUID, unit_id: UUID) -> InvoiceDetailOut:
        inv = await self.repo.get_by_id(invoice_id, unit_id=unit_id)
        if not inv:
            raise NotFoundException("Nota fiscal não encontrada.")
        return _to_invoice_detail(inv)

    async def update_invoice(
        self,
        invoice_id: UUID,
        payload: InvoiceUpdateIn,
        actor: User,
    ) -> InvoiceDetailOut:
        inv = await self.repo.get_by_id(invoice_id, unit_id=actor.unit_id, for_update=True)
        if not inv:
            raise NotFoundException("Nota fiscal não encontrada.")
        if inv.status == "CANCELLED":
            raise ValidationAppException("Uma nota fiscal cancelada não pode ser editada.")

        fields_set = payload.model_fields_set

        final_model = payload.fiscal_model or inv.fiscal_model
        final_op = payload.operation_type or inv.operation_type
        final_number = (
            payload.invoice_number.strip()
            if payload.invoice_number is not None
            else inv.invoice_number
        )
        if not final_number:
            raise ValidationAppException("Informe o número da nota fiscal.")

        final_series = payload.series.strip() if payload.series is not None else inv.series
        if not final_series:
            raise ValidationAppException("Informe a série da nota fiscal.")

        final_access_key = inv.access_key
        if "access_key" in fields_set:
            raw_key = "".join(ch for ch in (payload.access_key or "") if ch.isdigit())
            if raw_key and len(raw_key) != 44:
                raise ValidationAppException(
                    "Chave de acesso deve conter exatamente 44 dígitos numéricos."
                )
            final_access_key = raw_key or None
            if final_access_key:
                existing_key = await self.repo.get_by_access_key(final_access_key)
                if existing_key and existing_key.id != inv.id:
                    raise ConflictException(
                        "Já existe outra nota fiscal registrada com esta chave de acesso."
                    )

        issuer_doc_input = (
            payload.issuer_document.strip()
            if "issuer_document" in fields_set and payload.issuer_document is not None
            else inv.issuer.document_number
        )
        issuer_name_input = (
            payload.issuer_name.strip()
            if "issuer_name" in fields_set and payload.issuer_name is not None
            else None
        )
        if "issuer_document" in fields_set or "issuer_name" in fields_set:
            if not issuer_doc_input:
                raise ValidationAppException("Informe o CNPJ/CPF do emitente.")
            issuer_party = await self.party_repo.upsert_party(
                raw_document=issuer_doc_input,
                legal_name=issuer_name_input,
                overwrite_name=issuer_name_input is not None,
            )
            final_issuer_id = issuer_party.id
        else:
            final_issuer_id = inv.issuer_id

        if "recipient_document" in fields_set or "recipient_name" in fields_set:
            raw_rec_doc = (
                payload.recipient_document.strip()
                if "recipient_document" in fields_set and payload.recipient_document is not None
                else (inv.recipient.document_number if inv.recipient else "")
            )
            raw_rec_name = (
                payload.recipient_name.strip()
                if "recipient_name" in fields_set and payload.recipient_name is not None
                else None
            )
            if raw_rec_doc:
                recipient_party = await self.party_repo.upsert_party(
                    raw_document=raw_rec_doc,
                    legal_name=raw_rec_name,
                    overwrite_name=raw_rec_name is not None,
                )
                inv.recipient_id = recipient_party.id
            elif raw_rec_name:
                recipient_party = await self.party_repo.upsert_party_by_name(
                    legal_name=raw_rec_name,
                )
                inv.recipient_id = recipient_party.id
            elif "recipient_document" in fields_set:
                inv.recipient_id = None

        existing_natural = await self.repo.get_by_natural_key(
            final_issuer_id, final_model, final_number, final_series
        )
        if existing_natural and existing_natural.id != inv.id:
            raise ConflictException(
                "Já existe outra nota fiscal cadastrada com este emitente, modelo, número e série."
            )

        inv.issuer_id = final_issuer_id
        inv.fiscal_model = final_model
        inv.operation_type = final_op
        inv.invoice_number = final_number
        inv.series = final_series
        inv.access_key = final_access_key

        if "issue_date" in fields_set and payload.issue_date is not None:
            issue_dt = payload.issue_date
            if issue_dt.tzinfo is None:
                issue_dt = issue_dt.replace(tzinfo=UTC)
            inv.issue_date = issue_dt

        if "created_at" in fields_set and payload.created_at is not None:
            created_dt = payload.created_at
            if created_dt.tzinfo is None:
                created_dt = created_dt.replace(tzinfo=UTC)
            inv.created_at = created_dt
            inv.competence_month = created_dt.astimezone(BRT).date().replace(day=1)

        if "total_amount" in fields_set and payload.total_amount is not None:
            inv.total_amount = payload.total_amount

        if "receivable_percentage" in fields_set and payload.receivable_percentage is not None:
            inv.receivable_percentage = _normalize_receivable_percentage(
                payload.receivable_percentage
            )

        if "operation_nature" in fields_set:
            inv.operation_nature = (
                payload.operation_nature.strip()
                if payload.operation_nature and payload.operation_nature.strip()
                else None
            )

        if "notes" in fields_set:
            inv.notes = payload.notes.strip() if payload.notes and payload.notes.strip() else None

        inv.updated_at = datetime.now(UTC)
        await self.session.commit()

        refreshed = await self.repo.get_by_id(inv.id, unit_id=actor.unit_id)
        assert refreshed is not None
        return _to_invoice_detail(refreshed)

    async def update_status(
        self,
        invoice_id: UUID,
        new_status: str,
        reason: str | None,
        actor: User,
    ) -> InvoiceDetailOut:
        inv = await self.repo.get_by_id(invoice_id, unit_id=actor.unit_id, for_update=True)
        if not inv:
            raise NotFoundException("Nota fiscal não encontrada.")
        if inv.status == new_status:
            return _to_invoice_detail(inv)
        if inv.status == "CANCELLED":
            raise ValidationAppException("Uma nota fiscal cancelada não pode ter seu status revertido.")

        if new_status == "CANCELLED" and (not reason or not reason.strip()):
            raise ValidationAppException("Informe o motivo do cancelamento da nota fiscal.")

        prev = inv.status
        now = datetime.now(UTC)
        inv.status = new_status
        if new_status == "PAID":
            inv.paid_at = now
        elif new_status == "PENDING":
            inv.paid_at = None
        elif new_status == "CANCELLED":
            inv.cancelled_at = now
            inv.cancellation_reason = reason.strip() if reason else None

        await self.repo.add_status_history(
            InvoiceStatusHistory(
                invoice_id=inv.id,
                previous_status=prev,
                new_status=new_status,
                changed_by=actor.id,
                reason=reason.strip() if reason else None,
            )
        )
        model_label = MODEL_LABELS_PT.get(inv.fiscal_model, inv.fiscal_model)
        prev_label = STATUS_LABELS_PT.get(prev, prev)
        new_label = STATUS_LABELS_PT.get(new_status, new_status)
        await self.notif_repo.create(
            user_id=inv.uploaded_by,
            invoice_id=inv.id,
            category="INVOICE_STATUS",
            title=f"Status atualizado: {model_label} {inv.invoice_number}",
            message=f"Status alterado de {prev_label} para {new_label} por {actor.full_name}.",
        )
        await self.session.commit()

        refreshed = await self.repo.get_by_id(inv.id, unit_id=actor.unit_id)
        assert refreshed is not None
        return _to_invoice_detail(refreshed)

    async def soft_delete_invoice(self, invoice_id: UUID, actor: User) -> None:
        inv = await self.repo.get_by_id(invoice_id, unit_id=actor.unit_id, for_update=True)
        if not inv:
            raise NotFoundException("Nota fiscal não encontrada.")
        inv.deleted_at = datetime.now(UTC)
        inv.access_key = None
        model_label = MODEL_LABELS_PT.get(inv.fiscal_model, inv.fiscal_model)
        await self.notif_repo.create(
            user_id=actor.id,
            invoice_id=None,
            category="SYSTEM",
            title=f"{model_label} {inv.invoice_number} excluída",
            message=f"Nota fiscal excluída por {actor.full_name}.",
        )
        await self.session.commit()

    async def get_download_file(
        self, invoice_id: UUID, file_type: str, unit_id: UUID
    ) -> tuple[Path, str, str]:
        inv = await self.repo.get_by_id(invoice_id, unit_id=unit_id)
        if not inv:
            raise NotFoundException("Nota fiscal não encontrada.")
        file_entity = await self.repo.get_file(invoice_id, file_type)
        if not file_entity:
            raise NotFoundException(f"Arquivo {file_type.upper()} não disponível para esta nota.")
        path = self.storage.get_file_path(file_entity.storage_path)
        return path, file_entity.original_filename, file_entity.mime_type

    async def get_dashboard(self, unit_id: UUID) -> DashboardOut:
        week_start, week_end = compute_week_bounds()
        kpis, week_rows, recent_invoices = await self.repo.get_dashboard_metrics(
            unit_id=unit_id, week_start=week_start, week_end=week_end
        )

        day_counts: dict[date, list[int]] = {}
        for created_dt, op_type in week_rows:
            aware_dt = created_dt if created_dt.tzinfo is not None else created_dt.replace(tzinfo=UTC)
            day_key = aware_dt.astimezone(BRT).date()
            bucket = day_counts.setdefault(day_key, [0, 0])
            if op_type == "INBOUND":
                bucket[0] += 1
            elif op_type == "OUTBOUND":
                bucket[1] += 1

        weekly_volume: list[WeeklyVolumePointOut] = []
        for offset in range(7):
            current_day = week_start + timedelta(days=offset)
            day_in, day_out = day_counts.get(current_day, [0, 0])
            weekly_volume.append(
                WeeklyVolumePointOut(
                    day_label=DAY_LABELS_PT[offset],
                    date=current_day,
                    inbound_count=day_in,
                    outbound_count=day_out,
                )
            )

        return DashboardOut(
            period_start=week_start,
            period_end=week_end,
            kpis=DashboardKpiOut(
                inbound_count=int(kpis["inbound_count"]),
                outbound_count=int(kpis["outbound_count"]),
                pending_count=int(kpis["pending_count"]),
                paid_count=int(kpis["paid_count"]),
                cancelled_count=int(kpis["cancelled_count"]),
                inbound_week_delta=int(kpis["inbound_week_delta"]),
                paid_amount=Decimal(kpis["paid_amount"]),
                pending_amount=Decimal(kpis["pending_amount"]),
            ),
            weekly_volume=weekly_volume,
            recent_invoices=[_to_invoice_out(inv) for inv in recent_invoices],
        )
