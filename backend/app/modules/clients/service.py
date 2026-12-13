import math
import re
from datetime import UTC, date, datetime
from decimal import ROUND_HALF_UP, Decimal
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.modules.clients.schemas import (
    ClientInvoiceItemOut,
    ClientOptionOut,
    ClientsListOut,
    ClientsOverviewKpiOut,
)
from app.modules.fiscal_parties.repository import (
    client_group_key,
    is_synthetic_document,
    normalize_client_display_name,
)
from app.modules.invoices.models import Invoice
from app.modules.invoices.repository import resolve_period_preset_bounds

DEFAULT_RECEIVABLE_PERCENTAGE = Decimal("5.00")


def _calculate_receivable(amount: Decimal, percentage: Decimal | None) -> Decimal:
    pct = Decimal(percentage) if percentage is not None else DEFAULT_RECEIVABLE_PERCENTAGE
    return (Decimal(amount) * pct / Decimal("100")).quantize(
        Decimal("0.01"), rounding=ROUND_HALF_UP
    )


class ClientService:
    """List explicit active invoices with client details and consolidated KPIs."""

    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def list_client_options(self, unit_id: UUID) -> list[ClientOptionOut]:
        """Return distinct active clients grouped by normalized full name (ignoring trailing numbers)."""
        stmt = (
            select(Invoice)
            .where(
                Invoice.deleted_at.is_(None),
                Invoice.unit_id == unit_id,
                Invoice.status != "CANCELLED",
            )
            .options(
                selectinload(Invoice.issuer),
                selectinload(Invoice.recipient),
            )
        )
        invoices = list((await self.session.execute(stmt)).scalars().all())
        grouped: dict[str, dict[str, object]] = {}
        for inv in invoices:
            party = inv.recipient or inv.issuer
            if party is None:
                continue
            group_key = client_group_key(party.legal_name)
            display_name = normalize_client_display_name(party.legal_name) or party.legal_name
            has_real_doc = not is_synthetic_document(party.document_number)
            entry = grouped.get(group_key)
            if entry is None:
                grouped[group_key] = {
                    "party_id": party.id,
                    "legal_name": display_name,
                    "document_type": party.document_type,
                    "document_number": party.document_number,
                    "invoice_count": 1,
                    "_has_real_doc": has_real_doc,
                }
            else:
                entry["invoice_count"] = int(entry["invoice_count"]) + 1
                if has_real_doc and not entry["_has_real_doc"]:
                    entry["party_id"] = party.id
                    entry["document_type"] = party.document_type
                    entry["document_number"] = party.document_number
                    entry["_has_real_doc"] = True

        options = [
            ClientOptionOut(
                party_id=entry["party_id"],
                legal_name=str(entry["legal_name"]),
                document_type=str(entry["document_type"]),
                document_number=str(entry["document_number"]),
                invoice_count=int(entry["invoice_count"]),
            )
            for entry in grouped.values()
        ]
        options.sort(key=lambda item: item.legal_name.lower())
        return options

    async def list_clients(
        self,
        unit_id: UUID,
        page: int = 1,
        page_size: int = 20,
        search: str | None = None,
        operation_type: str | None = None,
        status: str | None = None,
        competence_month: date | None = None,
        period_preset: str | None = None,
        sort_by: str = "created_at",
        sort_dir: str = "desc",
    ) -> ClientsListOut:
        filters = [
            Invoice.deleted_at.is_(None),
            Invoice.unit_id == unit_id,
            Invoice.status != "CANCELLED",
        ]
        if operation_type:
            filters.append(Invoice.operation_type == operation_type)
        if status:
            filters.append(Invoice.status == status)
        if period_preset:
            created_from, created_to_excl, _ = resolve_period_preset_bounds(period_preset)
            filters.append(Invoice.created_at >= created_from)
            filters.append(Invoice.created_at < created_to_excl)
        elif competence_month:
            filters.append(Invoice.competence_month == competence_month.replace(day=1))

        stmt = (
            select(Invoice)
            .where(*filters)
            .options(
                selectinload(Invoice.issuer),
                selectinload(Invoice.recipient),
                selectinload(Invoice.files),
            )
        )
        invoices = list((await self.session.execute(stmt)).scalars().all())

        all_items: list[ClientInvoiceItemOut] = []
        for inv in invoices:
            party = inv.recipient or inv.issuer
            if party is None:
                continue

            amount = Decimal(inv.total_amount)
            pct = (
                Decimal(inv.receivable_percentage)
                if inv.receivable_percentage is not None
                else DEFAULT_RECEIVABLE_PERCENTAGE
            )
            receivable = _calculate_receivable(amount, pct)
            is_paid = inv.status == "PAID"
            is_pending = inv.status == "PENDING"

            all_items.append(
                ClientInvoiceItemOut(
                    invoice_id=inv.id,
                    party_id=party.id,
                    legal_name=party.legal_name,
                    document_type=party.document_type,
                    document_number=party.document_number,
                    fiscal_model=inv.fiscal_model,
                    invoice_number=inv.invoice_number,
                    operation_type=inv.operation_type,
                    status=inv.status,
                    total_amount=amount,
                    receivable_percentage=pct,
                    receivable_amount=receivable,
                    received_amount=receivable if is_paid else Decimal("0.00"),
                    pending_receivable_amount=receivable if is_pending else Decimal("0.00"),
                    has_pdf=any(f.file_type == "PDF" for f in inv.files),
                    created_at=inv.created_at,
                    issue_date=inv.issue_date,
                )
            )

        if search and search.strip():
            term = search.strip().lower()
            digits = re.sub(r"\D", "", search)
            all_items = [
                item
                for item in all_items
                if term in item.legal_name.lower()
                or term in item.invoice_number.lower()
                or (digits and digits in item.document_number)
                or term in item.document_number.lower()
            ]

        distinct_client_keys = {client_group_key(item.legal_name) for item in all_items}
        kpis = ClientsOverviewKpiOut(
            total_clients=len(distinct_client_keys),
            total_invoices=len(all_items),
            total_invoices_amount=sum((item.total_amount for item in all_items), Decimal("0.00")),
            total_received_amount=sum(
                (item.received_amount for item in all_items), Decimal("0.00")
            ),
            pending_receivable_amount=sum(
                (item.pending_receivable_amount for item in all_items), Decimal("0.00")
            ),
        )

        min_dt = datetime.min.replace(tzinfo=UTC)
        reverse = sort_dir == "desc"
        if sort_by == "legal_name":
            all_items.sort(
                key=lambda item: (item.legal_name.lower(), item.created_at or min_dt),
                reverse=reverse,
            )
        elif sort_by == "issue_date":
            all_items.sort(
                key=lambda item: (item.issue_date or min_dt, item.created_at or min_dt),
                reverse=reverse,
            )
        elif sort_by == "total_amount":
            all_items.sort(
                key=lambda item: (item.total_amount, item.created_at or min_dt),
                reverse=reverse,
            )
        elif sort_by == "receivable_amount":
            all_items.sort(
                key=lambda item: (item.receivable_amount, item.total_amount),
                reverse=reverse,
            )
        elif sort_by == "received_amount":
            all_items.sort(
                key=lambda item: (item.received_amount, item.total_amount),
                reverse=reverse,
            )
        elif sort_by == "status":
            all_items.sort(
                key=lambda item: (item.status, item.created_at or min_dt),
                reverse=reverse,
            )
        else:
            all_items.sort(key=lambda item: item.created_at or min_dt, reverse=reverse)

        total = len(all_items)
        total_pages = math.ceil(total / page_size) if total > 0 else 0
        start = (page - 1) * page_size
        paged_items = all_items[start : start + page_size]

        return ClientsListOut(
            kpis=kpis,
            items=paged_items,
            total=total,
            page=page,
            page_size=page_size,
            total_pages=total_pages,
        )
