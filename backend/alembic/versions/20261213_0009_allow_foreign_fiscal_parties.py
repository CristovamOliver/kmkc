"""Allow foreign/unregistered fiscal parties (EXT) without Brazilian CPF/CNPJ.

Revision ID: 20261213_0009
Revises: 20261209_0008
Create Date: 2026-12-13 10:52:00
"""
from typing import Sequence, Union

from alembic import op

revision: str = "20261213_0009"
down_revision: Union[str, None] = "20261209_0008"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.execute("ALTER TABLE fiscal_parties DROP CONSTRAINT IF EXISTS chk_fiscal_parties_doc_type")
    op.execute(
        "ALTER TABLE fiscal_parties ADD CONSTRAINT chk_fiscal_parties_doc_type "
        "CHECK (document_type IN ('CNPJ', 'CPF', 'EXT'))"
    )
    op.execute("ALTER TABLE fiscal_parties DROP CONSTRAINT IF EXISTS chk_fiscal_parties_doc_digits")
    op.execute(
        """
        ALTER TABLE fiscal_parties ADD CONSTRAINT chk_fiscal_parties_doc_digits CHECK (
            (document_type = 'CNPJ' AND document_number ~ '^[0-9]{14}$') OR
            (document_type = 'CPF'  AND document_number ~ '^[0-9]{11}$') OR
            (document_type = 'EXT'  AND document_number ~ '^EX[0-9A-F]{12}$')
        )
        """
    )


def downgrade() -> None:
    op.execute("ALTER TABLE fiscal_parties DROP CONSTRAINT IF EXISTS chk_fiscal_parties_doc_digits")
    op.execute(
        """
        ALTER TABLE fiscal_parties ADD CONSTRAINT chk_fiscal_parties_doc_digits CHECK (
            (document_type = 'CNPJ' AND document_number ~ '^[0-9]{14}$') OR
            (document_type = 'CPF'  AND document_number ~ '^[0-9]{11}$')
        )
        """
    )
    op.execute("ALTER TABLE fiscal_parties DROP CONSTRAINT IF EXISTS chk_fiscal_parties_doc_type")
    op.execute(
        "ALTER TABLE fiscal_parties ADD CONSTRAINT chk_fiscal_parties_doc_type "
        "CHECK (document_type IN ('CNPJ', 'CPF'))"
    )
