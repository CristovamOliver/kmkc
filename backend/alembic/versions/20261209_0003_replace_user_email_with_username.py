"""Replace users.email with users.username (ASCII A-Z only, max 20 chars).

Revision ID: 20261209_0003
Revises: 20261209_0002
Create Date: 2026-12-09 11:48:00
"""
from typing import Sequence, Union

from alembic import op

revision: str = "20261209_0003"
down_revision: Union[str, None] = "20261209_0002"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.execute("ALTER TABLE users DROP CONSTRAINT IF EXISTS chk_users_email_format;")
    op.execute("ALTER TABLE users DROP CONSTRAINT IF EXISTS chk_users_email_lowercase;")
    op.execute("ALTER TABLE users DROP CONSTRAINT IF EXISTS uq_users_email;")
    op.execute("ALTER TABLE users RENAME COLUMN email TO username;")
    op.execute(
        """
        UPDATE users
        SET username = LEFT(
            COALESCE(
                NULLIF(REGEXP_REPLACE(SPLIT_PART(username, '@', 1), '[^A-Za-z]', '', 'g'), ''),
                'usuario'
            ),
            20
        );
        """
    )
    op.execute("ALTER TABLE users ALTER COLUMN username TYPE VARCHAR(20);")
    op.execute(
        """
        ALTER TABLE users
            ADD CONSTRAINT chk_users_username_format
            CHECK (username ~ '^[A-Za-z]{2,20}$');
        """
    )
    op.execute("CREATE UNIQUE INDEX uq_users_username_lower ON users (LOWER(username));")


def downgrade() -> None:
    op.execute("DROP INDEX IF EXISTS uq_users_username_lower;")
    op.execute("ALTER TABLE users DROP CONSTRAINT IF EXISTS chk_users_username_format;")
    op.execute("ALTER TABLE users ALTER COLUMN username TYPE VARCHAR(255);")
    op.execute(
        """
        UPDATE users
        SET username = LOWER(username) || '@kmkctransportes.com.br'
        WHERE POSITION('@' IN username) = 0;
        """
    )
    op.execute("ALTER TABLE users RENAME COLUMN username TO email;")
    op.execute("ALTER TABLE users ADD CONSTRAINT uq_users_email UNIQUE (email);")
    op.execute(
        "ALTER TABLE users ADD CONSTRAINT chk_users_email_lowercase CHECK (email = LOWER(email));"
    )
    op.execute(
        """
        ALTER TABLE users
            ADD CONSTRAINT chk_users_email_format
            CHECK (email ~* '^[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\\.[A-Za-z]{2,}$');
        """
    )
