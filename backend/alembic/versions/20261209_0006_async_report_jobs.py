"""Add async worker job queue state columns to fiscal_reports.

Revision ID: 20261209_0006
Revises: 20261209_0005
Create Date: 2026-12-09 15:15:00
"""
from typing import Sequence, Union

from alembic import op

revision: str = "20261209_0006"
down_revision: Union[str, None] = "20261209_0005"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.execute(
        """
        ALTER TABLE fiscal_reports
            ADD COLUMN status VARCHAR(20) NOT NULL DEFAULT 'COMPLETED',
            ADD COLUMN include_xlsx BOOLEAN NOT NULL DEFAULT FALSE,
            ADD COLUMN include_summary_pdf BOOLEAN NOT NULL DEFAULT FALSE,
            ADD COLUMN error_message VARCHAR(500),
            ADD COLUMN attempts INTEGER NOT NULL DEFAULT 0,
            ADD COLUMN started_at TIMESTAMPTZ,
            ADD COLUMN completed_at TIMESTAMPTZ;
        """
    )
    op.execute("ALTER TABLE fiscal_reports ALTER COLUMN storage_path DROP NOT NULL;")
    op.execute("ALTER TABLE fiscal_reports ALTER COLUMN file_size_bytes SET DEFAULT 0;")
    op.execute(
        """
        UPDATE fiscal_reports
        SET completed_at = created_at
        WHERE status = 'COMPLETED' AND completed_at IS NULL;
        """
    )
    op.execute(
        """
        ALTER TABLE fiscal_reports
            ADD CONSTRAINT chk_fiscal_reports_status
            CHECK (status IN ('PENDING', 'PROCESSING', 'COMPLETED', 'FAILED'));
        """
    )
    op.execute(
        """
        ALTER TABLE fiscal_reports
            ADD CONSTRAINT chk_fiscal_reports_attempts_non_negative
            CHECK (attempts >= 0);
        """
    )
    op.execute(
        """
        CREATE INDEX idx_fiscal_reports_pending_queue
            ON fiscal_reports (created_at ASC)
            WHERE status = 'PENDING';
        """
    )


def downgrade() -> None:
    op.execute("DROP INDEX IF EXISTS idx_fiscal_reports_pending_queue;")
    op.execute(
        "ALTER TABLE fiscal_reports DROP CONSTRAINT IF EXISTS chk_fiscal_reports_attempts_non_negative;"
    )
    op.execute("ALTER TABLE fiscal_reports DROP CONSTRAINT IF EXISTS chk_fiscal_reports_status;")
    op.execute("DELETE FROM fiscal_reports WHERE storage_path IS NULL;")
    op.execute("ALTER TABLE fiscal_reports ALTER COLUMN storage_path SET NOT NULL;")
    op.execute(
        """
        ALTER TABLE fiscal_reports
            DROP COLUMN IF EXISTS completed_at,
            DROP COLUMN IF EXISTS started_at,
            DROP COLUMN IF EXISTS attempts,
            DROP COLUMN IF EXISTS error_message,
            DROP COLUMN IF EXISTS include_summary_pdf,
            DROP COLUMN IF EXISTS include_xlsx,
            DROP COLUMN IF EXISTS status;
        """
    )
