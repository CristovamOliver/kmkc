import io
import zipfile
from datetime import UTC, datetime, timedelta
from uuid import UUID

from httpx import AsyncClient
from openpyxl import load_workbook
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.modules.reports.models import FiscalReport
from app.modules.reports.repository import ReportRepository
from app.worker.report_processor import process_next_pending_report
from tests.conftest import login_as
from tests.unit.test_invoice_parser import SAMPLE_NFE_XML


async def _drain_report_queue(db_session: AsyncSession) -> int:
    processed = 0
    while await process_next_pending_report(db_session) is not None:
        processed += 1
    return processed


async def test_reports_summary_and_async_worker_exports(
    client: AsyncClient, db_session: AsyncSession
) -> None:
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

    # Second invoice with issue_date in Nov 2026 still gets current upload month competence
    nov_xml = SAMPLE_NFE_XML.replace(b"<nNF>4128</nNF>", b"<nNF>4129</nNF>").replace(
        b"35261212345678000190550010000041281029384756",
        b"35261112345678000190550010000041291029384757",
    )
    upload_nov_resp = await client.post(
        "/api/v1/invoices",
        headers=headers,
        files={"file": ("nfe_4129.xml", nov_xml, "application/xml")},
        data={"initial_status": "PENDING", "issue_date": "2026-11-26T10:00:00-03:00"},
    )
    assert upload_nov_resp.status_code == 201
    assert upload_nov_resp.json()["competence_month"] == "2026-12-01"

    summary_resp = await client.get(
        "/api/v1/reports/summary",
        headers=headers,
        params={"competence_month": "2026-12-01"},
    )
    assert summary_resp.status_code == 200
    summary_data = summary_resp.json()
    assert summary_data["total_count"] == 2
    assert summary_data["total_amount"] == "6960.00"
    assert "composition" not in summary_data

    # Orphaned history/delete routes are removed
    assert (await client.get("/api/v1/reports", headers=headers)).status_code == 404

    # Enqueue ZIP (XML + DANFE PDF + Excel XLSX + Summary PDF)
    zip_resp = await client.post(
        "/api/v1/reports/export",
        headers=headers,
        json={
            "title": "Fechamento_Dezembro_2026",
            "competence_month": "2026-12-01",
            "include_xml": True,
            "include_pdf": True,
            "include_xlsx": True,
            "include_summary_pdf": True,
        },
    )
    assert zip_resp.status_code == 202
    assert zip_resp.json()["export_format"] == "ZIP"
    assert zip_resp.json()["status"] == "PENDING"

    # Downloading while still PENDING must return 409 Conflict
    premature_dl = await client.get(
        f"/api/v1/reports/{zip_resp.json()['id']}/download", headers=headers
    )
    assert premature_dl.status_code == 409

    # Enqueue direct Excel (.xlsx) summary export with embedded centered KMKC logo
    xlsx_resp = await client.post(
        "/api/v1/reports/export",
        headers=headers,
        json={
            "title": "Planilha_Excel_Dezembro_2026",
            "competence_month": "2026-12-01",
            "include_xml": False,
            "include_pdf": False,
            "include_xlsx": True,
            "include_summary_pdf": False,
        },
    )
    assert xlsx_resp.status_code == 202
    assert xlsx_resp.json()["export_format"] == "XLSX"

    # Enqueue direct Summary PDF export
    summary_pdf_resp = await client.post(
        "/api/v1/reports/export",
        headers=headers,
        json={
            "title": "Resumo_PDF_Dezembro_2026",
            "competence_month": "2026-12-01",
            "include_xml": False,
            "include_pdf": False,
            "include_xlsx": False,
            "include_summary_pdf": True,
        },
    )
    assert summary_pdf_resp.status_code == 202
    assert summary_pdf_resp.json()["export_format"] == "PDF"

    # Run background worker over all 3 queued jobs
    assert await _drain_report_queue(db_session) == 3

    # Verify status polling endpoint reports COMPLETED
    status_resp = await client.get(f"/api/v1/reports/{xlsx_resp.json()['id']}", headers=headers)
    assert status_resp.status_code == 200
    assert status_resp.json()["status"] == "COMPLETED"
    assert status_resp.json()["total_invoices"] == 2
    assert status_resp.json()["file_size_bytes"] > 0

    # Verify ZIP contents
    zip_dl = await client.get(f"/api/v1/reports/{zip_resp.json()['id']}/download", headers=headers)
    assert zip_dl.status_code == 200
    with zipfile.ZipFile(io.BytesIO(zip_dl.content)) as zf:
        names = set(zf.namelist())
        assert "resumo_notas_fiscais.xlsx" in names
        assert "resumo_notas_fiscais.pdf" in names
        assert zf.read("resumo_notas_fiscais.pdf").startswith(b"%PDF-")

    # Verify Excel (.xlsx) contents + embedded centered KMKC logo + gridlines disabled
    xlsx_dl = await client.get(f"/api/v1/reports/{xlsx_resp.json()['id']}/download", headers=headers)
    assert xlsx_dl.status_code == 200
    wb = load_workbook(io.BytesIO(xlsx_dl.content))
    ws = wb.active
    assert ws is not None
    assert ws.views.sheetView[0].showGridLines is False
    assert len(ws._images) == 1
    assert ws["A8"].value == "Nome / Razão social"
    assert ws["C8"].value == "Data de inclusão"
    assert ws["E8"].value == "Comissão"
    assert ws["F8"].value == "Valor pago com comissão (R$)"
    assert ws["G8"].value == "Valor pendente (R$)"
    assert ws["A9"].value == "KMKC Transportes & Turismo Ltda"
    assert ws["C9"].value is not None
    assert ws["D9"].value == 3480.0
    assert ws["D9"].number_format == '"R$" #,##0.00;-"R$" #,##0.00'
    assert ws["E9"].value == "5%"
    assert ws["D10"].value == 3480.0
    assert ws["E10"].value == "5%"
    assert sorted([ws["F9"].value, ws["F10"].value]) == [0.0, 174.0]
    assert sorted([ws["G9"].value, ws["G10"].value]) == [0.0, 174.0]
    assert ws["C11"].value in (None, "")
    assert ws["D11"].value == "=SUM(D9:D10)"
    assert ws["D11"].number_format == '"Total: R$" #,##0.00;-"Total: R$" #,##0.00'
    assert ws["F11"].value == "=SUM(F9:F10)"
    assert ws["F11"].number_format == '"Total: R$" #,##0.00;-"Total: R$" #,##0.00'
    assert ws["G11"].value == "=SUM(G9:G10)"
    assert ws["G11"].number_format == '"Total: R$" #,##0.00;-"Total: R$" #,##0.00'

    # Verify direct Summary PDF
    summary_pdf_dl = await client.get(
        f"/api/v1/reports/{summary_pdf_resp.json()['id']}/download", headers=headers
    )
    assert summary_pdf_dl.status_code == 200
    assert summary_pdf_dl.content.startswith(b"%PDF-")

    # Verify export respects status_filter='PENDING' (returns only the 1 pending invoice)
    pending_xlsx_resp = await client.post(
        "/api/v1/reports/export",
        headers=headers,
        json={
            "title": "Fechamento_Dezembro_2026",
            "competence_month": "2026-12-01",
            "status_filter": "PENDING",
            "include_xml": False,
            "include_pdf": False,
            "include_xlsx": True,
            "include_summary_pdf": False,
        },
    )
    assert pending_xlsx_resp.status_code == 202
    assert await _drain_report_queue(db_session) == 1

    pending_status = await client.get(
        f"/api/v1/reports/{pending_xlsx_resp.json()['id']}", headers=headers
    )
    assert pending_status.status_code == 200
    assert pending_status.json()["total_invoices"] == 1

    pending_dl = await client.get(
        f"/api/v1/reports/{pending_xlsx_resp.json()['id']}/download", headers=headers
    )
    assert pending_dl.status_code == 200
    pending_wb = load_workbook(io.BytesIO(pending_dl.content))
    pending_ws = pending_wb.active
    assert pending_ws is not None
    assert pending_ws["H9"].value == "Pendente"
    assert pending_ws["F9"].value == 0.0
    assert pending_ws["G9"].value == 174.0
    assert pending_ws["D10"].value == "=SUM(D9:D9)"


