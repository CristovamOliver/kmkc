from httpx import AsyncClient

from app.core.config import get_settings
from tests.conftest import login_as


async def test_admin_creates_standard_user_with_permission_override(client: AsyncClient) -> None:
    settings = get_settings()
    admin_tokens = await login_as(client, settings.seed_admin_username, settings.seed_admin_password)
    admin_headers = {"Authorization": f"Bearer {admin_tokens['access_token']}"}

    meta_resp = await client.get("/api/v1/users/metadata", headers=admin_headers)
    assert meta_resp.status_code == 200
    meta_data = meta_resp.json()
    assert "departments" not in meta_data
    assert "units" not in meta_data
    perm_codes = {p["code"] for p in meta_data["permissions"]}
    assert "invoices:delete" in perm_codes
    assert "invoices:cancel" not in perm_codes

    create_resp = await client.post(
        "/api/v1/users",
        headers=admin_headers,
        json={
            "full_name": "Mariana Santos",
            "username": "MarianaSantos",
            "password": "User@2026!",
            "role_code": "user",
            "permission_overrides": [{"permission_code": "invoices:delete", "granted": True}],
        },
    )
    assert create_resp.status_code == 201
    created = create_resp.json()
    assert created["role"]["code"] == "user"
    assert created["must_change_password"] is True
    assert "invoices:delete" in created["permissions"]
    assert "users:manage" not in created["permissions"]

    # Newly created user must change temporary password before accessing portal endpoints
    user_tokens = await login_as(client, "MarianaSantos", "User@2026!")
    assert user_tokens["user"]["must_change_password"] is True
    user_headers = {"Authorization": f"Bearer {user_tokens['access_token']}"}
    assert (await client.get("/api/v1/auth/me", headers=user_headers)).status_code == 200
    assert (await client.get("/api/v1/invoices", headers=user_headers)).status_code == 403

    # Completing mandatory password change unlocks portal endpoints
    first_change = await client.post(
        "/api/v1/auth/change-password",
        headers=user_headers,
        json={"current_password": "User@2026!", "new_password": "MarianaPersonal@2026!"},
    )
    assert first_change.status_code == 200
    assert first_change.json()["must_change_password"] is False
    assert (await client.get("/api/v1/invoices", headers=user_headers)).status_code == 200

    # Standard user cannot access user management or metadata endpoints
    forbidden_resp = await client.get("/api/v1/users", headers=user_headers)
    assert forbidden_resp.status_code == 403
    assert (await client.get("/api/v1/users/metadata", headers=user_headers)).status_code == 403

    # Admin changing user password must flag must_change_password=True and immediately revoke sessions
    pw_resp = await client.patch(
        f"/api/v1/users/{created['id']}",
        headers=admin_headers,
        json={"password": "NewUser@2026!"},
    )
    assert pw_resp.status_code == 200
    assert pw_resp.json()["must_change_password"] is True
    assert (await client.get("/api/v1/auth/me", headers=user_headers)).status_code == 401
    assert (
        await client.post("/api/v1/auth/refresh", json={"refresh_token": user_tokens["refresh_token"]})
    ).status_code == 401

    # Re-login with admin-reset temporary password succeeds (case-insensitive username) and requires reset
    user_tokens = await login_as(client, "marianasantos", "NewUser@2026!")
    assert user_tokens["user"]["must_change_password"] is True
    temp_headers = {"Authorization": f"Bearer {user_tokens['access_token']}"}
    assert (await client.get("/api/v1/invoices", headers=temp_headers)).status_code == 403

    # User replaces temporary password with their own permanent password
    second_change = await client.post(
        "/api/v1/auth/change-password",
        headers=temp_headers,
        json={"current_password": "NewUser@2026!", "new_password": "MarianaFinal@2026!"},
    )
    assert second_change.status_code == 200
    assert second_change.json()["must_change_password"] is False
    assert (await client.get("/api/v1/invoices", headers=temp_headers)).status_code == 200

    # Temporary password no longer works; new permanent password works
    old_pw_login = await client.post(
        "/api/v1/auth/login",
        json={"username": "MarianaSantos", "password": "NewUser@2026!"},
    )
    assert old_pw_login.status_code == 401
    user_tokens = await login_as(client, "MarianaSantos", "MarianaFinal@2026!")
    assert user_tokens["user"]["must_change_password"] is False

    # Admin can deactivate standard user, which must revoke active refresh tokens
    deact_resp = await client.post(
        f"/api/v1/users/{created['id']}/deactivate",
        headers=admin_headers,
    )
    assert deact_resp.status_code == 200
    assert deact_resp.json()["is_active"] is False

    revoked_refresh = await client.post(
        "/api/v1/auth/refresh",
        json={"refresh_token": user_tokens["refresh_token"]},
    )
    assert revoked_refresh.status_code == 401


