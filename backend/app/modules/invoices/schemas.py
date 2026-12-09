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
    receivable_percentage: Decimal = Decimal("5.00")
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


class InvoiceUpdateIn(BaseModel):
    """Request to update editable fiscal metadata on an active invoice."""

    fiscal_model: FiscalModel | None = None
    operation_type: OperationType | None = None
    invoice_number: str | None = Field(default=None, min_length=1, max_length=20)
    series: str | None = Field(default=None, min_length=1, max_length=10)
    issuer_document: str | None = Field(default=None, max_length=20)
    issuer_name: str | None = Field(default=None, max_length=200)
    recipient_document: str | None = Field(default=None, max_length=20)
    recipient_name: str | None = Field(default=None, max_length=200)
    access_key: str | None = Field(default=None, max_length=60)
    issue_date: datetime | None = None
    created_at: datetime | None = None
    total_amount: Decimal | None = Field(default=None, ge=0)
    receivable_percentage: Decimal | None = Field(default=None, ge=0, le=100)
    operation_nature: str | None = Field(default=None, max_length=200)
    notes: str | None = Field(default=None, max_length=2000)


class BatchInvoiceItemMetadataIn(BaseModel):
    """Optional per-file overrides when uploading multiple invoices in a batch."""

    operation_type: OperationType | None = None
    fiscal_model: FiscalModel | None = None
    invoice_number: str | None = None
    series: str | None = None
    issuer_document: str | None = None
    issuer_name: str | None = None
    recipient_document: str | None = None
    recipient_name: str | None = None
    access_key: str | None = None
    issue_date: datetime | None = None
    operation_nature: str | None = None
    total_amount: Decimal | None = None
    receivable_percentage: Decimal | None = Field(default=None, ge=0, le=100)
    initial_status: Literal["PAID", "PENDING"] | None = None
    notes: str | None = None


class BatchInvoiceItemResultOut(BaseModel):
    """Outcome for a single file inside a batch invoice upload."""

    index: int
    filename: str
    success: bool
    invoice: InvoiceDetailOut | None = None
    error: str | None = None


class BatchInvoiceUploadOut(BaseModel):
    """Aggregated response for a multi-file invoice upload batch."""

    total: int
    succeeded: int
    failed: int
    results: list[BatchInvoiceItemResultOut]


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
