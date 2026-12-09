"""Align invoices.competence_month with upload date (created_at in BRT).

Revision ID: 20261209_0007
Revises: 20261209_0006
Create Date: 2026-12-09 15:32:00
"""
from typing import Sequence, Union

from alembic import op

revision: str = "20261209_0007"
down_revision: Union[str, None] = "20261209_0006"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.execute(
        """
        UPDATE invoices
        SET competence_month = DATE_TRUNC('month', created_at AT TIME ZONE 'America/Sao_Paulo')::date;
        """
    )


def downgrade() -> None:
    op.execute(
        """
        UPDATE invoices
        SET competence_month = DATE_TRUNC('month', issue_date AT TIME ZONE 'America/Sao_Paulo')::date;
        """
    )
