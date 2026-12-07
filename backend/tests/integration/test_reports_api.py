from httpx import AsyncClient

from app.core.config import get_settings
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
    assert summary_resp.json()["total_count"] == 1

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

    # Download report file
    dl_resp = await client.get(f"/api/v1/reports/{report_id}/download", headers=headers)
    assert dl_resp.status_code == 200
    assert b"4128" in dl_resp.content
