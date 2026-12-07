from datetime import date, datetime
from decimal import Decimal
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field

from app.modules.fiscal_parties.schemas import FiscalPartyOut

InvoiceStatus = Literal["PAID", "PENDING", "CANCELLED"]
FiscalModel = Literal["NFE", "NFSE"]
OperationType = Literal["INBOUND", "OUTBOUND"]


class InvoiceFileOut(BaseModel):
    """Attached PDF or XML metadata."""

    model_config = ConfigDict(from_attributes=True)

    id: UUID
    file_type: Literal["PDF", "XML"]
    original_filename: str
    mime_type: str
    file_size_bytes: int
    extraction_status: str
    created_at: datetime


class InvoiceStatusHistoryOut(BaseModel):
    """Audit entry for invoice status change."""

    id: UUID
    previous_status: InvoiceStatus | None = None
    new_status: InvoiceStatus
    changed_by_name: str
    reason: str | None = None
    created_at: datetime


class InvoiceOut(BaseModel):
    """Invoice list and detail output contract."""

    id: UUID
    fiscal_model: FiscalModel
    operation_type: OperationType
    status: InvoiceStatus
    invoice_number: str
    series: str
    access_key: str | None = None
    verification_code: str | None = None
    issue_date: datetime
    competence_month: date
    operation_nature: str | None = None
    total_amount: Decimal
    notes: str | None = None
    paid_at: datetime | None = None
    cancelled_at: datetime | None = None
    cancellation_reason: str | None = None
    issuer: FiscalPartyOut
    recipient: FiscalPartyOut | None = None
    files: list[InvoiceFileOut]
    uploaded_by_name: str
    created_at: datetime


class InvoiceDetailOut(InvoiceOut):
    """Detailed invoice contract including immutable status audit trail."""

    status_history: list[InvoiceStatusHistoryOut]


class InvoiceParsePreviewOut(BaseModel):
    """Preview of automatically extracted metadata from an uploaded PDF/XML."""

    file_type: Literal["PDF", "XML"]
    extraction_status: str
    fiscal_model: FiscalModel | None = None
    operation_type: OperationType | None = None
    invoice_number: str | None = None
    series: str | None = None
    access_key: str | None = None
    verification_code: str | None = None
    issue_date: datetime | None = None
    operation_nature: str | None = None
    total_amount: Decimal | None = None
    issuer_document: str | None = None
    issuer_name: str | None = None
    recipient_document: str | None = None
    recipient_name: str | None = None


class InvoiceStatusUpdateIn(BaseModel):
    """Request to transition an invoice status (PAID, PENDING, CANCELLED)."""

    status: InvoiceStatus
    reason: str | None = Field(default=None, max_length=500)


class DashboardKpiOut(BaseModel):
    """Operational KPIs for dashboard."""

    inbound_count: int
    outbound_count: int
    pending_count: int
    paid_count: int
    cancelled_count: int
    inbound_week_delta: int
    paid_amount: Decimal
    pending_amount: Decimal


class WeeklyVolumePointOut(BaseModel):
    """Daily bar chart bucket for weekly invoice volume."""

    day_label: str
    date: date
    inbound_count: int
    outbound_count: int


class DashboardOut(BaseModel):
    """Aggregated payload for the Dashboard screen."""

    period_start: date
    period_end: date
    kpis: DashboardKpiOut
    weekly_volume: list[WeeklyVolumePointOut]
    recent_invoices: list[InvoiceOut]
