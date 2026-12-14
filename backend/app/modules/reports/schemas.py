from datetime import date, datetime
from decimal import Decimal
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, Field


class ReportsSummaryOut(BaseModel):
    """Summary KPIs for the Reports screen."""

    competence_month: date | None = None
    period_label: str | None = None
    total_amount: Decimal
    total_count: int


class ReportGenerateIn(BaseModel):
    """Payload to generate and persist a fiscal report or accounting ZIP package."""

    title: str = Field(default="Fechamento_Fiscal", min_length=3, max_length=200)
    competence_month: date | None = None
    period_preset: Literal["LAST_7_DAYS", "LAST_14_DAYS"] | None = None
    status_filter: Literal["PAID", "PENDING", "ALL"] = "ALL"
    party_id: UUID | None = None
    include_xml: bool = True
    include_pdf: bool = True
    include_xlsx: bool = False
    include_summary_pdf: bool = False


ReportStatus = Literal["PENDING", "PROCESSING", "COMPLETED", "FAILED"]


class FiscalReportOut(BaseModel):
    """Persisted report job status entry."""

    id: UUID
    title: str
    export_format: Literal["XLSX", "ZIP", "PDF"]
    status: ReportStatus
    competence_month: date | None = None
    total_invoices: int
    total_amount: Decimal
    file_size_bytes: int
    error_message: str | None = None
    generated_by_name: str
    started_at: datetime | None = None
    completed_at: datetime | None = None
    created_at: datetime
