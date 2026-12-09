from datetime import UTC, date, datetime
from decimal import Decimal
from typing import Any
from uuid import UUID, uuid4

from sqlalchemy import (
    CheckConstraint,
    Date,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    JSON,
    Numeric,
    String,
    Text,
    UniqueConstraint,
    Uuid,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base
from app.modules.fiscal_parties.models import FiscalParty
from app.modules.users.models import CompanyUnit, User


def utcnow() -> datetime:
    """Return timezone-aware UTC timestamp."""
    return datetime.now(UTC)


class Invoice(Base):
    """Fiscal invoice header (NF-e / NFS-e) supporting PAID, PENDING, and CANCELLED lifecycle."""

    __tablename__ = "invoices"
    __table_args__ = (
        UniqueConstraint("access_key", name="uq_invoices_access_key"),
        CheckConstraint("fiscal_model IN ('NFE', 'NFSE')", name="fiscal_model"),
        CheckConstraint("operation_type IN ('INBOUND', 'OUTBOUND')", name="operation_type"),
        CheckConstraint("status IN ('PAID', 'PENDING', 'CANCELLED')", name="status"),
        CheckConstraint("total_amount >= 0", name="total_amount_non_negative"),
        CheckConstraint(
            "receivable_percentage >= 0 AND receivable_percentage <= 100",
            name="receivable_percentage_range",
        ),
        Index(
            "uq_invoices_natural_active",
            "issuer_id",
            "fiscal_model",
            "invoice_number",
            "series",
            unique=True,
            postgresql_where=text("deleted_at IS NULL"),
            sqlite_where=text("deleted_at IS NULL"),
        ),
        Index(
            "idx_invoices_unit_competence_status",
            "unit_id",
            "competence_month",
            "status",
            "operation_type",
            postgresql_where=text("deleted_at IS NULL"),
        ),
        Index("idx_invoices_issue_date", "issue_date", postgresql_where=text("deleted_at IS NULL")),
    )

    id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid4)
    unit_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("company_units.id", ondelete="RESTRICT", onupdate="CASCADE"),
        nullable=False,
    )
    uploaded_by: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="RESTRICT", onupdate="CASCADE"),
        nullable=False,
    )
    issuer_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("fiscal_parties.id", ondelete="RESTRICT", onupdate="CASCADE"),
        nullable=False,
    )
    recipient_id: Mapped[UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("fiscal_parties.id", ondelete="RESTRICT", onupdate="CASCADE"),
        nullable=True,
    )
    fiscal_model: Mapped[str] = mapped_column(String(10), nullable=False)
    operation_type: Mapped[str] = mapped_column(String(10), nullable=False)
    status: Mapped[str] = mapped_column(String(15), nullable=False, default="PENDING")
    invoice_number: Mapped[str] = mapped_column(String(20), nullable=False)
    series: Mapped[str] = mapped_column(String(10), nullable=False, default="1")
    access_key: Mapped[str | None] = mapped_column(String(44), nullable=True)
    verification_code: Mapped[str | None] = mapped_column(String(60), nullable=True)
    issue_date: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    competence_month: Mapped[date] = mapped_column(Date, nullable=False)
    operation_nature: Mapped[str | None] = mapped_column(String(200), nullable=True)
    total_amount: Mapped[Decimal] = mapped_column(Numeric(15, 2), nullable=False)
    receivable_percentage: Mapped[Decimal] = mapped_column(
        Numeric(5, 2), nullable=False, default=Decimal("5.00"), server_default="5.00"
    )
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    paid_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    cancelled_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    cancellation_reason: Mapped[str | None] = mapped_column(String(500), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utcnow
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utcnow, onupdate=utcnow
    )
    deleted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    unit: Mapped["CompanyUnit"] = relationship()
    uploader: Mapped["User"] = relationship()
    issuer: Mapped["FiscalParty"] = relationship(foreign_keys=[issuer_id])
    recipient: Mapped["FiscalParty | None"] = relationship(foreign_keys=[recipient_id])
    files: Mapped[list["InvoiceFile"]] = relationship(
        back_populates="invoice", cascade="all, delete-orphan"
    )
    status_history: Mapped[list["InvoiceStatusHistory"]] = relationship(
        back_populates="invoice", cascade="all, delete-orphan"
    )


class InvoiceFile(Base):
    """Attached PDF DANFE or XML file associated with an invoice."""

    __tablename__ = "invoice_files"
    __table_args__ = (
        UniqueConstraint("storage_path", name="uq_invoice_files_storage_path"),
        UniqueConstraint("invoice_id", "file_type", name="uq_invoice_files_invoice_type"),
        CheckConstraint("file_type IN ('PDF', 'XML')", name="type"),
        CheckConstraint("file_size_bytes > 0 AND file_size_bytes <= 10485760", name="size"),
        CheckConstraint(
            "extraction_status IN ('PENDING', 'EXTRACTED', 'PARTIAL', 'FAILED', 'MANUAL')",
            name="extraction_status",
        ),
    )

    id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid4)
    invoice_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("invoices.id", ondelete="CASCADE", onupdate="CASCADE"),
        nullable=False,
    )
    file_type: Mapped[str] = mapped_column(String(10), nullable=False)
    original_filename: Mapped[str] = mapped_column(String(255), nullable=False)
    storage_path: Mapped[str] = mapped_column(String(500), nullable=False)
    mime_type: Mapped[str] = mapped_column(String(100), nullable=False)
    file_size_bytes: Mapped[int] = mapped_column(Integer, nullable=False)
    sha256_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    extraction_status: Mapped[str] = mapped_column(String(20), nullable=False, default="PENDING")
    extracted_payload: Mapped[dict[str, Any] | None] = mapped_column(
        JSON().with_variant(JSONB(), "postgresql"), nullable=True
    )
    uploaded_by: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="RESTRICT", onupdate="CASCADE"),
        nullable=False,
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utcnow
    )

    invoice: Mapped["Invoice"] = relationship(back_populates="files")


class InvoiceStatusHistory(Base):
    """Immutable audit log of invoice status transitions."""

    __tablename__ = "invoice_status_history"
    __table_args__ = (
        CheckConstraint(
            "previous_status IS NULL OR previous_status IN ('PAID', 'PENDING', 'CANCELLED')",
            name="prev_status",
        ),
        CheckConstraint("new_status IN ('PAID', 'PENDING', 'CANCELLED')", name="new_status"),
        Index("idx_invoice_status_history_invoice", "invoice_id", "created_at"),
    )

    id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid4)
    invoice_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("invoices.id", ondelete="CASCADE", onupdate="CASCADE"),
        nullable=False,
    )
    previous_status: Mapped[str | None] = mapped_column(String(15), nullable=True)
    new_status: Mapped[str] = mapped_column(String(15), nullable=False)
    changed_by: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="RESTRICT", onupdate="CASCADE"),
        nullable=False,
    )
    reason: Mapped[str | None] = mapped_column(String(500), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utcnow
    )

    invoice: Mapped["Invoice"] = relationship(back_populates="status_history")
    changed_by_user: Mapped["User"] = relationship()
