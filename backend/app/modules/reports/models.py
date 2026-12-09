from datetime import UTC, date, datetime
from decimal import Decimal
from typing import Any
from uuid import UUID, uuid4

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    Date,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    JSON,
    Numeric,
    String,
    Uuid,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base
from app.modules.users.models import User


def utcnow() -> datetime:
    """Return timezone-aware UTC timestamp."""
    return datetime.now(UTC)


class FiscalReport(Base):
    """Persisted accounting export / fiscal report job and history."""

    __tablename__ = "fiscal_reports"
    __table_args__ = (
        CheckConstraint(
            "template_type IN ('GENERAL_CSV', 'ACCOUNTING_ZIP', 'PENDING_AUDIT_PDF', 'CUSTOM_EXPORT')",
            name="template",
        ),
        CheckConstraint("export_format IN ('CSV', 'XLSX', 'ZIP', 'PDF')", name="format"),
        CheckConstraint(
            "status IN ('PENDING', 'PROCESSING', 'COMPLETED', 'FAILED')",
            name="status",
        ),
        CheckConstraint(
            "total_invoices >= 0 AND total_amount >= 0 AND file_size_bytes >= 0",
            name="totals",
        ),
        CheckConstraint("attempts >= 0", name="attempts_non_negative"),
        Index("idx_fiscal_reports_unit_created", "unit_id", "created_at"),
        Index(
            "idx_fiscal_reports_pending_queue",
            "created_at",
            postgresql_where=text("status = 'PENDING'"),
        ),
    )

    id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid4)
    unit_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("company_units.id", ondelete="RESTRICT", onupdate="CASCADE"),
        nullable=False,
    )
    generated_by: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="RESTRICT", onupdate="CASCADE"),
        nullable=False,
    )
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    template_type: Mapped[str] = mapped_column(String(40), nullable=False)
    export_format: Mapped[str] = mapped_column(String(20), nullable=False)
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="PENDING")
    competence_month: Mapped[date] = mapped_column(Date, nullable=False)
    filters_applied: Mapped[dict[str, Any]] = mapped_column(
        JSON().with_variant(JSONB(), "postgresql"), nullable=False, default=dict
    )
    include_xml: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    include_pdf: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    include_csv: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    include_xlsx: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    include_summary_pdf: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    total_invoices: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    total_amount: Mapped[Decimal] = mapped_column(Numeric(15, 2), nullable=False, default=0)
    storage_path: Mapped[str | None] = mapped_column(String(500), nullable=True)
    file_size_bytes: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    error_message: Mapped[str | None] = mapped_column(String(500), nullable=True)
    attempts: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utcnow
    )

    generator: Mapped["User"] = relationship()
