"""Add super_admin role support and users.must_change_password flag.

Revision ID: 20261209_0008
Revises: 20261209_0007
Create Date: 2026-12-09 19:26:00
"""
from typing import Sequence, Union

from alembic import op

revision: str = "20261209_0008"
down_revision: Union[str, None] = "20261209_0007"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.execute("ALTER TABLE roles DROP CONSTRAINT IF EXISTS chk_roles_code")
    op.execute(
        "ALTER TABLE roles ADD CONSTRAINT chk_roles_code CHECK (code IN ('super_admin', 'admin', 'user'))"
    )
    op.execute(
        "ALTER TABLE users ADD COLUMN IF NOT EXISTS must_change_password BOOLEAN NOT NULL DEFAULT FALSE"
    )


def downgrade() -> None:
    op.execute("ALTER TABLE users DROP COLUMN IF EXISTS must_change_password")
    op.execute("ALTER TABLE roles DROP CONSTRAINT IF EXISTS chk_roles_code")
    op.execute(
        "ALTER TABLE roles ADD CONSTRAINT chk_roles_code CHECK (code IN ('admin', 'user'))"
    )
