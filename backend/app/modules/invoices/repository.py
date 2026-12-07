import re
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal
from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.modules.fiscal_parties.models import FiscalParty
from app.modules.invoices.models import Invoice, InvoiceFile, InvoiceStatusHistory
from app.modules.users.models import User


class InvoiceRepository:
    """Data access layer for invoices, attached files, and audit history."""

    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    def _base_query(self):
        return (
            select(Invoice)
            .where(Invoice.deleted_at.is_(None))
            .execution_options(populate_existing=True)
            .options(
                selectinload(Invoice.issuer),
                selectinload(Invoice.recipient),
                selectinload(Invoice.files),
                selectinload(Invoice.uploader).selectinload(User.unit),
                selectinload(Invoice.status_history).selectinload(
                    InvoiceStatusHistory.changed_by_user
                ),
            )
        )

    async def get_by_id(self, invoice_id: UUID, for_update: bool = False) -> Invoice | None:
        stmt = self._base_query().where(Invoice.id == invoice_id)
        if for_update:
            stmt = stmt.with_for_update()
        return (await self.session.execute(stmt)).scalar_one_or_none()

    async def get_by_access_key(self, access_key: str) -> Invoice | None:
        stmt = select(Invoice).where(Invoice.access_key == access_key, Invoice.deleted_at.is_(None))
        return (await self.session.execute(stmt)).scalar_one_or_none()

    async def get_by_natural_key(
        self, issuer_id: UUID, fiscal_model: str, invoice_number: str, series: str
    ) -> Invoice | None:
        stmt = select(Invoice).where(
            Invoice.issuer_id == issuer_id,
            Invoice.fiscal_model == fiscal_model,
            Invoice.invoice_number == invoice_number,
            Invoice.series == series,
            Invoice.deleted_at.is_(None),
        )
        return (await self.session.execute(stmt)).scalar_one_or_none()

    async def list_paginated(
        self,
        unit_id: UUID,
        page: int = 1,
        page_size: int = 20,
        operation_type: str | None = None,
        status: str | None = None,
        fiscal_model: str | None = None,
        competence_month: date | None = None,
        invoice_number: str | None = None,
        search: str | None = None,
        sort_by: str = "issue_date",
        sort_dir: str = "desc",
    ) -> tuple[list[Invoice], int]:
        filters = [Invoice.deleted_at.is_(None), Invoice.unit_id == unit_id]

        if operation_type:
            filters.append(Invoice.operation_type == operation_type)
        if status:
            filters.append(Invoice.status == status)
        if fiscal_model:
            filters.append(Invoice.fiscal_model == fiscal_model)
        if competence_month:
            filters.append(Invoice.competence_month == competence_month.replace(day=1))
        if invoice_number and invoice_number.strip():
            filters.append(Invoice.invoice_number.ilike(f"%{invoice_number.strip()}%"))
        if search and search.strip():
            term = f"%{search.strip()}%"
            digits = re.sub(r"\D", "", search)
            party_cond = FiscalParty.legal_name.ilike(term)
            if digits:
                party_cond = party_cond | FiscalParty.document_number.ilike(f"%{digits}%")
            party_ids = select(FiscalParty.id).where(party_cond)
            search_cond = (
                Invoice.invoice_number.ilike(term)
                | Invoice.issuer_id.in_(party_ids)
                | Invoice.recipient_id.in_(party_ids)
            )
            if digits:
                search_cond = search_cond | Invoice.access_key.ilike(f"%{digits}%")
            filters.append(search_cond)

        total = (
            await self.session.execute(select(func.count(Invoice.id)).where(*filters))
        ).scalar_one()

        sort_column = {
            "issue_date": Invoice.issue_date,
            "total_amount": Invoice.total_amount,
            "created_at": Invoice.created_at,
            "invoice_number": Invoice.invoice_number,
        }.get(sort_by, Invoice.issue_date)
        order_expr = sort_column.desc() if sort_dir == "desc" else sort_column.asc()

        stmt = (
            self._base_query()
            .where(*filters)
            .order_by(order_expr, Invoice.created_at.desc())
            .offset((page - 1) * page_size)
            .limit(page_size)
        )
        items = list((await self.session.execute(stmt)).scalars().all())
        return items, total

    async def list_for_export(
        self,
        unit_id: UUID,
        competence_month: date,
        fiscal_model: str | None = None,
        operation_type: str | None = None,
        status: str | None = None,
    ) -> list[Invoice]:
        filters = [
            Invoice.deleted_at.is_(None),
            Invoice.unit_id == unit_id,
            Invoice.competence_month == competence_month.replace(day=1),
        ]
        if fiscal_model:
            filters.append(Invoice.fiscal_model == fiscal_model)
        if operation_type:
            filters.append(Invoice.operation_type == operation_type)
        if status:
            filters.append(Invoice.status == status)

        stmt = self._base_query().where(*filters).order_by(Invoice.issue_date.desc())
        return list((await self.session.execute(stmt)).scalars().all())

    async def get_dashboard_invoices(self, unit_id: UUID) -> list[Invoice]:
        stmt = (
            self._base_query()
            .where(Invoice.deleted_at.is_(None), Invoice.unit_id == unit_id)
            .order_by(Invoice.issue_date.desc(), Invoice.created_at.desc())
        )
        return list((await self.session.execute(stmt)).scalars().all())

    async def create_invoice(self, invoice: Invoice) -> Invoice:
        self.session.add(invoice)
        await self.session.flush()
        return invoice

    async def add_file(self, file_entity: InvoiceFile) -> InvoiceFile:
        self.session.add(file_entity)
        await self.session.flush()
        return file_entity

    async def add_status_history(self, history: InvoiceStatusHistory) -> InvoiceStatusHistory:
        self.session.add(history)
        await self.session.flush()
        return history

    async def get_file(self, invoice_id: UUID, file_type: str) -> InvoiceFile | None:
        stmt = select(InvoiceFile).where(
            InvoiceFile.invoice_id == invoice_id,
            InvoiceFile.file_type == file_type.upper(),
        )
        return (await self.session.execute(stmt)).scalar_one_or_none()


def compute_week_bounds(reference: date | None = None) -> tuple[date, date]:
    """Return Monday..Sunday bounds for the reference date."""
    ref = reference or datetime.now(UTC).date()
    start = ref - timedelta(days=ref.weekday())
    end = start + timedelta(days=6)
    return start, end