async def test_xlsx_export_neutralizes_formula_injection_and_sanitizes_filename(
    client: AsyncClient, db_session: AsyncSession
) -> None:
    settings = get_settings()
    tokens = await login_as(client, settings.seed_admin_username, settings.seed_admin_password)
    headers = {"Authorization": f"Bearer {tokens['access_token']}"}

    malicious_xml = SAMPLE_NFE_XML.replace(
        b"<CNPJ>09876543000121</CNPJ>",
        b"<CNPJ>99888777000166</CNPJ>",
    ).replace(
        b"<xNome>KMKC Transportes &amp; Turismo Ltda</xNome>",
        b"<xNome>=CMD|' /C calc'!A0</xNome>",
    )
    upload_resp = await client.post(
        "/api/v1/invoices",
        headers=headers,
        files={"file": ("nfe_formula.xml", malicious_xml, "application/xml")},
        data={"initial_status": "PAID"},
    )
    assert upload_resp.status_code == 201

    xlsx_resp = await client.post(
        "/api/v1/reports/export",
        headers=headers,
        json={
            "title": "Planilha ../Injeção",
            "competence_month": "2026-12-01",
            "include_xml": False,
            "include_pdf": False,
            "include_xlsx": True,
            "include_summary_pdf": False,
        },
    )
    assert xlsx_resp.status_code == 202
    assert await _drain_report_queue(db_session) == 1

    dl_resp = await client.get(f"/api/v1/reports/{xlsx_resp.json()['id']}/download", headers=headers)
    assert dl_resp.status_code == 200
    content_disp = dl_resp.headers.get("content-disposition", "")
    assert ".." not in content_disp
    assert "Planilha_Injecao_2026_12.xlsx" in content_disp

    wb = load_workbook(io.BytesIO(dl_resp.content))
    ws = wb.active
    assert ws is not None
    assert ws["A9"].value == "'=CMD|' /C calc'!A0"


