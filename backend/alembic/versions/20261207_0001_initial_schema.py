"""Initial relational schema for KMKC Notas (3FN PostgreSQL 16).

Revision ID: 20261207_0001
Revises: None
Create Date: 2026-12-07 12:40:00
"""
from typing import Sequence, Union

from alembic import op

revision: str = "20261207_0001"
down_revision: Union[str, None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    statements = [
        "CREATE EXTENSION IF NOT EXISTS pgcrypto;",
        "CREATE EXTENSION IF NOT EXISTS pg_trgm;",
        """
        CREATE OR REPLACE FUNCTION fn_set_updated_at()
        RETURNS TRIGGER AS $$
        BEGIN
            NEW.updated_at = NOW();
            RETURN NEW;
        END;
        $$ LANGUAGE plpgsql;
        """,
        """
        CREATE TABLE company_units (
            id              UUID PRIMARY KEY DEFAULT gen_random_uuid(),
            code            VARCHAR(30)  NOT NULL,
            legal_name      VARCHAR(200) NOT NULL,
            trade_name      VARCHAR(150) NOT NULL,
            cnpj            CHAR(14)     NOT NULL,
            is_headquarters BOOLEAN      NOT NULL DEFAULT TRUE,
            is_active       BOOLEAN      NOT NULL DEFAULT TRUE,
            created_at      TIMESTAMPTZ  NOT NULL DEFAULT NOW(),
            updated_at      TIMESTAMPTZ  NOT NULL DEFAULT NOW(),
            CONSTRAINT uq_company_units_code UNIQUE (code),
            CONSTRAINT uq_company_units_cnpj UNIQUE (cnpj),
            CONSTRAINT chk_company_units_cnpj_digits CHECK (cnpj ~ '^[0-9]{14}$')
        );
        """,
        """
        CREATE TRIGGER trg_company_units_updated_at
            BEFORE UPDATE ON company_units
            FOR EACH ROW EXECUTE FUNCTION fn_set_updated_at();
        """,
        """
        CREATE TABLE departments (
            id         UUID PRIMARY KEY DEFAULT gen_random_uuid(),
            code       VARCHAR(30)  NOT NULL,
            name       VARCHAR(100) NOT NULL,
            is_active  BOOLEAN      NOT NULL DEFAULT TRUE,
            created_at TIMESTAMPTZ  NOT NULL DEFAULT NOW(),
            updated_at TIMESTAMPTZ  NOT NULL DEFAULT NOW(),
            CONSTRAINT uq_departments_code UNIQUE (code),
            CONSTRAINT uq_departments_name UNIQUE (name)
        );
        """,
        """
        CREATE TRIGGER trg_departments_updated_at
            BEFORE UPDATE ON departments
            FOR EACH ROW EXECUTE FUNCTION fn_set_updated_at();
        """,
        """
        CREATE TABLE roles (
            id          UUID PRIMARY KEY DEFAULT gen_random_uuid(),
            code        VARCHAR(30)  NOT NULL,
            name        VARCHAR(60)  NOT NULL,
            description VARCHAR(255),
            is_system   BOOLEAN      NOT NULL DEFAULT TRUE,
            created_at  TIMESTAMPTZ  NOT NULL DEFAULT NOW(),
            updated_at  TIMESTAMPTZ  NOT NULL DEFAULT NOW(),
            CONSTRAINT uq_roles_code UNIQUE (code),
            CONSTRAINT chk_roles_code CHECK (code IN ('admin', 'user'))
        );
        """,
        """
        CREATE TRIGGER trg_roles_updated_at
            BEFORE UPDATE ON roles
            FOR EACH ROW EXECUTE FUNCTION fn_set_updated_at();
        """,
        """
        CREATE TABLE permissions (
            id          UUID PRIMARY KEY DEFAULT gen_random_uuid(),
            code        VARCHAR(60)  NOT NULL,
            name        VARCHAR(100) NOT NULL,
            description VARCHAR(255),
            created_at  TIMESTAMPTZ  NOT NULL DEFAULT NOW(),
            CONSTRAINT uq_permissions_code UNIQUE (code)
        );
        """,
        """
        CREATE TABLE role_permissions (
            role_id       UUID NOT NULL,
            permission_id UUID NOT NULL,
            CONSTRAINT pk_role_permissions PRIMARY KEY (role_id, permission_id),
            CONSTRAINT fk_role_permissions_role
                FOREIGN KEY (role_id) REFERENCES roles (id)
                ON DELETE CASCADE ON UPDATE CASCADE,
            CONSTRAINT fk_role_permissions_permission
                FOREIGN KEY (permission_id) REFERENCES permissions (id)
                ON DELETE CASCADE ON UPDATE CASCADE
        );
        """,
        """
        CREATE TABLE users (
            id            UUID PRIMARY KEY DEFAULT gen_random_uuid(),
            full_name     VARCHAR(150) NOT NULL,
            email         VARCHAR(255) NOT NULL,
            password_hash VARCHAR(255) NOT NULL,
            role_id       UUID         NOT NULL,
            department_id UUID,
            unit_id       UUID         NOT NULL,
            is_active     BOOLEAN      NOT NULL DEFAULT TRUE,
            last_login_at TIMESTAMPTZ,
            created_at    TIMESTAMPTZ  NOT NULL DEFAULT NOW(),
            updated_at    TIMESTAMPTZ  NOT NULL DEFAULT NOW(),
            deleted_at    TIMESTAMPTZ,
            CONSTRAINT uq_users_email UNIQUE (email),
            CONSTRAINT chk_users_email_lowercase CHECK (email = LOWER(email)),
            CONSTRAINT chk_users_email_format CHECK (email ~* '^[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\\.[A-Za-z]{2,}$'),
            CONSTRAINT fk_users_role
                FOREIGN KEY (role_id) REFERENCES roles (id)
                ON DELETE RESTRICT ON UPDATE CASCADE,
            CONSTRAINT fk_users_department
                FOREIGN KEY (department_id) REFERENCES departments (id)
                ON DELETE SET NULL ON UPDATE CASCADE,
            CONSTRAINT fk_users_unit
                FOREIGN KEY (unit_id) REFERENCES company_units (id)
                ON DELETE RESTRICT ON UPDATE CASCADE
        );
        """,
        """
        CREATE TRIGGER trg_users_updated_at
            BEFORE UPDATE ON users
            FOR EACH ROW EXECUTE FUNCTION fn_set_updated_at();
        """,
        "CREATE INDEX idx_users_active ON users (is_active, role_id) WHERE deleted_at IS NULL;",
        """
        CREATE TABLE user_permissions (
            user_id       UUID        NOT NULL,
            permission_id UUID        NOT NULL,
            granted       BOOLEAN     NOT NULL,
            granted_by    UUID,
            created_at    TIMESTAMPTZ NOT NULL DEFAULT NOW(),
            updated_at    TIMESTAMPTZ NOT NULL DEFAULT NOW(),
            CONSTRAINT pk_user_permissions PRIMARY KEY (user_id, permission_id),
            CONSTRAINT fk_user_permissions_user
                FOREIGN KEY (user_id) REFERENCES users (id)
                ON DELETE CASCADE ON UPDATE CASCADE,
            CONSTRAINT fk_user_permissions_permission
                FOREIGN KEY (permission_id) REFERENCES permissions (id)
                ON DELETE CASCADE ON UPDATE CASCADE,
            CONSTRAINT fk_user_permissions_granted_by
                FOREIGN KEY (granted_by) REFERENCES users (id)
                ON DELETE SET NULL ON UPDATE CASCADE
        );
        """,
        """
        CREATE TRIGGER trg_user_permissions_updated_at
            BEFORE UPDATE ON user_permissions
            FOR EACH ROW EXECUTE FUNCTION fn_set_updated_at();
        """,
        """
        CREATE TABLE refresh_tokens (
            id          UUID PRIMARY KEY DEFAULT gen_random_uuid(),
            user_id     UUID        NOT NULL,
            token_hash  CHAR(64)    NOT NULL,
            remember_me BOOLEAN     NOT NULL DEFAULT FALSE,
            expires_at  TIMESTAMPTZ NOT NULL,
            revoked_at  TIMESTAMPTZ,
            user_agent  VARCHAR(512),
            ip_address  INET,
            created_at  TIMESTAMPTZ NOT NULL DEFAULT NOW(),
            CONSTRAINT uq_refresh_tokens_hash UNIQUE (token_hash),
            CONSTRAINT fk_refresh_tokens_user
                FOREIGN KEY (user_id) REFERENCES users (id)
                ON DELETE CASCADE ON UPDATE CASCADE
        );
        """,
        """
        CREATE INDEX idx_refresh_tokens_user_active
            ON refresh_tokens (user_id, expires_at DESC)
            WHERE revoked_at IS NULL;
        """,
        """
        CREATE TABLE password_reset_tokens (
            id         UUID PRIMARY KEY DEFAULT gen_random_uuid(),
            user_id    UUID        NOT NULL,
            token_hash CHAR(64)    NOT NULL,
            expires_at TIMESTAMPTZ NOT NULL,
            used_at    TIMESTAMPTZ,
            created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
            CONSTRAINT uq_password_reset_tokens_hash UNIQUE (token_hash),
            CONSTRAINT fk_password_reset_tokens_user
                FOREIGN KEY (user_id) REFERENCES users (id)
                ON DELETE CASCADE ON UPDATE CASCADE
        );
        """,
        """
        CREATE INDEX idx_password_reset_tokens_user_active
            ON password_reset_tokens (user_id, expires_at DESC)
            WHERE used_at IS NULL;
        """,
        """
        CREATE TABLE fiscal_parties (
            id                 UUID PRIMARY KEY DEFAULT gen_random_uuid(),
            document_type      VARCHAR(4)   NOT NULL,
            document_number    VARCHAR(14)  NOT NULL,
            legal_name         VARCHAR(200) NOT NULL,
            trade_name         VARCHAR(150),
            state_registration VARCHAR(30),
            city               VARCHAR(100),
            state              CHAR(2),
            created_at         TIMESTAMPTZ  NOT NULL DEFAULT NOW(),
            updated_at         TIMESTAMPTZ  NOT NULL DEFAULT NOW(),
            CONSTRAINT uq_fiscal_parties_document UNIQUE (document_number),
            CONSTRAINT chk_fiscal_parties_doc_type CHECK (document_type IN ('CNPJ', 'CPF')),
            CONSTRAINT chk_fiscal_parties_doc_digits CHECK (
                (document_type = 'CNPJ' AND document_number ~ '^[0-9]{14}$') OR
                (document_type = 'CPF'  AND document_number ~ '^[0-9]{11}$')
            ),
            CONSTRAINT chk_fiscal_parties_state CHECK (state IS NULL OR state ~ '^[A-Z]{2}$')
        );
        """,
        """
        CREATE TRIGGER trg_fiscal_parties_updated_at
            BEFORE UPDATE ON fiscal_parties
            FOR EACH ROW EXECUTE FUNCTION fn_set_updated_at();
        """,
        """
        CREATE INDEX idx_fiscal_parties_legal_name_trgm
            ON fiscal_parties USING GIN (legal_name gin_trgm_ops);
        """,
        """
        CREATE TABLE invoices (
            id                  UUID PRIMARY KEY DEFAULT gen_random_uuid(),
            unit_id             UUID           NOT NULL,
            uploaded_by         UUID           NOT NULL,
            issuer_id           UUID           NOT NULL,
            recipient_id        UUID,
            fiscal_model        VARCHAR(10)    NOT NULL,
            operation_type      VARCHAR(10)    NOT NULL,
            status              VARCHAR(15)    NOT NULL DEFAULT 'PENDING',
            invoice_number      VARCHAR(20)    NOT NULL,
            series              VARCHAR(10)    NOT NULL DEFAULT '1',
            access_key          CHAR(44),
            verification_code   VARCHAR(60),
            issue_date          TIMESTAMPTZ    NOT NULL,
            competence_month    DATE           NOT NULL,
            operation_nature    VARCHAR(200),
            total_amount        NUMERIC(15, 2) NOT NULL,
            notes               TEXT,
            paid_at             TIMESTAMPTZ,
            cancelled_at        TIMESTAMPTZ,
            cancellation_reason VARCHAR(500),
            created_at          TIMESTAMPTZ    NOT NULL DEFAULT NOW(),
            updated_at          TIMESTAMPTZ    NOT NULL DEFAULT NOW(),
            deleted_at          TIMESTAMPTZ,
            CONSTRAINT uq_invoices_access_key UNIQUE (access_key),
            CONSTRAINT chk_invoices_fiscal_model CHECK (fiscal_model IN ('NFE', 'NFSE')),
            CONSTRAINT chk_invoices_operation_type CHECK (operation_type IN ('INBOUND', 'OUTBOUND')),
            CONSTRAINT chk_invoices_status CHECK (status IN ('PAID', 'PENDING', 'CANCELLED')),
            CONSTRAINT chk_invoices_access_key_digits CHECK (access_key IS NULL OR access_key ~ '^[0-9]{44}$'),
            CONSTRAINT chk_invoices_competence_first_day CHECK (EXTRACT(DAY FROM competence_month) = 1),
            CONSTRAINT chk_invoices_total_amount_non_negative CHECK (total_amount >= 0),
            CONSTRAINT chk_invoices_paid_consistency CHECK (
                (status = 'PAID' AND paid_at IS NOT NULL) OR (status <> 'PAID')
            ),
            CONSTRAINT chk_invoices_cancelled_consistency CHECK (
                (status = 'CANCELLED' AND cancelled_at IS NOT NULL) OR (status <> 'CANCELLED')
            ),
            CONSTRAINT fk_invoices_unit
                FOREIGN KEY (unit_id) REFERENCES company_units (id)
                ON DELETE RESTRICT ON UPDATE CASCADE,
            CONSTRAINT fk_invoices_uploaded_by
                FOREIGN KEY (uploaded_by) REFERENCES users (id)
                ON DELETE RESTRICT ON UPDATE CASCADE,
            CONSTRAINT fk_invoices_issuer
                FOREIGN KEY (issuer_id) REFERENCES fiscal_parties (id)
                ON DELETE RESTRICT ON UPDATE CASCADE,
            CONSTRAINT fk_invoices_recipient
                FOREIGN KEY (recipient_id) REFERENCES fiscal_parties (id)
                ON DELETE RESTRICT ON UPDATE CASCADE
        );
        """,
        """
        CREATE TRIGGER trg_invoices_updated_at
            BEFORE UPDATE ON invoices
            FOR EACH ROW EXECUTE FUNCTION fn_set_updated_at();
        """,
        """
        CREATE UNIQUE INDEX uq_invoices_natural_active
            ON invoices (issuer_id, fiscal_model, invoice_number, series)
            WHERE deleted_at IS NULL;
        """,
        """
        CREATE INDEX idx_invoices_unit_competence_status
            ON invoices (unit_id, competence_month DESC, status, operation_type)
            WHERE deleted_at IS NULL;
        """,
        """
        CREATE INDEX idx_invoices_issue_date
            ON invoices (issue_date DESC)
            WHERE deleted_at IS NULL;
        """,
        """
        CREATE INDEX idx_invoices_number_prefix
            ON invoices (invoice_number text_pattern_ops)
            WHERE deleted_at IS NULL;
        """,
        "CREATE INDEX idx_invoices_issuer_id ON invoices (issuer_id) WHERE deleted_at IS NULL;",
        "CREATE INDEX idx_invoices_recipient_id ON invoices (recipient_id) WHERE deleted_at IS NULL;",
        """
        CREATE TABLE invoice_files (
            id                UUID PRIMARY KEY DEFAULT gen_random_uuid(),
            invoice_id        UUID         NOT NULL,
            file_type         VARCHAR(10)  NOT NULL,
            original_filename VARCHAR(255) NOT NULL,
            storage_path      VARCHAR(500) NOT NULL,
            mime_type         VARCHAR(100) NOT NULL,
            file_size_bytes   INTEGER      NOT NULL,
            sha256_hash       CHAR(64)     NOT NULL,
            extraction_status VARCHAR(20)  NOT NULL DEFAULT 'PENDING',
            extracted_payload JSONB,
            uploaded_by       UUID         NOT NULL,
            created_at        TIMESTAMPTZ  NOT NULL DEFAULT NOW(),
            CONSTRAINT uq_invoice_files_storage_path UNIQUE (storage_path),
            CONSTRAINT uq_invoice_files_invoice_type UNIQUE (invoice_id, file_type),
            CONSTRAINT chk_invoice_files_type CHECK (file_type IN ('PDF', 'XML')),
            CONSTRAINT chk_invoice_files_size CHECK (file_size_bytes > 0 AND file_size_bytes <= 10485760),
            CONSTRAINT chk_invoice_files_extraction_status CHECK (
                extraction_status IN ('PENDING', 'EXTRACTED', 'PARTIAL', 'FAILED', 'MANUAL')
            ),
            CONSTRAINT fk_invoice_files_invoice
                FOREIGN KEY (invoice_id) REFERENCES invoices (id)
                ON DELETE CASCADE ON UPDATE CASCADE,
            CONSTRAINT fk_invoice_files_uploaded_by
                FOREIGN KEY (uploaded_by) REFERENCES users (id)
                ON DELETE RESTRICT ON UPDATE CASCADE
        );
        """,
        """
        CREATE TABLE invoice_status_history (
            id              UUID PRIMARY KEY DEFAULT gen_random_uuid(),
            invoice_id      UUID        NOT NULL,
            previous_status VARCHAR(15),
            new_status      VARCHAR(15) NOT NULL,
            changed_by      UUID        NOT NULL,
            reason          VARCHAR(500),
            created_at      TIMESTAMPTZ NOT NULL DEFAULT NOW(),
            CONSTRAINT chk_invoice_status_history_prev CHECK (
                previous_status IS NULL OR previous_status IN ('PAID', 'PENDING', 'CANCELLED')
            ),
            CONSTRAINT chk_invoice_status_history_new CHECK (
                new_status IN ('PAID', 'PENDING', 'CANCELLED')
            ),
            CONSTRAINT fk_invoice_status_history_invoice
                FOREIGN KEY (invoice_id) REFERENCES invoices (id)
                ON DELETE CASCADE ON UPDATE CASCADE,
            CONSTRAINT fk_invoice_status_history_changed_by
                FOREIGN KEY (changed_by) REFERENCES users (id)
                ON DELETE RESTRICT ON UPDATE CASCADE
        );
        """,
        """
        CREATE INDEX idx_invoice_status_history_invoice
            ON invoice_status_history (invoice_id, created_at DESC);
        """,
        """
        CREATE TABLE fiscal_reports (
            id               UUID PRIMARY KEY DEFAULT gen_random_uuid(),
            unit_id          UUID           NOT NULL,
            generated_by     UUID           NOT NULL,
            title            VARCHAR(200)   NOT NULL,
            template_type    VARCHAR(40)    NOT NULL,
            export_format    VARCHAR(20)    NOT NULL,
            competence_month DATE           NOT NULL,
            filters_applied  JSONB          NOT NULL DEFAULT '{}'::jsonb,
            include_xml      BOOLEAN        NOT NULL DEFAULT FALSE,
            include_pdf      BOOLEAN        NOT NULL DEFAULT FALSE,
            include_csv      BOOLEAN        NOT NULL DEFAULT FALSE,
            total_invoices   INTEGER        NOT NULL DEFAULT 0,
            total_amount     NUMERIC(15, 2) NOT NULL DEFAULT 0,
            storage_path     VARCHAR(500)   NOT NULL,
            file_size_bytes  INTEGER        NOT NULL,
            created_at       TIMESTAMPTZ    NOT NULL DEFAULT NOW(),
            CONSTRAINT chk_fiscal_reports_template CHECK (
                template_type IN ('GENERAL_CSV', 'ACCOUNTING_ZIP', 'PENDING_AUDIT_PDF', 'CUSTOM_EXPORT')
            ),
            CONSTRAINT chk_fiscal_reports_format CHECK (export_format IN ('CSV', 'ZIP', 'PDF')),
            CONSTRAINT chk_fiscal_reports_competence_first_day CHECK (EXTRACT(DAY FROM competence_month) = 1),
            CONSTRAINT chk_fiscal_reports_totals CHECK (total_invoices >= 0 AND total_amount >= 0 AND file_size_bytes >= 0),
            CONSTRAINT fk_fiscal_reports_unit
                FOREIGN KEY (unit_id) REFERENCES company_units (id)
                ON DELETE RESTRICT ON UPDATE CASCADE,
            CONSTRAINT fk_fiscal_reports_generated_by
                FOREIGN KEY (generated_by) REFERENCES users (id)
                ON DELETE RESTRICT ON UPDATE CASCADE
        );
        """,
        """
        CREATE INDEX idx_fiscal_reports_unit_created
            ON fiscal_reports (unit_id, created_at DESC);
        """,
        """
        CREATE TABLE notifications (
            id         UUID PRIMARY KEY DEFAULT gen_random_uuid(),
            user_id    UUID         NOT NULL,
            invoice_id UUID,
            category   VARCHAR(30)  NOT NULL,
            title      VARCHAR(150) NOT NULL,
            message    VARCHAR(500) NOT NULL,
            is_read    BOOLEAN      NOT NULL DEFAULT FALSE,
            read_at    TIMESTAMPTZ,
            created_at TIMESTAMPTZ  NOT NULL DEFAULT NOW(),
            CONSTRAINT chk_notifications_category CHECK (
                category IN ('INVOICE_UPLOADED', 'INVOICE_STATUS', 'REPORT_READY', 'SYSTEM')
            ),
            CONSTRAINT fk_notifications_user
                FOREIGN KEY (user_id) REFERENCES users (id)
                ON DELETE CASCADE ON UPDATE CASCADE,
            CONSTRAINT fk_notifications_invoice
                FOREIGN KEY (invoice_id) REFERENCES invoices (id)
                ON DELETE SET NULL ON UPDATE CASCADE
        );
        """,
        """
        CREATE INDEX idx_notifications_user_unread
            ON notifications (user_id, created_at DESC)
            WHERE is_read = FALSE;
        """,
    ]

    for stmt in statements:
        op.execute(stmt)


def downgrade() -> None:
    for table in (
        "notifications",
        "fiscal_reports",
        "invoice_status_history",
        "invoice_files",
        "invoices",
        "fiscal_parties",
        "password_reset_tokens",
        "refresh_tokens",
        "user_permissions",
        "users",
        "role_permissions",
        "permissions",
        "roles",
        "departments",
        "company_units",
    ):
        op.execute(f"DROP TABLE IF EXISTS {table} CASCADE;")
    op.execute("DROP FUNCTION IF EXISTS fn_set_updated_at CASCADE;")
