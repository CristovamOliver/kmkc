from datetime import datetime
from decimal import Decimal
from uuid import UUID

from pydantic import BaseModel


class ClientInvoiceItemOut(BaseModel):
    """Explicit invoice row associated with a client, including invoiced and received amounts."""

    invoice_id: UUID
    party_id: UUID
    legal_name: str
    document_type: str
    document_number: str
    fiscal_model: str
    invoice_number: str
    operation_type: str
    status: str
    total_amount: Decimal
    receivable_percentage: Decimal
    receivable_amount: Decimal
    received_amount: Decimal
    pending_receivable_amount: Decimal
    has_pdf: bool
    created_at: datetime
    issue_date: datetime


class ClientsOverviewKpiOut(BaseModel):
    """Aggregated KPIs across all matching clients and invoices."""

    total_clients: int
    total_invoices: int
    total_invoices_amount: Decimal
    total_received_amount: Decimal
    pending_receivable_amount: Decimal


class ClientOptionOut(BaseModel):
    """Distinct client option available for per-client report export."""

    party_id: UUID
    legal_name: str
    document_type: str
    document_number: str
    invoice_count: int


class ClientsListOut(BaseModel):
    """Paginated list of explicit client invoices with consolidated summary KPIs."""

    kpis: ClientsOverviewKpiOut
    items: list[ClientInvoiceItemOut]
    total: int
    page: int
    page_size: int
    total_pages: int
