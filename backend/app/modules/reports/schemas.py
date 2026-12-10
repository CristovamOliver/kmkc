from datetime import date, datetime
from decimal import Decimal
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, Field


class ModelBreakdownOut(BaseModel):
    """Composition percentage by fiscal model/operation."""

    label: str
    count: int
    percentage: float
    total_amount: Decimal


class ReportsSummaryOut(BaseModel):
    """Summary KPIs and composition breakdown for the Reports screen."""

    competence_month: date
    period_label: str | None = None
    unit_name: str
    total_amount: Decimal
    total_count: int
    inbound_amount: Decimal
    inbound_count: int
    outbound_amount: Decimal
    outbound_count: int
    composition: list[ModelBreakdownOut]


class ReportGenerateIn(BaseModel):
    """Payload to generate and persist a fiscal report or accounting ZIP package."""

    title: str = Field(default="Pacote Contábil — Matriz", min_length=3, max_length=200)
    template_type: Literal[
        "GENERAL_CSV", "ACCOUNTING_ZIP", "PENDING_AUDIT_PDF", "CUSTOM_EXPORT"
    ] = "ACCOUNTING_ZIP"
    competence_month: date | None = None
    period_preset: Literal["LAST_7_DAYS", "LAST_14_DAYS"] | None = None
    status_filter: Literal["PAID", "PENDING", "CANCELLED", "ALL"] = "ALL"
    document_filter: Literal["ALL", "NFE_INBOUND", "NFE_OUTBOUND", "NFSE"] = "ALL"
    operation_type: Literal["INBOUND", "OUTBOUND"] | None = None
    party_id: UUID | None = None
    include_xml: bool = True
    include_pdf: bool = True
    include_csv: bool = False
    include_xlsx: bool = False
    include_summary_pdf: bool = False


ReportStatus = Literal["PENDING", "PROCESSING", "COMPLETED", "FAILED"]


class FiscalReportOut(BaseModel):
    """Persisted report job status and history entry."""

    id: UUID
    title: str
    template_type: str
    export_format: Literal["CSV", "XLSX", "ZIP", "PDF"]
    status: ReportStatus
    competence_month: date
    total_invoices: int
    total_amount: Decimal
    file_size_bytes: int
    error_message: str | None = None
    generated_by_name: str
    started_at: datetime | None = None
    completed_at: datetime | None = None
    created_at: datetime


class ReportBulkDeleteIn(BaseModel):
    """Payload to remove selected reports or clear the entire unit report history."""

    report_ids: list[UUID] = Field(default_factory=list, max_length=100)
    clear_all: bool = False


class ReportBulkDeleteOut(BaseModel):
    """Summary returned after deleting one or more reports from history."""

    deleted_count: int
    message: str
