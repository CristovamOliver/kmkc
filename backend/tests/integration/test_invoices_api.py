import json

from httpx import AsyncClient
from pytest import MonkeyPatch
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.security import hash_password
from app.modules.users.models import CompanyUnit, Department, Role, User
from tests.conftest import login_as
from tests.unit.test_invoice_parser import SAMPLE_NFE_XML, _build_danfe_pdf_bytes


async def test_invoice_upload_status_lifecycle_and_download(client: AsyncClient) -> None:
    settings = get_settings()
    tokens = await login_as(client, settings.seed_admin_username, settings.seed_admin_password)
    headers = {"Authorization": f"Bearer {tokens['access_token']}"}

    # 1. Preview parse from XML
    preview_resp = await client.post(
        "/api/v1/invoices/parse-preview",
        headers=headers,
        files={"file": ("nfe_4128.xml", SAMPLE_NFE_XML, "application/xml")},
    )
    assert preview_resp.status_code == 200
    assert preview_resp.json()["invoice_number"] == "4128"

    # 2. Upload XML (creates invoice as PENDING)
    create_resp = await client.post(
        "/api/v1/invoices",
        headers=headers,
        files={"file": ("nfe_4128.xml", SAMPLE_NFE_XML, "application/xml")},
        data={"initial_status": "PENDING"},
    )
    assert create_resp.status_code == 201, create_resp.text
    invoice = create_resp.json()
    invoice_id = invoice["id"]
    assert invoice["status"] == "PENDING"
    assert invoice["operation_type"] == "INBOUND"
    assert invoice["receivable_percentage"] == "5.00"
    assert len(invoice["files"]) == 1

    # 3. Attach complementary PDF DANFE
    pdf_bytes = _build_danfe_pdf_bytes()
    attach_resp = await client.post(
        f"/api/v1/invoices/{invoice_id}/files",
        headers=headers,
        files={"file": ("danfe_4128.pdf", pdf_bytes, "application/pdf")},
    )
    assert attach_resp.status_code == 200
    assert len(attach_resp.json()["files"]) == 2

    # 4. Transition status PENDING -> PAID -> CANCELLED
    paid_resp = await client.patch(
        f"/api/v1/invoices/{invoice_id}/status",
        headers=headers,
        json={"status": "PAID", "reason": "Pagamento efetuado via boleto"},
    )
    assert paid_resp.status_code == 200
    assert paid_resp.json()["status"] == "PAID"
    assert paid_resp.json()["paid_at"] is not None

    cancel_resp = await client.patch(
        f"/api/v1/invoices/{invoice_id}/status",
        headers=headers,
        json={"status": "CANCELLED", "reason": "Cancelada pelo emitente na SEFAZ"},
    )
    assert cancel_resp.status_code == 200
    assert cancel_resp.json()["status"] == "CANCELLED"
    assert len(cancel_resp.json()["status_history"]) == 3

    # Cannot revert cancelled invoice
    revert_resp = await client.patch(
        f"/api/v1/invoices/{invoice_id}/status",
        headers=headers,
        json={"status": "PAID"},
    )
    assert revert_resp.status_code == 422

    # 5. Download & inline view PDF DANFE
    dl_resp = await client.get(
        f"/api/v1/invoices/{invoice_id}/files/PDF/download",
        headers=headers,
    )
    assert dl_resp.status_code == 200
    assert dl_resp.content == pdf_bytes

    view_resp = await client.get(
        f"/api/v1/invoices/{invoice_id}/files/PDF/view",
        headers=headers,
    )
    assert view_resp.status_code == 200
    assert view_resp.content == pdf_bytes
    assert "inline" in view_resp.headers.get("content-disposition", "").lower()

    invalid_type_resp = await client.get(
        f"/api/v1/invoices/{invoice_id}/files/EXE/download",
        headers=headers,
    )
    assert invalid_type_resp.status_code == 422

    # 6. Dashboard reflects counts and weekly volume grouped by registration date (created_at)
    dash_resp = await client.get("/api/v1/invoices/dashboard", headers=headers)
    assert dash_resp.status_code == 200
    dash_data = dash_resp.json()
    assert dash_data["kpis"]["cancelled_count"] == 1
    assert dash_data["kpis"]["inbound_week_delta"] == 1
    assert sum(day["inbound_count"] for day in dash_data["weekly_volume"]) == 1


