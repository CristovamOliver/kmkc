"""Remove unused password_reset_tokens table after disabling self-service password reset.

Revision ID: 20261209_0002
Revises: 20261207_0001
Create Date: 2026-12-09 11:40:00
"""
from typing import Sequence, Union

from alembic import op

revision: str = "20261209_0002"
down_revision: Union[str, None] = "20261207_0001"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.execute("DROP TABLE IF EXISTS password_reset_tokens CASCADE;")


def downgrade() -> None:
    op.execute(
        """
        CREATE TABLE password_reset_tokens (
            id          UUID PRIMARY KEY DEFAULT gen_random_uuid(),
            user_id     UUID        NOT NULL,
            token_hash  CHAR(64)    NOT NULL,
            expires_at  TIMESTAMPTZ NOT NULL,
            used_at     TIMESTAMPTZ,
            created_at  TIMESTAMPTZ NOT NULL DEFAULT NOW(),
            CONSTRAINT uq_password_reset_tokens_hash UNIQUE (token_hash),
            CONSTRAINT fk_password_reset_tokens_user
                FOREIGN KEY (user_id) REFERENCES users (id)
                ON DELETE CASCADE ON UPDATE CASCADE
        );
        """
    )
    op.execute(
        """
        CREATE INDEX idx_password_reset_tokens_user_active
            ON password_reset_tokens (user_id, expires_at)
            WHERE used_at IS NULL;
        """
    )
