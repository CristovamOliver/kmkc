"""Allow XLSX export format on fiscal_reports.

Revision ID: 20261209_0005
Revises: 20261209_0004
Create Date: 2026-12-09 12:20:00
"""
from typing import Sequence, Union

from alembic import op

revision: str = "20261209_0005"
down_revision: Union[str, None] = "20261209_0004"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.execute("ALTER TABLE fiscal_reports DROP CONSTRAINT IF EXISTS chk_fiscal_reports_format;")
    op.execute(
        """
        ALTER TABLE fiscal_reports
            ADD CONSTRAINT chk_fiscal_reports_format
            CHECK (export_format IN ('CSV', 'XLSX', 'ZIP', 'PDF'));
        """
    )


def downgrade() -> None:
    op.execute("ALTER TABLE fiscal_reports DROP CONSTRAINT IF EXISTS chk_fiscal_reports_format;")
    op.execute(
        """
        ALTER TABLE fiscal_reports
            ADD CONSTRAINT chk_fiscal_reports_format
            CHECK (export_format IN ('CSV', 'ZIP', 'PDF'));
        """
    )