async def test_stale_processing_report_job_is_requeued_and_expired_cleaned(
    client: AsyncClient, db_session: AsyncSession
) -> None:
    settings = get_settings()
    tokens = await login_as(client, settings.seed_admin_username, settings.seed_admin_password)
    headers = {"Authorization": f"Bearer {tokens['access_token']}"}

    resp = await client.post(
        "/api/v1/reports/export",
        headers=headers,
        json={
            "title": "Recuperacao_Worker",
            "competence_month": "2026-12-01",
            "include_xml": False,
            "include_pdf": False,
            "include_xlsx": True,
            "include_summary_pdf": False,
        },
    )
    assert resp.status_code == 202
    report_id = UUID(resp.json()["id"])

    # Simulate a worker crash mid-processing 20 minutes ago
    report = (
        await db_session.execute(select(FiscalReport).where(FiscalReport.id == report_id))
    ).scalar_one()
    report.status = "PROCESSING"
    report.attempts = 1
    report.started_at = datetime.now(UTC) - timedelta(minutes=20)
    await db_session.commit()

    # Stale sweep requeues it back to PENDING
    repo = ReportRepository(db_session)
    requeued, failed = await repo.recover_stale_processing(
        cutoff=datetime.now(UTC) - timedelta(minutes=10), max_attempts=3
    )
    await db_session.commit()
    assert requeued == 1
    assert failed == 0

    # Worker picks up the requeued job and completes it
    assert await _drain_report_queue(db_session) == 1
    status_resp = await client.get(f"/api/v1/reports/{report_id}", headers=headers)
    assert status_resp.status_code == 200
    assert status_resp.json()["status"] == "COMPLETED"

    # Retention cleanup removes reports older than 30 days and returns their storage paths
    completed_row = (
        await db_session.execute(select(FiscalReport).where(FiscalReport.id == report_id))
    ).scalar_one()
    completed_row.created_at = datetime.now(UTC) - timedelta(days=45)
    await db_session.commit()

    expired_paths = await repo.cleanup_old_reports(cutoff=datetime.now(UTC) - timedelta(days=30))
    await db_session.commit()
    assert len(expired_paths) == 1
    assert (await client.get(f"/api/v1/reports/{report_id}", headers=headers)).status_code == 404


async def test_period_presets_last_7_days_and_last_14_days_across_clients_and_reports(
    client: AsyncClient, db_session: AsyncSession
) -> None:
    settings = get_settings()
    tokens = await login_as(client, settings.seed_admin_username, settings.seed_admin_password)
    headers = {"Authorization": f"Bearer {tokens['access_token']}"}

    upload_resp = await client.post(
        "/api/v1/invoices",
        headers=headers,
        files={"file": ("nfe_preset.xml", SAMPLE_NFE_XML, "application/xml")},
        data={"initial_status": "PAID"},
    )
    assert upload_resp.status_code == 201

    # Clients endpoint with LAST_7_DAYS and LAST_14_DAYS both include today's uploaded invoice
    clients_7d = await client.get(
        "/api/v1/clients", headers=headers, params={"period_preset": "LAST_7_DAYS"}
    )
    assert clients_7d.status_code == 200
    assert clients_7d.json()["total"] == 1

    clients_14d = await client.get(
        "/api/v1/clients", headers=headers, params={"period_preset": "LAST_14_DAYS"}
    )
    assert clients_14d.status_code == 200
    assert clients_14d.json()["total"] == 1

    # Reports summary endpoint with LAST_14_DAYS returns period_label and counts
    sum_14d = await client.get(
        "/api/v1/reports/summary", headers=headers, params={"period_preset": "LAST_14_DAYS"}
    )
    assert sum_14d.status_code == 200
    assert sum_14d.json()["total_count"] == 1
    assert "Últimos 14 dias" in (sum_14d.json()["period_label"] or "")

    # Export Excel report using LAST_7_DAYS preset without competence_month (accented title)
    export_7d = await client.post(
        "/api/v1/reports/export",
        headers=headers,
        json={
            "title": "Fechamento_Últimos_7_dias",
            "competence_month": None,
            "period_preset": "LAST_7_DAYS",
            "include_xml": False,
            "include_pdf": False,
            "include_xlsx": True,
            "include_summary_pdf": False,
        },
    )
    assert export_7d.status_code == 202
    assert export_7d.json()["competence_month"] is None
    job_id = export_7d.json()["id"]

    assert await _drain_report_queue(db_session) == 1
    dl = await client.get(f"/api/v1/reports/{job_id}/download", headers=headers)
    assert dl.status_code == 200
    assert "Fechamento_Ultimos_7_dias.xlsx" in dl.headers.get("content-disposition", "")
    wb = load_workbook(io.BytesIO(dl.content))
    ws = wb.active
    assert ws is not None
    assert "Últimos 7 dias" in str(ws["A6"].value)
    assert ws["A9"].value == "KMKC Transportes & Turismo Ltda"
