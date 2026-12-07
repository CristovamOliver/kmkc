from httpx import AsyncClient

from app.core.config import get_settings
from tests.conftest import login_as


async def test_admin_creates_standard_user_with_permission_override(client: AsyncClient) -> None:
    settings = get_settings()
    admin_tokens = await login_as(client, settings.seed_admin_email, settings.seed_admin_password)
    admin_headers = {"Authorization": f"Bearer {admin_tokens['access_token']}"}

    meta_resp = await client.get("/api/v1/users/metadata", headers=admin_headers)
    assert meta_resp.status_code == 200
    dept_id = meta_resp.json()["departments"][0]["id"]

    create_resp = await client.post(
        "/api/v1/users",
        headers=admin_headers,
        json={
            "full_name": "Mariana Santos",
            "email": "mariana.santos@kmkctransportes.com.br",
            "password": "User@2026!",
            "role_code": "user",
            "department_id": dept_id,
            "permission_overrides": [{"permission_code": "invoices:cancel", "granted": True}],
        },
    )
    assert create_resp.status_code == 201
    created = create_resp.json()
    assert created["role"]["code"] == "user"
    assert "invoices:cancel" in created["permissions"]
    assert "users:manage" not in created["permissions"]

    # Standard user cannot access user management endpoints
    user_tokens = await login_as(client, "mariana.santos@kmkctransportes.com.br", "User@2026!")
    user_headers = {"Authorization": f"Bearer {user_tokens['access_token']}"}
    forbidden_resp = await client.get("/api/v1/users", headers=user_headers)
    assert forbidden_resp.status_code == 403

    # Admin can deactivate standard user
    deact_resp = await client.post(
        f"/api/v1/users/{created['id']}/deactivate",
        headers=admin_headers,
    )
    assert deact_resp.status_code == 200
    assert deact_resp.json()["is_active"] is False