async def test_invoice_rejects_invalid_magic_bytes(client: AsyncClient) -> None:
    settings = get_settings()
    tokens = await login_as(client, settings.seed_admin_username, settings.seed_admin_password)
    headers = {"Authorization": f"Bearer {tokens['access_token']}"}

    fake_pdf = await client.post(
        "/api/v1/invoices/parse-preview",
        headers=headers,
        files={"file": ("evil.pdf", b"#!/bin/sh\necho pwned", "application/pdf")},
    )
    assert fake_pdf.status_code == 422

    fake_xml = await client.post(
        "/api/v1/invoices/parse-preview",
        headers=headers,
        files={"file": ("evil.xml", b"not-xml-content", "application/xml")},
    )
    assert fake_xml.status_code == 422


async def test_invoice_idor_blocked_across_units(
    client: AsyncClient, db_session: AsyncSession
) -> None:
    settings = get_settings()
    admin_tokens = await login_as(client, settings.seed_admin_username, settings.seed_admin_password)
    admin_headers = {"Authorization": f"Bearer {admin_tokens['access_token']}"}

    create_resp = await client.post(
        "/api/v1/invoices",
        headers=admin_headers,
        files={"file": ("nfe_4128.xml", SAMPLE_NFE_XML, "application/xml")},
        data={"initial_status": "PENDING"},
    )
    assert create_resp.status_code == 201
    invoice_id = create_resp.json()["id"]

    other_unit = CompanyUnit(
        code="FILIAL_SP",
        legal_name="KMKC Filial SP Ltda",
        trade_name="Filial SP",
        cnpj="11222333000181",
        is_headquarters=False,
        is_active=True,
    )
    db_session.add(other_unit)
    await db_session.flush()

    admin_role = (await db_session.execute(select(Role).where(Role.code == "admin"))).scalar_one()
    dept = (await db_session.execute(select(Department))).scalars().first()
    assert dept is not None

    other_user = User(
        unit_id=other_unit.id,
        department_id=dept.id,
        role_id=admin_role.id,
        full_name="Gestor Filial SP",
        username="GestorFilialSP",
        password_hash=hash_password("Filial@2026!"),
        is_active=True,
    )
    db_session.add(other_user)
    await db_session.commit()

    other_tokens = await login_as(client, "GestorFilialSP", "Filial@2026!")
    other_headers = {"Authorization": f"Bearer {other_tokens['access_token']}"}

    assert (await client.get(f"/api/v1/invoices/{invoice_id}", headers=other_headers)).status_code == 404
    assert (
        await client.patch(
            f"/api/v1/invoices/{invoice_id}/status",
            headers=other_headers,
            json={"status": "PAID"},
        )
    ).status_code == 404
    assert (
        await client.patch(
            f"/api/v1/invoices/{invoice_id}",
            headers=other_headers,
            json={"invoice_number": "9999"},
        )
    ).status_code == 404
    assert (
        await client.get(f"/api/v1/invoices/{invoice_id}/files/PDF/view", headers=other_headers)
    ).status_code == 404
    assert (
        await client.delete(f"/api/v1/invoices/{invoice_id}", headers=other_headers)
    ).status_code == 404
    assert (
        await client.get(f"/api/v1/invoices/{invoice_id}/files/XML/download", headers=other_headers)
    ).status_code == 404


