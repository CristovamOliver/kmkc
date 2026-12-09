"""Add editable receivable_percentage column to invoices (default 5.00%).

Revision ID: 20261209_0004
Revises: 20261209_0003
Create Date: 2026-12-09 12:00:00
"""
from typing import Sequence, Union

from alembic import op

revision: str = "20261209_0004"
down_revision: Union[str, None] = "20261209_0003"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.execute(
        """
        ALTER TABLE invoices
            ADD COLUMN receivable_percentage NUMERIC(5, 2) NOT NULL DEFAULT 5.00;
        """
    )
    op.execute(
        """
        ALTER TABLE invoices
            ADD CONSTRAINT chk_invoices_receivable_percentage_range
            CHECK (receivable_percentage >= 0 AND receivable_percentage <= 100);
        """
    )


def downgrade() -> None:
    op.execute(
        "ALTER TABLE invoices DROP CONSTRAINT IF EXISTS chk_invoices_receivable_percentage_range;"
    )
    op.execute("ALTER TABLE invoices DROP COLUMN IF EXISTS receivable_percentage;")
