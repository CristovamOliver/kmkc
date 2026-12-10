import io
import zipfile
from uuid import UUID

from httpx import AsyncClient
from openpyxl import load_workbook
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.security import hash_password
from app.modules.users.models import CompanyUnit, Department, Role, User
from app.worker.report_processor import execute_report_job
from tests.conftest import login_as
from tests.unit.test_invoice_parser import SAMPLE_NFE_XML


def _build_xml(
    invoice_number: str,
    key_suffix: str,
    cnpj: str,
    name: str,
    amount: str,
) -> bytes:
    base_key = "35261212345678000190550010000041281029384756"
    new_key = base_key[:-4] + key_suffix
    return (
        SAMPLE_NFE_XML.replace(b"<nNF>4128</nNF>", f"<nNF>{invoice_number}</nNF>".encode())
        .replace(base_key.encode(), new_key.encode())
        .replace(b"<CNPJ>12345678000190</CNPJ>", f"<CNPJ>{cnpj}</CNPJ>".encode())
        .replace(b"<xNome>Auto Pecas Meridional Ltda</xNome>", f"<xNome>{name}</xNome>".encode())
        .replace(b"<vNF>3480.00</vNF>", f"<vNF>{amount}</vNF>".encode())
    )


async def test_clients_explicit_invoices_kpis_search_and_unit_isolation(
    client: AsyncClient, db_session: AsyncSession
) -> None:
    settings = get_settings()
    admin_tokens = await login_as(client, settings.seed_admin_username, settings.seed_admin_password)
    headers = {"Authorization": f"Bearer {admin_tokens['access_token']}"}

    # Client A: 2 PAID invoices (R$ 4000 @ 5% = R$ 200, R$ 2000 @ 10% = R$ 200 -> total R$ 6000, received R$ 400)
    xml_a1 = _build_xml("9101", "9101", "11111111000111", "Cliente Alfa Ltda", "4000.00")
    xml_a2 = _build_xml("9102", "9102", "11111111000111", "Cliente Alfa Ltda", "2000.00")
    # Client B: 1 PENDING invoice (R$ 1000 @ 5% -> total R$ 1000, received R$ 0, pending R$ 50)
    xml_b1 = _build_xml("9103", "9103", "22222222000122", "Cliente Beta SA", "1000.00")

    assert (
        await client.post(
            "/api/v1/invoices",
            headers=headers,
            files={"file": ("a1.xml", xml_a1, "application/xml")},
            data={"initial_status": "PAID", "receivable_percentage": "5"},
        )
    ).status_code == 201
    assert (
        await client.post(
            "/api/v1/invoices",
            headers=headers,
            files={"file": ("a2.xml", xml_a2, "application/xml")},
            data={"initial_status": "PAID", "receivable_percentage": "10"},
        )
    ).status_code == 201
    assert (
        await client.post(
            "/api/v1/invoices",
            headers=headers,
            files={"file": ("b1.xml", xml_b1, "application/xml")},
            data={"initial_status": "PENDING", "receivable_percentage": "5"},
        )
    ).status_code == 201

    resp = await client.get(
        "/api/v1/clients",
        headers=headers,
        params={"sort_by": "total_amount", "sort_dir": "desc"},
    )
    assert resp.status_code == 200
    payload = resp.json()

    # Consolidated KPIs across all 3 explicit invoices (2 distinct clients)
    assert payload["total"] == 3
    assert payload["kpis"]["total_clients"] == 2
    assert payload["kpis"]["total_invoices"] == 3
    assert payload["kpis"]["total_invoices_amount"] == "7000.00"
    assert payload["kpis"]["total_received_amount"] == "400.00"
    assert payload["kpis"]["pending_receivable_amount"] == "50.00"

    assert [item["invoice_number"] for item in payload["items"]] == ["9101", "9102", "9103"]
    assert payload["items"][0]["received_amount"] == "200.00"
    assert payload["items"][1]["received_amount"] == "200.00"
    assert payload["items"][2]["received_amount"] == "0.00"
    assert payload["items"][2]["pending_receivable_amount"] == "50.00"

    # Searching Cliente Alfa returns both of its explicit invoices + consolidated KPIs for Alfa
    search_resp = await client.get(
        "/api/v1/clients", headers=headers, params={"search": "Alfa"}
    )
    assert search_resp.status_code == 200
    alfa_data = search_resp.json()
    assert alfa_data["total"] == 2
    assert alfa_data["kpis"]["total_clients"] == 1
    assert alfa_data["kpis"]["total_invoices"] == 2
    assert alfa_data["kpis"]["total_invoices_amount"] == "6000.00"
    assert alfa_data["kpis"]["total_received_amount"] == "400.00"

    # Cross-unit isolation: user from another unit must see 0 rows
    other_unit = CompanyUnit(
        code="FILIAL_MG",
        legal_name="KMKC Filial MG Ltda",
        trade_name="Filial MG",
        cnpj="33444555000166",
        is_headquarters=False,
        is_active=True,
    )
    db_session.add(other_unit)
    await db_session.flush()

    user_role = (await db_session.execute(select(Role).where(Role.code == "user"))).scalar_one()
    dept = (await db_session.execute(select(Department))).scalars().first()
    assert dept is not None

    other_user = User(
        unit_id=other_unit.id,
        department_id=dept.id,
        role_id=user_role.id,
        full_name="Gestor MG",
        username="GestorMG",
        password_hash=hash_password("Filial@2026!"),
        is_active=True,
    )
    db_session.add(other_user)
    await db_session.commit()

    other_tokens = await login_as(client, "GestorMG", "Filial@2026!")
    other_headers = {"Authorization": f"Bearer {other_tokens['access_token']}"}
    other_resp = await client.get(
        "/api/v1/clients",
        headers=other_headers,
    )
    assert other_resp.status_code == 200
    assert other_resp.json()["total"] == 0

    # Client options endpoint lists distinct active clients A-Z with invoice counts
    options_resp = await client.get("/api/v1/clients/options", headers=headers)
    assert options_resp.status_code == 200
    options = options_resp.json()
    assert len(options) == 2
    assert options[0]["legal_name"] == "Cliente Alfa Ltda"
    assert options[0]["invoice_count"] == 2
    assert options[1]["legal_name"] == "Cliente Beta SA"
    assert options[1]["invoice_count"] == 1
    alfa_party_id = options[0]["party_id"]

    # Cross-unit user cannot export a client belonging to another unit (IDOR -> 404)
    idor_export = await client.post(
        "/api/v1/reports/export",
        headers=other_headers,
        json={
            "title": "Relatório IDOR",
            "template_type": "CUSTOM_EXPORT",
            "party_id": alfa_party_id,
            "include_xlsx": True,
            "include_summary_pdf": True,
            "include_pdf": True,
            "include_xml": True,
        },
    )
    assert idor_export.status_code == 404

    # Enqueue per-client report (Excel + Summary PDF + XML/PDF invoices, all periods)
    export_resp = await client.post(
        "/api/v1/reports/export",
        headers=headers,
        json={
            "title": "Relatório Cliente — Cliente Alfa Ltda",
            "template_type": "CUSTOM_EXPORT",
            "competence_month": None,
            "party_id": alfa_party_id,
            "include_xlsx": True,
            "include_summary_pdf": True,
            "include_pdf": True,
            "include_xml": True,
        },
    )
    assert export_resp.status_code == 202
    job_id = export_resp.json()["id"]

    processed = await execute_report_job(db_session, UUID(job_id))
    assert processed is not None
    assert processed.status == "COMPLETED"
    assert processed.export_format == "ZIP"
    assert processed.total_invoices == 2

    dl_resp = await client.get(f"/api/v1/reports/{job_id}/download", headers=headers)
    assert dl_resp.status_code == 200
    with zipfile.ZipFile(io.BytesIO(dl_resp.content)) as zf:
        names = zf.namelist()
        assert "resumo_notas_fiscais.xlsx" in names
        assert "resumo_notas_fiscais.pdf" in names
        assert zf.read("resumo_notas_fiscais.pdf").startswith(b"%PDF")

        xml_entries = [n for n in names if n.startswith("xml/")]
        assert len(xml_entries) == 2
        assert all("9103" not in n for n in xml_entries)

        wb = load_workbook(io.BytesIO(zf.read("resumo_notas_fiscais.xlsx")))
        ws = wb.active
        assert ws is not None
        assert "Cliente Alfa Ltda" in str(ws["A6"].value)
        assert "Todo o período" in str(ws["A6"].value)
        assert ws["D8"].value == "Data de inclusão"
        assert ws["A9"].value == "Cliente Alfa Ltda"
        assert ws["D9"].value is not None
        assert ws["A10"].value == "Cliente Alfa Ltda"
        assert ws["D11"].value in (None, "")
        assert ws["E11"].number_format == '"Total: R$" #,##0.00;-"Total: R$" #,##0.00'
        assert ws["F11"].number_format == '"Total: R$" #,##0.00;-"Total: R$" #,##0.00'