def _make_nfe_xml(invoice_number: str, key_suffix: str) -> bytes:
    assert len(key_suffix) == 4
    base_key = "35261212345678000190550010000041281029384756"
    new_key = base_key[:-4] + key_suffix
    return (
        SAMPLE_NFE_XML.replace(b"<nNF>4128</nNF>", f"<nNF>{invoice_number}</nNF>".encode())
        .replace(base_key.encode(), new_key.encode())
    )


async def test_batch_invoice_upload_success_and_partial_failure(client: AsyncClient) -> None:
    settings = get_settings()
    tokens = await login_as(client, settings.seed_admin_username, settings.seed_admin_password)
    headers = {"Authorization": f"Bearer {tokens['access_token']}"}

    xml_1 = _make_nfe_xml("5001", "1001")
    xml_2 = _make_nfe_xml("5002", "1002")

    metadata = [
        {"initial_status": "PAID", "receivable_percentage": "7.50"},
        {},
        {"operation_nature": "Teste lote"},
    ]

    resp = await client.post(
        "/api/v1/invoices/batch",
        headers=headers,
        data={
            "initial_status": "PENDING",
            "items_metadata": json.dumps(metadata),
        },
        files=[
            ("files", ("nfe_5001.xml", xml_1, "application/xml")),
            ("files", ("invalido.pdf", b"not-a-pdf", "application/pdf")),
            ("files", ("nfe_5002.xml", xml_2, "application/xml")),
        ],
    )
    assert resp.status_code == 200, resp.text
    payload = resp.json()
    assert payload["total"] == 3
    assert payload["succeeded"] == 2
    assert payload["failed"] == 1

    assert payload["results"][0]["success"] is True
    assert payload["results"][0]["invoice"]["invoice_number"] == "5001"
    assert payload["results"][0]["invoice"]["status"] == "PAID"
    assert payload["results"][0]["invoice"]["receivable_percentage"] == "7.50"

    assert payload["results"][1]["success"] is False
    assert payload["results"][1]["invoice"] is None
    assert "assinatura PDF" in payload["results"][1]["error"]

    assert payload["results"][2]["success"] is True
    assert payload["results"][2]["invoice"]["invoice_number"] == "5002"
    assert payload["results"][2]["invoice"]["status"] == "PENDING"
    assert payload["results"][2]["invoice"]["receivable_percentage"] == "5.00"
    assert payload["results"][2]["invoice"]["operation_nature"] == "Teste lote"


async def test_batch_invoice_upload_rejects_more_than_10_files(client: AsyncClient) -> None:
    settings = get_settings()
    assert settings.max_batch_upload_files == 10
    tokens = await login_as(client, settings.seed_admin_username, settings.seed_admin_password)
    headers = {"Authorization": f"Bearer {tokens['access_token']}"}

    files = [
        ("files", (f"nfe_{i}.xml", _make_nfe_xml(str(6000 + i), f"{2000 + i}"), "application/xml"))
        for i in range(11)
    ]
    resp = await client.post(
        "/api/v1/invoices/batch",
        headers=headers,
        data={"initial_status": "PENDING"},
        files=files,
    )
    assert resp.status_code == 422
    assert "10 arquivos" in resp.json()["error"]["message"]


async def test_upload_size_limit_is_60mb_and_enforced(
    client: AsyncClient, monkeypatch: MonkeyPatch
) -> None:
    settings = get_settings()
    assert settings.max_upload_size_bytes == 60 * 1024 * 1024

    tokens = await login_as(client, settings.seed_admin_username, settings.seed_admin_password)
    headers = {"Authorization": f"Bearer {tokens['access_token']}"}

    monkeypatch.setattr(settings, "max_upload_size_bytes", 1024 * 1024)
    oversized_pdf = b"%PDF-1.4\n" + (b"0" * (1024 * 1024 + 64))
    resp = await client.post(
        "/api/v1/invoices/parse-preview",
        headers=headers,
        files={"file": ("grande.pdf", oversized_pdf, "application/pdf")},
    )
    assert resp.status_code == 422
    assert "1 MB" in resp.json()["error"]["message"]


