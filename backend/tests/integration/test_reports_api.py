from httpx import AsyncClient
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.security import hash_password
from app.modules.users.models import CompanyUnit, Department, Role, User
from tests.conftest import login_as
from tests.unit.test_invoice_parser import SAMPLE_NFE_XML


async def test_reports_summary_and_export_history(client: AsyncClient) -> None:
    settings = get_settings()
    tokens = await login_as(client, settings.seed_admin_email, settings.seed_admin_password)
    headers = {"Authorization": f"Bearer {tokens['access_token']}"}

    upload_resp = await client.post(
        "/api/v1/invoices",
        headers=headers,
        files={"file": ("nfe_4128.xml", SAMPLE_NFE_XML, "application/xml")},
        data={"initial_status": "PAID"},
    )
    assert upload_resp.status_code == 201

    summary_resp = await client.get(
        "/api/v1/reports/summary",
        headers=headers,
        params={"competence_month": "2026-12-01"},
    )
    assert summary_resp.status_code == 200
    summary_data = summary_resp.json()
    assert summary_data["total_count"] == 1
    assert [c["label"] for c in summary_data["composition"]] == ["NF-e Entrada", "NF-e Saída"]

    # Export CSV
    csv_resp = await client.post(
        "/api/v1/reports/export",
        headers=headers,
        json={
            "title": "Planilha Geral de Notas",
            "template_type": "GENERAL_CSV",
            "competence_month": "2026-12-01",
            "status_filter": "ALL",
            "document_filter": "ALL",
        },
    )
    assert csv_resp.status_code == 201
    report_id = csv_resp.json()["id"]

    # Export ZIP (XML + CSV)
    zip_resp = await client.post(
        "/api/v1/reports/export",
        headers=headers,
        json={
            "title": "Fechamento Fiscal Matriz",
            "template_type": "ACCOUNTING_ZIP",
            "competence_month": "2026-12-01",
            "include_xml": True,
            "include_pdf": True,
            "include_csv": True,
        },
    )
    assert zip_resp.status_code == 201

    # Download CSV report file and verify new table columns + 5% receivable + TOTAL row
    dl_resp = await client.get(f"/api/v1/reports/{report_id}/download", headers=headers)
    assert dl_resp.status_code == 200
    csv_text = dl_resp.content.decode("utf-8-sig")
    assert "Nome / Razão social;CNPJ / CPF;Data de emissão;Valor total (R$);Valor a receber 5% (R$);Tipo de operação;Status" in csv_text
    assert "Auto Pecas Meridional Ltda;12.345.678/0001-90;04/12/2026;3480,00;174,00;Entrada;Pago" in csv_text
    assert ";;TOTAL;3480,00;174,00;;" in csv_text

    # Export Pending Audit PDF and verify valid PDF bytes
    pdf_resp = await client.post(
        "/api/v1/reports/export",
        headers=headers,
        json={
            "title": "Auditoria de Pendentes",
            "template_type": "PENDING_AUDIT_PDF",
            "competence_month": "2026-12-01",
            "status_filter": "PENDING",
            "document_filter": "ALL",
        },
    )
    assert pdf_resp.status_code == 201
    pdf_dl = await client.get(f"/api/v1/reports/{pdf_resp.json()['id']}/download", headers=headers)
    assert pdf_dl.status_code == 200
    assert pdf_dl.content.startswith(b"%PDF-")


async def test_reports_history_delete_and_bulk_delete_admin_only(
    client: AsyncClient, db_session: AsyncSession
) -> None:
    settings = get_settings()
    admin_tokens = await login_as(client, settings.seed_admin_email, settings.seed_admin_password)
    admin_headers = {"Authorization": f"Bearer {admin_tokens['access_token']}"}

    # Generate 3 reports
    report_ids: list[str] = []
    for idx in range(3):
        resp = await client.post(
            "/api/v1/reports/export",
            headers=admin_headers,
            json={
                "title": f"Relatorio Teste {idx + 1}",
                "template_type": "GENERAL_CSV",
                "competence_month": "2026-12-01",
                "status_filter": "ALL",
                "document_filter": "ALL",
            },
        )
        assert resp.status_code == 201
        report_ids.append(resp.json()["id"])

    # Create a standard (non-admin) user in the same unit
    unit = (await db_session.execute(select(CompanyUnit))).scalars().first()
    dept = (await db_session.execute(select(Department))).scalars().first()
    user_role = (await db_session.execute(select(Role).where(Role.code == "user"))).scalar_one()
    assert unit is not None and dept is not None

    standard_user = User(
        unit_id=unit.id,
        department_id=dept.id,
        role_id=user_role.id,
        full_name="Analista Fiscal",
        email="analista@kmkctransportes.com.br",
        password_hash=hash_password("Analista@2026!"),
        is_active=True,
    )
    db_session.add(standard_user)
    await db_session.commit()

    user_tokens = await login_as(client, "analista@kmkctransportes.com.br", "Analista@2026!")
    user_headers = {"Authorization": f"Bearer {user_tokens['access_token']}"}

    # Non-admin must be blocked (403) from single delete, bulk delete, and clear all
    assert (
        await client.delete(f"/api/v1/reports/{report_ids[0]}", headers=user_headers)
    ).status_code == 403
    assert (
        await client.post(
            "/api/v1/reports/bulk-delete",
            headers=user_headers,
            json={"report_ids": [report_ids[0]]},
        )
    ).status_code == 403
    assert (
        await client.post(
            "/api/v1/reports/bulk-delete",
            headers=user_headers,
            json={"clear_all": True},
        )
    ).status_code == 403

    # Admin deletes a single report
    single_del = await client.delete(f"/api/v1/reports/{report_ids[0]}", headers=admin_headers)
    assert single_del.status_code == 200

    # Admin deletes remaining selected reports in bulk
    bulk_del = await client.post(
        "/api/v1/reports/bulk-delete",
        headers=admin_headers,
        json={"report_ids": report_ids[1:]},
    )
    assert bulk_del.status_code == 200
    assert bulk_del.json()["deleted_count"] == 2

    hist_resp = await client.get("/api/v1/reports", headers=admin_headers)
    assert hist_resp.status_code == 200
    assert hist_resp.json()["total"] == 0
