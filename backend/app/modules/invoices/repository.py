import re
from datetime import UTC, date, datetime, time, timedelta, timezone
from decimal import Decimal
from uuid import UUID

from sqlalchemy import case, func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.modules.fiscal_parties.models import FiscalParty
from app.modules.fiscal_parties.repository import client_group_key
from app.modules.invoices.models import Invoice, InvoiceFile, InvoiceStatusHistory
from app.modules.users.models import User

BRT = timezone(timedelta(hours=-3))


class InvoiceRepository:
    """Data access layer for invoices, attached files, and audit history."""

    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    def _list_query(self):
        return (
            select(Invoice)
            .where(Invoice.deleted_at.is_(None))
            .execution_options(populate_existing=True)
            .options(
                selectinload(Invoice.issuer),
                selectinload(Invoice.recipient),
                selectinload(Invoice.files),
                selectinload(Invoice.uploader).selectinload(User.unit),
            )
        )

    def _base_query(self):
        return self._list_query().options(
            selectinload(Invoice.status_history).selectinload(
                InvoiceStatusHistory.changed_by_user
            ),
        )

    async def get_by_id(
        self,
        invoice_id: UUID,
        unit_id: UUID | None = None,
        for_update: bool = False,
    ) -> Invoice | None:
        stmt = self._base_query().where(Invoice.id == invoice_id)
        if unit_id is not None:
            stmt = stmt.where(Invoice.unit_id == unit_id)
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
        sort_by: str = "created_at",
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
        }.get(sort_by, Invoice.created_at)
        order_expr = sort_column.desc() if sort_dir == "desc" else sort_column.asc()

        stmt = (
            self._list_query()
            .where(*filters)
            .order_by(order_expr, Invoice.created_at.desc())
            .offset((page - 1) * page_size)
            .limit(page_size)
        )
        items = list((await self.session.execute(stmt)).scalars().all())
        return items, total

    async def get_client_party_for_unit(
        self, unit_id: UUID, party_id: UUID
    ) -> FiscalParty | None:
        """Verify that a client FiscalParty has at least one active invoice in the unit."""
        stmt = (
            select(FiscalParty)
            .join(
                Invoice,
                or_(
                    Invoice.recipient_id == FiscalParty.id,
                    (Invoice.recipient_id.is_(None)) & (Invoice.issuer_id == FiscalParty.id),
                ),
            )
            .where(
                FiscalParty.id == party_id,
                Invoice.deleted_at.is_(None),
                Invoice.unit_id == unit_id,
                Invoice.status != "CANCELLED",
            )
            .limit(1)
        )
        return (await self.session.execute(stmt)).scalar_one_or_none()

    async def get_grouped_client_parties_for_unit(
        self, unit_id: UUID, party_id: UUID
    ) -> tuple[FiscalParty | None, list[UUID]]:
        """Return the validated party and all active-invoice party IDs in the unit sharing its normalized name."""
        target = await self.get_client_party_for_unit(unit_id=unit_id, party_id=party_id)
        if not target:
            return None, []

        target_key = client_group_key(target.legal_name)
        stmt = (
            select(Invoice)
            .where(
                Invoice.deleted_at.is_(None),
                Invoice.unit_id == unit_id,
                Invoice.status != "CANCELLED",
            )
            .options(selectinload(Invoice.issuer), selectinload(Invoice.recipient))
        )
        invoices = list((await self.session.execute(stmt)).scalars().all())
        matched_ids: set[UUID] = {target.id}
        for inv in invoices:
            party = inv.recipient or inv.issuer
            if party and client_group_key(party.legal_name) == target_key:
                matched_ids.add(party.id)
        return target, list(matched_ids)

    async def list_for_export(
        self,
        unit_id: UUID,
        competence_month: date | None = None,
        fiscal_model: str | None = None,
        operation_type: str | None = None,
        status: str | None = None,
        party_id: UUID | None = None,
        party_ids: list[UUID] | None = None,
        exclude_cancelled: bool = False,
        created_from: datetime | None = None,
        created_to_excl: datetime | None = None,
    ) -> list[Invoice]:
        filters = [
            Invoice.deleted_at.is_(None),
            Invoice.unit_id == unit_id,
        ]
        if created_from is not None:
            filters.append(Invoice.created_at >= created_from)
        if created_to_excl is not None:
            filters.append(Invoice.created_at < created_to_excl)
        if competence_month is not None and created_from is None and created_to_excl is None:
            filters.append(Invoice.competence_month == competence_month.replace(day=1))
        if fiscal_model:
            filters.append(Invoice.fiscal_model == fiscal_model)
        if operation_type:
            filters.append(Invoice.operation_type == operation_type)
        if status:
            filters.append(Invoice.status == status)
        if exclude_cancelled:
            filters.append(Invoice.status != "CANCELLED")
        resolved_party_ids = list(party_ids) if party_ids else ([party_id] if party_id is not None else [])
        if resolved_party_ids:
            filters.append(
                or_(
                    Invoice.recipient_id.in_(resolved_party_ids),
                    (Invoice.recipient_id.is_(None)) & (Invoice.issuer_id.in_(resolved_party_ids)),
                )
            )

        stmt = self._base_query().where(*filters).order_by(Invoice.created_at.desc())
        return list((await self.session.execute(stmt)).scalars().all())

    async def get_dashboard_metrics(
        self, unit_id: UUID, week_start: date, week_end: date
    ) -> tuple[dict[str, int | Decimal], list[tuple[datetime, str]], list[Invoice]]:
        week_start_dt = datetime.combine(week_start, time.min, tzinfo=BRT).astimezone(UTC)
        week_end_excl = datetime.combine(
            week_end + timedelta(days=1), time.min, tzinfo=BRT
        ).astimezone(UTC)

        kpi_stmt = select(
            func.coalesce(func.sum(case((Invoice.operation_type == "INBOUND", 1), else_=0)), 0).label("inbound_count"),
            func.coalesce(func.sum(case((Invoice.operation_type == "OUTBOUND", 1), else_=0)), 0).label("outbound_count"),
            func.coalesce(func.sum(case((Invoice.status == "PENDING", 1), else_=0)), 0).label("pending_count"),
            func.coalesce(func.sum(case((Invoice.status == "PAID", 1), else_=0)), 0).label("paid_count"),
            func.coalesce(func.sum(case((Invoice.status == "CANCELLED", 1), else_=0)), 0).label("cancelled_count"),
            func.coalesce(
                func.sum(
                    case(
                        (
                            (Invoice.operation_type == "INBOUND")
                            & (Invoice.created_at >= week_start_dt)
                            & (Invoice.created_at < week_end_excl),
                            1,
                        ),
                        else_=0,
                    )
                ),
                0,
            ).label("inbound_week_delta"),
            func.coalesce(
                func.sum(case((Invoice.status == "PAID", Invoice.total_amount), else_=Decimal("0.00"))),
                Decimal("0.00"),
            ).label("paid_amount"),
            func.coalesce(
                func.sum(case((Invoice.status == "PENDING", Invoice.total_amount), else_=Decimal("0.00"))),
                Decimal("0.00"),
            ).label("pending_amount"),
        ).where(Invoice.deleted_at.is_(None), Invoice.unit_id == unit_id)

        kpi_row = (await self.session.execute(kpi_stmt)).mappings().one()
        kpis = {
            "inbound_count": int(kpi_row["inbound_count"]),
            "outbound_count": int(kpi_row["outbound_count"]),
            "pending_count": int(kpi_row["pending_count"]),
            "paid_count": int(kpi_row["paid_count"]),
            "cancelled_count": int(kpi_row["cancelled_count"]),
            "inbound_week_delta": int(kpi_row["inbound_week_delta"]),
            "paid_amount": Decimal(kpi_row["paid_amount"]),
            "pending_amount": Decimal(kpi_row["pending_amount"]),
        }

        week_stmt = select(Invoice.created_at, Invoice.operation_type).where(
            Invoice.deleted_at.is_(None),
            Invoice.unit_id == unit_id,
            Invoice.created_at >= week_start_dt,
            Invoice.created_at < week_end_excl,
        )
        week_rows = list((await self.session.execute(week_stmt)).all())

        recent_stmt = (
            self._list_query()
            .where(Invoice.deleted_at.is_(None), Invoice.unit_id == unit_id)
            .order_by(Invoice.created_at.desc())
            .limit(10)
        )
        recent_invoices = list((await self.session.execute(recent_stmt)).scalars().all())
        return kpis, [(r[0], r[1]) for r in week_rows], recent_invoices

    async def get_summary_metrics(
        self,
        unit_id: UUID,
        competence_month: date | None = None,
        fiscal_model: str | None = None,
        operation_type: str | None = None,
        status: str | None = None,
        created_from: datetime | None = None,
        created_to_excl: datetime | None = None,
    ) -> dict[str, int | Decimal]:
        filters = [
            Invoice.deleted_at.is_(None),
            Invoice.unit_id == unit_id,
        ]
        if created_from is not None:
            filters.append(Invoice.created_at >= created_from)
        if created_to_excl is not None:
            filters.append(Invoice.created_at < created_to_excl)
        if competence_month is not None and created_from is None and created_to_excl is None:
            filters.append(Invoice.competence_month == competence_month.replace(day=1))
        if fiscal_model:
            filters.append(Invoice.fiscal_model == fiscal_model)
        if operation_type:
            filters.append(Invoice.operation_type == operation_type)
        if status:
            filters.append(Invoice.status == status)

        stmt = select(
            func.count(Invoice.id).label("total_count"),
            func.coalesce(func.sum(Invoice.total_amount), Decimal("0.00")).label("total_amount"),
            func.coalesce(func.sum(case((Invoice.operation_type == "INBOUND", 1), else_=0)), 0).label("inbound_count"),
            func.coalesce(
                func.sum(case((Invoice.operation_type == "INBOUND", Invoice.total_amount), else_=Decimal("0.00"))),
                Decimal("0.00"),
            ).label("inbound_amount"),
            func.coalesce(func.sum(case((Invoice.operation_type == "OUTBOUND", 1), else_=0)), 0).label("outbound_count"),
            func.coalesce(
                func.sum(case((Invoice.operation_type == "OUTBOUND", Invoice.total_amount), else_=Decimal("0.00"))),
                Decimal("0.00"),
            ).label("outbound_amount"),
            func.coalesce(
                func.sum(case(((Invoice.fiscal_model == "NFE") & (Invoice.operation_type == "OUTBOUND"), 1), else_=0)),
                0,
            ).label("nfe_out_count"),
            func.coalesce(
                func.sum(
                    case(
                        ((Invoice.fiscal_model == "NFE") & (Invoice.operation_type == "OUTBOUND"), Invoice.total_amount),
                        else_=Decimal("0.00"),
                    )
                ),
                Decimal("0.00"),
            ).label("nfe_out_amount"),
            func.coalesce(
                func.sum(case(((Invoice.fiscal_model == "NFE") & (Invoice.operation_type == "INBOUND"), 1), else_=0)),
                0,
            ).label("nfe_in_count"),
            func.coalesce(
                func.sum(
                    case(
                        ((Invoice.fiscal_model == "NFE") & (Invoice.operation_type == "INBOUND"), Invoice.total_amount),
                        else_=Decimal("0.00"),
                    )
                ),
                Decimal("0.00"),
            ).label("nfe_in_amount"),
            func.coalesce(func.sum(case((Invoice.fiscal_model == "NFSE", 1), else_=0)), 0).label("nfse_count"),
            func.coalesce(
                func.sum(case((Invoice.fiscal_model == "NFSE", Invoice.total_amount), else_=Decimal("0.00"))),
                Decimal("0.00"),
            ).label("nfse_amount"),
        ).where(*filters)

        row = (await self.session.execute(stmt)).mappings().one()
        return {
            "total_count": int(row["total_count"]),
            "total_amount": Decimal(row["total_amount"]),
            "inbound_count": int(row["inbound_count"]),
            "inbound_amount": Decimal(row["inbound_amount"]),
            "outbound_count": int(row["outbound_count"]),
            "outbound_amount": Decimal(row["outbound_amount"]),
            "nfe_out_count": int(row["nfe_out_count"]),
            "nfe_out_amount": Decimal(row["nfe_out_amount"]),
            "nfe_in_count": int(row["nfe_in_count"]),
            "nfe_in_amount": Decimal(row["nfe_in_amount"]),
            "nfse_count": int(row["nfse_count"]),
            "nfse_amount": Decimal(row["nfse_amount"]),
        }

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
    """Return Monday..Sunday bounds for the reference date in BRT (UTC-3)."""
    ref = reference or datetime.now(BRT).date()
    start = ref - timedelta(days=ref.weekday())
    end = start + timedelta(days=6)
    return start, end


def resolve_period_preset_bounds(
    preset: str, reference: date | None = None
) -> tuple[datetime, datetime, str]:
    """Resolve a quick period preset into UTC [start, end_exclusive) bounds and a pt-BR label."""
    today = reference or datetime.now(BRT).date()
    if preset == "LAST_7_DAYS":
        start_date = today - timedelta(days=6)
        end_date = today
        prefix = "Últimos 7 dias"
    elif preset == "LAST_14_DAYS":
        start_date = today - timedelta(days=13)
        end_date = today
        prefix = "Últimos 14 dias"
    else:
        raise ValueError(f"Período inválido: {preset}")

    start_utc = datetime.combine(start_date, time.min, tzinfo=BRT).astimezone(UTC)
    end_excl_utc = datetime.combine(end_date + timedelta(days=1), time.min, tzinfo=BRT).astimezone(
        UTC
    )
    label = f"{prefix} ({start_date.strftime('%d/%m/%Y')} a {end_date.strftime('%d/%m/%Y')})"
    return start_utc, end_excl_utc, label