async def test_update_invoice_metadata_and_reject_cancelled(client: AsyncClient) -> None:
    settings = get_settings()
    tokens = await login_as(client, settings.seed_admin_username, settings.seed_admin_password)
    headers = {"Authorization": f"Bearer {tokens['access_token']}"}

    create_resp = await client.post(
        "/api/v1/invoices",
        headers=headers,
        files={"file": ("nfe_7001.xml", _make_nfe_xml("7001", "7001"), "application/xml")},
        data={"initial_status": "PENDING"},
    )
    assert create_resp.status_code == 201
    invoice_id = create_resp.json()["id"]

    update_resp = await client.patch(
        f"/api/v1/invoices/{invoice_id}",
        headers=headers,
        json={
            "invoice_number": "7001-REV",
            "series": "2",
            "operation_type": "OUTBOUND",
            "issuer_document": "12345678000190",
            "issuer_name": "Auto Pecas Meridional Atualizada Ltda",
            "total_amount": "4125.50",
            "receivable_percentage": "12.5",
            "issue_date": "2026-12-06T12:00:00-03:00",
            "created_at": "2026-12-08T12:00:00-03:00",
            "operation_nature": "Remessa revisada",
        },
    )
    assert update_resp.status_code == 200, update_resp.text
    updated = update_resp.json()
    assert updated["invoice_number"] == "7001-REV"
    assert updated["series"] == "2"
    assert updated["operation_type"] == "OUTBOUND"
    assert updated["issuer"]["legal_name"] == "Auto Pecas Meridional Atualizada Ltda"
    assert updated["total_amount"] == "4125.50"
    assert updated["receivable_percentage"] == "12.50"
    assert updated["operation_nature"] == "Remessa revisada"

    # Reject out-of-range receivable_percentage
    invalid_pct_resp = await client.patch(
        f"/api/v1/invoices/{invoice_id}",
        headers=headers,
        json={"receivable_percentage": "105"},
    )
    assert invalid_pct_resp.status_code == 422

    # Cancel invoice and ensure subsequent edits are rejected
    cancel_resp = await client.patch(
        f"/api/v1/invoices/{invoice_id}/status",
        headers=headers,
        json={"status": "CANCELLED", "reason": "Cancelada para teste"},
    )
    assert cancel_resp.status_code == 200

    blocked_resp = await client.patch(
        f"/api/v1/invoices/{invoice_id}",
        headers=headers,
        json={"invoice_number": "7001-BLOCKED"},
    )
    assert blocked_resp.status_code == 422


async def test_delete_invoice_removes_from_listing_and_allows_reupload(client: AsyncClient) -> None:
    settings = get_settings()
    tokens = await login_as(client, settings.seed_admin_username, settings.seed_admin_password)
    headers = {"Authorization": f"Bearer {tokens['access_token']}"}

    xml_bytes = _make_nfe_xml("8001", "8001")
    create_resp = await client.post(
        "/api/v1/invoices",
        headers=headers,
        files={"file": ("nfe_8001.xml", xml_bytes, "application/xml")},
        data={"initial_status": "PENDING"},
    )
    assert create_resp.status_code == 201
    invoice_id = create_resp.json()["id"]

    del_resp = await client.delete(f"/api/v1/invoices/{invoice_id}", headers=headers)
    assert del_resp.status_code == 200

    # No longer visible via detail or listing
    assert (await client.get(f"/api/v1/invoices/{invoice_id}", headers=headers)).status_code == 404
    list_resp = await client.get("/api/v1/invoices", headers=headers)
    assert list_resp.status_code == 200
    assert all(item["id"] != invoice_id for item in list_resp.json()["items"])

    # Re-uploading the same invoice XML succeeds cleanly
    reupload_resp = await client.post(
        "/api/v1/invoices",
        headers=headers,
        files={"file": ("nfe_8001.xml", xml_bytes, "application/xml")},
        data={"initial_status": "PENDING"},
    )
    assert reupload_resp.status_code == 201, reupload_resp.text
