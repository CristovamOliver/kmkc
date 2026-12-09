import io
import zipfile

from httpx import AsyncClient
from openpyxl import load_workbook
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.security import hash_password
from app.modules.users.models import CompanyUnit, Department, Role, User
from tests.conftest import login_as
from tests.unit.test_invoice_parser import SAMPLE_NFE_XML


async def test_reports_summary_and_export_history(client: AsyncClient) -> None:
    settings = get_settings()
    tokens = await login_as(client, settings.seed_admin_username, settings.seed_admin_password)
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

    # Export ZIP (XML + DANFE PDF + Excel XLSX + Summary PDF)
    zip_resp = await client.post(
        "/api/v1/reports/export",
        headers=headers,
        json={
            "title": "Fechamento Fiscal Matriz",
            "template_type": "CUSTOM_EXPORT",
            "competence_month": "2026-12-01",
            "include_xml": True,
            "include_pdf": True,
            "include_csv": False,
            "include_xlsx": True,
            "include_summary_pdf": True,
        },
    )
    assert zip_resp.status_code == 201
    assert zip_resp.json()["export_format"] == "ZIP"
    zip_dl = await client.get(f"/api/v1/reports/{zip_resp.json()['id']}/download", headers=headers)
    assert zip_dl.status_code == 200
    with zipfile.ZipFile(io.BytesIO(zip_dl.content)) as zf:
        names = set(zf.namelist())
        assert "resumo_notas_fiscais.xlsx" in names
        assert "resumo_notas_fiscais.pdf" in names
        assert zf.read("resumo_notas_fiscais.pdf").startswith(b"%PDF-")

    # Direct Excel (.xlsx) summary export with embedded centered KMKC logo
    xlsx_resp = await client.post(
        "/api/v1/reports/export",
        headers=headers,
        json={
            "title": "Planilha Excel Matriz",
            "template_type": "CUSTOM_EXPORT",
            "competence_month": "2026-12-01",
            "include_xml": False,
            "include_pdf": False,
            "include_csv": False,
            "include_xlsx": True,
            "include_summary_pdf": False,
        },
    )
    assert xlsx_resp.status_code == 201
    assert xlsx_resp.json()["export_format"] == "XLSX"
    xlsx_dl = await client.get(f"/api/v1/reports/{xlsx_resp.json()['id']}/download", headers=headers)
    assert xlsx_dl.status_code == 200
    wb = load_workbook(io.BytesIO(xlsx_dl.content))
    ws = wb.active
    assert ws is not None
    assert len(ws._images) == 1
    assert ws["A8"].value == "Nome / Razão social"
    assert ws["A9"].value == "Auto Pecas Meridional Ltda"
    assert ws["D9"].value == 3480.0
    assert ws["E9"].value == 174.0
    assert ws["C10"].value == "TOTAL"

    # Direct Summary PDF export
    summary_pdf_resp = await client.post(
        "/api/v1/reports/export",
        headers=headers,
        json={
            "title": "Resumo PDF Matriz",
            "template_type": "CUSTOM_EXPORT",
            "competence_month": "2026-12-01",
            "include_xml": False,
            "include_pdf": False,
            "include_csv": False,
            "include_xlsx": False,
            "include_summary_pdf": True,
        },
    )
    assert summary_pdf_resp.status_code == 201
    assert summary_pdf_resp.json()["export_format"] == "PDF"
    summary_pdf_dl = await client.get(
        f"/api/v1/reports/{summary_pdf_resp.json()['id']}/download", headers=headers
    )
    assert summary_pdf_dl.status_code == 200
    assert summary_pdf_dl.content.startswith(b"%PDF-")

    # Download CSV report file and verify new table columns + default 5% receivable + TOTAL row
    dl_resp = await client.get(f"/api/v1/reports/{report_id}/download", headers=headers)
    assert dl_resp.status_code == 200
    csv_text = dl_resp.content.decode("utf-8-sig")
    assert "Nome / Razão social;CNPJ / CPF;Data de emissão;Valor total (R$);Valor a receber (R$);Tipo de operação;Status" in csv_text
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
    admin_tokens = await login_as(client, settings.seed_admin_username, settings.seed_admin_password)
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
        username="AnalistaFiscal",
        password_hash=hash_password("Analista@2026!"),
        is_active=True,
    )
    db_session.add(standard_user)
    await db_session.commit()

    user_tokens = await login_as(client, "AnalistaFiscal", "Analista@2026!")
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


async def test_csv_export_neutralizes_formula_injection(client: AsyncClient) -> None:
    settings = get_settings()
    tokens = await login_as(client, settings.seed_admin_username, settings.seed_admin_password)
    headers = {"Authorization": f"Bearer {tokens['access_token']}"}

    malicious_xml = SAMPLE_NFE_XML.replace(
        b"<xNome>Auto Pecas Meridional Ltda</xNome>",
        b"<xNome>=CMD|' /C calc'!A0</xNome>",
    )
    upload_resp = await client.post(
        "/api/v1/invoices",
        headers=headers,
        files={"file": ("nfe_formula.xml", malicious_xml, "application/xml")},
        data={"initial_status": "PAID"},
    )
    assert upload_resp.status_code == 201

    csv_resp = await client.post(
        "/api/v1/reports/export",
        headers=headers,
        json={
            "title": "Planilha ../Injeção",
            "template_type": "GENERAL_CSV",
            "competence_month": "2026-12-01",
            "status_filter": "ALL",
            "document_filter": "ALL",
        },
    )
    assert csv_resp.status_code == 201
    dl_resp = await client.get(f"/api/v1/reports/{csv_resp.json()['id']}/download", headers=headers)
    assert dl_resp.status_code == 200
    csv_text = dl_resp.content.decode("utf-8-sig")
    assert "'=CMD|' /C calc'!A0;" in csv_text
    assert ".." not in dl_resp.headers.get("content-disposition", "")
