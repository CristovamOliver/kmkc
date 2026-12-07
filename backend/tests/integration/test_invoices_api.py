from httpx import AsyncClient

from app.core.config import get_settings
from tests.conftest import login_as
from tests.unit.test_invoice_parser import SAMPLE_NFE_XML, _build_danfe_pdf_bytes


async def test_invoice_upload_status_lifecycle_and_download(client: AsyncClient) -> None:
    settings = get_settings()
    tokens = await login_as(client, settings.seed_admin_email, settings.seed_admin_password)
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

    # 5. Download PDF DANFE
    dl_resp = await client.get(
        f"/api/v1/invoices/{invoice_id}/files/PDF/download",
        headers=headers,
    )
    assert dl_resp.status_code == 200
    assert dl_resp.content == pdf_bytes

    # 6. Dashboard reflects counts
    dash_resp = await client.get("/api/v1/invoices/dashboard", headers=headers)
    assert dash_resp.status_code == 200
    assert dash_resp.json()["kpis"]["cancelled_count"] == 1
