from httpx import AsyncClient

from app.core.config import get_settings
from tests.conftest import login_as
from tests.unit.test_invoice_parser import SAMPLE_NFE_XML


async def test_system_overview_super_admin_only_and_returns_metrics(client: AsyncClient) -> None:
    settings = get_settings()

    # Regular admin cannot access /api/v1/system/overview (403)
    admin_tokens = await login_as(client, settings.seed_admin_username, settings.seed_admin_password)
    admin_headers = {"Authorization": f"Bearer {admin_tokens['access_token']}"}
    assert (await client.get("/api/v1/system/overview", headers=admin_headers)).status_code == 403

    # Upload an invoice so stats are non-empty
    assert (
        await client.post(
            "/api/v1/invoices",
            headers=admin_headers,
            files={"file": ("nfe_sys.xml", SAMPLE_NFE_XML, "application/xml")},
            data={"initial_status": "PAID"},
        )
    ).status_code == 201

    # Super admin must change initial temporary password first, then can access /system/overview
    master_tokens = await login_as(
        client, settings.seed_super_admin_username, settings.seed_super_admin_password
    )
    master_headers = {"Authorization": f"Bearer {master_tokens['access_token']}"}
    assert (
        await client.post(
            "/api/v1/auth/change-password",
            headers=master_headers,
            json={
                "current_password": settings.seed_super_admin_password,
                "new_password": "MasterPersonal@2026!",
            },
        )
    ).status_code == 200

    overview_resp = await client.get("/api/v1/system/overview", headers=master_headers)
    assert overview_resp.status_code == 200, overview_resp.text
    data = overview_resp.json()
    assert data["invoices"]["active_invoices"] == 1
    assert data["invoices"]["paid_invoices"] == 1
    assert data["invoices"]["pending_invoices"] == 0
    assert "cancelled_invoices" not in data["invoices"]
    assert "inbound_invoices" not in data["invoices"]
    assert data["storage"]["xml_count"] == 1
    assert data["server"]["cpu"]["cores_logical"] >= 1


async def test_notifications_list_and_mark_read_flow(client: AsyncClient) -> None:
    settings = get_settings()
    tokens = await login_as(client, settings.seed_admin_username, settings.seed_admin_password)
    headers = {"Authorization": f"Bearer {tokens['access_token']}"}

    # Uploading an invoice generates an unread notification
    assert (
        await client.post(
            "/api/v1/invoices",
            headers=headers,
            files={"file": ("nfe_notif.xml", SAMPLE_NFE_XML, "application/xml")},
            data={"initial_status": "PENDING"},
        )
    ).status_code == 201

    list_resp = await client.get("/api/v1/notifications", headers=headers)
    assert list_resp.status_code == 200
    feed = list_resp.json()
    assert feed["unread_count"] == 1
    assert len(feed["items"]) == 1
    notif_id = feed["items"][0]["id"]

    # Mark single notification as read
    mark_resp = await client.post(f"/api/v1/notifications/{notif_id}/read", headers=headers)
    assert mark_resp.status_code == 200
    assert mark_resp.json()["is_read"] is True

    # Feed now shows 0 unread
    after_resp = await client.get("/api/v1/notifications", headers=headers)
    assert after_resp.status_code == 200
    assert after_resp.json()["unread_count"] == 0

    # Mark all read succeeds cleanly
    read_all_resp = await client.post("/api/v1/notifications/read-all", headers=headers)
    assert read_all_resp.status_code == 200