async def test_users_privilege_escalation_blocked(client: AsyncClient) -> None:
    settings = get_settings()
    admin_tokens = await login_as(client, settings.seed_admin_username, settings.seed_admin_password)
    admin_headers = {"Authorization": f"Bearer {admin_tokens['access_token']}"}
    admin_id = admin_tokens["user"]["id"]

    # Standard user CANNOT receive users:manage permission on create or update
    delegated_resp = await client.post(
        "/api/v1/users",
        headers=admin_headers,
        json={
            "full_name": "Gestor Delegado",
            "username": "GestorDelegado",
            "password": "User@2026!",
            "role_code": "user",
            "permission_overrides": [{"permission_code": "users:manage", "granted": True}],
        },
    )
    assert delegated_resp.status_code == 403

    standard_resp = await client.post(
        "/api/v1/users",
        headers=admin_headers,
        json={
            "full_name": "Colaborador Padrao",
            "username": "ColaboradorPadrao",
            "password": "User@2026!",
            "role_code": "user",
        },
    )
    assert standard_resp.status_code == 201
    standard_id = standard_resp.json()["id"]

    grant_manage_resp = await client.patch(
        f"/api/v1/users/{standard_id}",
        headers=admin_headers,
        json={
            "permission_overrides": [{"permission_code": "users:manage", "granted": True}],
        },
    )
    assert grant_manage_resp.status_code == 403

    standard_tokens = await login_as(client, "ColaboradorPadrao", "User@2026!")
    standard_headers = {"Authorization": f"Bearer {standard_tokens['access_token']}"}
    assert (
        await client.post(
            "/api/v1/auth/change-password",
            headers=standard_headers,
            json={"current_password": "User@2026!", "new_password": "ColabPersonal@2026!"},
        )
    ).status_code == 200

    # Standard user CANNOT create an admin or edit/deactivate an admin
    create_admin = await client.post(
        "/api/v1/users",
        headers=standard_headers,
        json={
            "full_name": "Fake Admin",
            "username": "FakeAdmin",
            "password": "User@2026!",
            "role_code": "admin",
        },
    )
    assert create_admin.status_code == 403

    edit_admin = await client.patch(
        f"/api/v1/users/{admin_id}",
        headers=standard_headers,
        json={"full_name": "Hacked"},
    )
    assert edit_admin.status_code == 403

    deact_admin = await client.post(
        f"/api/v1/users/{admin_id}/deactivate",
        headers=standard_headers,
    )
    assert deact_admin.status_code == 403

    # Orphaned GET /users/{id} route no longer exists (405 Method Not Allowed)
    assert (await client.get(f"/api/v1/users/{admin_id}", headers=admin_headers)).status_code == 405


async def test_username_validation_rules(client: AsyncClient) -> None:
    settings = get_settings()
    admin_tokens = await login_as(client, settings.seed_admin_username, settings.seed_admin_password)
    admin_headers = {"Authorization": f"Bearer {admin_tokens['access_token']}"}

    # Valid 20-char mixed-case ASCII letters
    valid_resp = await client.post(
        "/api/v1/users",
        headers=admin_headers,
        json={
            "full_name": "Usuario Valido",
            "username": "AbCdEfGhIjKlMnOpQrSt",
            "password": "User@2026!",
            "role_code": "user",
        },
    )
    assert valid_resp.status_code == 201, valid_resp.text
    assert valid_resp.json()["username"] == "AbCdEfGhIjKlMnOpQrSt"

    # Case-insensitive uniqueness conflict (409)
    dup_resp = await client.post(
        "/api/v1/users",
        headers=admin_headers,
        json={
            "full_name": "Usuario Duplicado",
            "username": "abcdefghijklmnopqrst",
            "password": "User@2026!",
            "role_code": "user",
        },
    )
    assert dup_resp.status_code == 409

    invalid_usernames = [
        "",
        "A",
        "Abcdefghijklmnopqrstu",  # 21 chars
        "lucas oliveira",
        " lucas",
        "lucas ",
        "lucas.oliveira",
        "lucas_oliveira",
        "lucas-oliveira",
        "lucas123",
        "12345",
        "João",
        "José",
        "Aliança",
        "Érica",
        "lucas@kmkc",
        "lucas#um",
        "lucas$um",
        "lucas%um",
        "lucas&um",
        "lucas..a",
        "lucas__a",
        "lucas--a",
        ".lucas",
        "lucas.",
        "_lucas",
        "lucas_",
        "-lucas",
        "lucas-",
    ]
    for bad_username in invalid_usernames:
        resp = await client.post(
            "/api/v1/users",
            headers=admin_headers,
            json={
                "full_name": "Teste Invalido",
                "username": bad_username,
                "password": "User@2026!",
                "role_code": "user",
            },
        )
        assert resp.status_code == 422, f"Expected 422 for {bad_username!r}, got {resp.status_code}"
