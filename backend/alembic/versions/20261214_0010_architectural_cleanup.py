"""Architectural cleanup: fix 60MB check, drop company_units/departments/operation_type/cancelled/csv, add hot-path indexes.

Revision ID: 20261214_0010
Revises: 20261213_0009
Create Date: 2026-12-14 14:00:00.000000
"""

from typing import Sequence, Union

from alembic import op

revision: str = "20261214_0010"
down_revision: Union[str, None] = "20261213_0009"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # 1. Preserve any legacy CANCELLED invoices as soft-deleted PENDING rows before tightening constraints
    op.execute(
        """
        UPDATE invoices
        SET deleted_at = COALESCE(deleted_at, cancelled_at, NOW()),
            status = 'PENDING'
        WHERE status = 'CANCELLED';
        """
    )
    op.execute(
        """
        UPDATE invoice_status_history
        SET previous_status = 'PENDING'
        WHERE previous_status = 'CANCELLED';
        """
    )
    op.execute(
        """
        UPDATE invoice_status_history
        SET new_status = 'PENDING'
        WHERE new_status = 'CANCELLED';
        """
    )

    # 2. Rename obsolete invoices:cancel permission to invoices:delete preserving existing grants
    op.execute(
        """
        UPDATE permissions
        SET code = 'invoices:delete',
            name = 'Excluir notas fiscais',
            description = 'Permite excluir notas fiscais registradas'
        WHERE code = 'invoices:cancel'
          AND NOT EXISTS (SELECT 1 FROM permissions WHERE code = 'invoices:delete');
        """
    )

    # 3. Fix CRITICAL 10MB vs 60MB upload size check constraint & drop write-only extracted_payload
    op.execute("ALTER TABLE invoice_files DROP CONSTRAINT IF EXISTS chk_invoice_files_size;")
    op.execute(
        """
        ALTER TABLE invoice_files
        ADD CONSTRAINT chk_invoice_files_size
        CHECK (file_size_bytes > 0 AND file_size_bytes <= 62914560);
        """
    )
    op.execute("ALTER TABLE invoice_files DROP COLUMN IF EXISTS extracted_payload;")

    # 4. Clean up invoices: partial access_key unique index, drop obsolete columns/constraints, add hot-path indexes
    op.execute("ALTER TABLE invoices DROP CONSTRAINT IF EXISTS uq_invoices_access_key;")
    op.execute(
        """
        CREATE UNIQUE INDEX IF NOT EXISTS uq_invoices_access_key_active
        ON invoices (access_key)
        WHERE deleted_at IS NULL AND access_key IS NOT NULL;
        """
    )
    op.execute("ALTER TABLE invoices DROP CONSTRAINT IF EXISTS chk_invoices_operation_type;")
    op.execute("ALTER TABLE invoices DROP CONSTRAINT IF EXISTS chk_invoices_status;")
    op.execute("ALTER TABLE invoices DROP CONSTRAINT IF EXISTS chk_invoices_cancelled_consistency;")
    op.execute("ALTER TABLE invoices DROP CONSTRAINT IF EXISTS fk_invoices_unit;")
    op.execute("DROP INDEX IF EXISTS idx_invoices_unit_competence_status;")
    op.execute("DROP INDEX IF EXISTS idx_invoices_number_prefix;")

    op.execute("ALTER TABLE invoices DROP COLUMN IF EXISTS unit_id;")
    op.execute("ALTER TABLE invoices DROP COLUMN IF EXISTS operation_type;")
    op.execute("ALTER TABLE invoices DROP COLUMN IF EXISTS cancelled_at;")
    op.execute("ALTER TABLE invoices DROP COLUMN IF EXISTS cancellation_reason;")
    op.execute("ALTER TABLE invoices DROP COLUMN IF EXISTS verification_code;")
    op.execute("ALTER TABLE invoices DROP COLUMN IF EXISTS notes;")

    op.execute(
        """
        ALTER TABLE invoices
        ADD CONSTRAINT chk_invoices_status
        CHECK (status IN ('PAID', 'PENDING'));
        """
    )
    op.execute(
        """
        CREATE INDEX IF NOT EXISTS idx_invoices_competence_status
        ON invoices (competence_month DESC, status)
        WHERE deleted_at IS NULL;
        """
    )
    op.execute(
        """
        CREATE INDEX IF NOT EXISTS idx_invoices_created_at_active
        ON invoices (created_at DESC)
        WHERE deleted_at IS NULL;
        """
    )

    # 5. Tighten invoice_status_history constraints (PAID / PENDING only)
    op.execute("ALTER TABLE invoice_status_history DROP CONSTRAINT IF EXISTS chk_invoice_status_history_prev;")
    op.execute("ALTER TABLE invoice_status_history DROP CONSTRAINT IF EXISTS chk_invoice_status_history_prev_status;")
    op.execute("ALTER TABLE invoice_status_history DROP CONSTRAINT IF EXISTS chk_invoice_status_history_new;")
    op.execute("ALTER TABLE invoice_status_history DROP CONSTRAINT IF EXISTS chk_invoice_status_history_new_status;")
    op.execute(
        """
        ALTER TABLE invoice_status_history
        ADD CONSTRAINT chk_invoice_status_history_prev_status
        CHECK (previous_status IS NULL OR previous_status IN ('PAID', 'PENDING'));
        """
    )
    op.execute(
        """
        ALTER TABLE invoice_status_history
        ADD CONSTRAINT chk_invoice_status_history_new_status
        CHECK (new_status IN ('PAID', 'PENDING'));
        """
    )

    # 6. Drop write-only column state_registration from fiscal_parties
    op.execute("ALTER TABLE fiscal_parties DROP COLUMN IF EXISTS state_registration;")

    # 7. Clean up fiscal_reports: drop CSV/template_type/unit_id, allow nullable competence_month, fix default & stale index
    op.execute("DELETE FROM fiscal_reports WHERE export_format = 'CSV';")
    op.execute("ALTER TABLE fiscal_reports DROP CONSTRAINT IF EXISTS chk_fiscal_reports_template;")
    op.execute("ALTER TABLE fiscal_reports DROP CONSTRAINT IF EXISTS chk_fiscal_reports_format;")
    op.execute("ALTER TABLE fiscal_reports DROP CONSTRAINT IF EXISTS chk_fiscal_reports_competence_first_day;")
    op.execute("ALTER TABLE fiscal_reports DROP CONSTRAINT IF EXISTS fk_fiscal_reports_unit;")
    op.execute("DROP INDEX IF EXISTS idx_fiscal_reports_unit_created;")

    op.execute("ALTER TABLE fiscal_reports DROP COLUMN IF EXISTS unit_id;")
    op.execute("ALTER TABLE fiscal_reports DROP COLUMN IF EXISTS template_type;")
    op.execute("ALTER TABLE fiscal_reports DROP COLUMN IF EXISTS include_csv;")

    op.execute("ALTER TABLE fiscal_reports ALTER COLUMN competence_month DROP NOT NULL;")
    op.execute("ALTER TABLE fiscal_reports ALTER COLUMN status SET DEFAULT 'PENDING';")
    op.execute(
        """
        ALTER TABLE fiscal_reports
        ADD CONSTRAINT chk_fiscal_reports_competence_first_day
        CHECK (competence_month IS NULL OR EXTRACT(DAY FROM competence_month) = 1);
        """
    )
    op.execute(
        """
        ALTER TABLE fiscal_reports
        ADD CONSTRAINT chk_fiscal_reports_format
        CHECK (export_format IN ('XLSX', 'ZIP', 'PDF'));
        """
    )
    op.execute(
        """
        CREATE INDEX IF NOT EXISTS idx_fiscal_reports_stale_processing
        ON fiscal_reports (started_at)
        WHERE status = 'PROCESSING';
        """
    )

    # 8. Clean up users, roles, user_permissions, and drop departments & company_units tables
    op.execute("ALTER TABLE users DROP CONSTRAINT IF EXISTS fk_users_department;")
    op.execute("ALTER TABLE users DROP CONSTRAINT IF EXISTS fk_users_unit;")
    op.execute("ALTER TABLE users DROP COLUMN IF EXISTS department_id;")
    op.execute("ALTER TABLE users DROP COLUMN IF EXISTS unit_id;")

    op.execute("DROP TRIGGER IF EXISTS trg_departments_updated_at ON departments;")
    op.execute("DROP TABLE IF EXISTS departments CASCADE;")

    op.execute("DROP TRIGGER IF EXISTS trg_company_units_updated_at ON company_units;")
    op.execute("DROP TABLE IF EXISTS company_units CASCADE;")

    op.execute("DROP TRIGGER IF EXISTS trg_user_permissions_updated_at ON user_permissions;")
    op.execute("ALTER TABLE user_permissions DROP COLUMN IF EXISTS updated_at;")

    op.execute("ALTER TABLE roles DROP COLUMN IF EXISTS is_system;")

    # 9. Add missing index for notifications feed ordered by created_at DESC
    op.execute(
        """
        CREATE INDEX IF NOT EXISTS idx_notifications_user_created
        ON notifications (user_id, created_at DESC);
        """
    )


def downgrade() -> None:
    raise NotImplementedError(
        "Downgrade is not supported for destructive architectural cleanup migration 20261214_0010."
    )
