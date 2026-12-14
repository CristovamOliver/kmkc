from httpx import AsyncClient
from pytest import MonkeyPatch
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.rate_limit import reset_rate_limiter
from app.core.security import hash_password
from app.modules.users.models import Role, User
from tests.conftest import login_as


async def test_login_refresh_and_logout_flow(client: AsyncClient) -> None:
    settings = get_settings()
    login_resp = await client.post(
        "/api/v1/auth/login",
        json={
            "username": settings.seed_admin_username.upper(),
            "password": settings.seed_admin_password,
            "remember_me": True,
        },
    )
    assert login_resp.status_code == 200
    assert login_resp.headers.get("x-content-type-options") == "nosniff"
    assert login_resp.headers.get("x-frame-options") == "DENY"
    assert login_resp.headers.get("cache-control") == "no-store"
    data = login_resp.json()
    assert data["access_token"]
    assert data["refresh_token"]
    assert data["user"]["role"]["code"] == "admin"

    # /auth/me with Bearer token
    me_resp = await client.get(
        "/api/v1/auth/me",
        headers={"Authorization": f"Bearer {data['access_token']}"},
    )
    assert me_resp.status_code == 200
    assert me_resp.json()["username"] == settings.seed_admin_username

    # Refresh token rotation
    refresh_resp = await client.post(
        "/api/v1/auth/refresh",
        json={"refresh_token": data["refresh_token"]},
    )
    assert refresh_resp.status_code == 200
    new_data = refresh_resp.json()
    assert new_data["refresh_token"] != data["refresh_token"]

    # Unauthenticated logout must be rejected (401)
    unauth_logout = await client.post(
        "/api/v1/auth/logout",
        json={"refresh_token": new_data["refresh_token"]},
    )
    assert unauth_logout.status_code == 401

    # Authenticated logout revokes current refresh token AND immediately invalidates access JWT
    logout_resp = await client.post(
        "/api/v1/auth/logout",
        headers={"Authorization": f"Bearer {new_data['access_token']}"},
        json={"refresh_token": new_data["refresh_token"]},
    )
    assert logout_resp.status_code == 200

    # Revoked access JWT must be rejected immediately
    me_after_logout = await client.get(
        "/api/v1/auth/me",
        headers={"Authorization": f"Bearer {new_data['access_token']}"},
    )
    assert me_after_logout.status_code == 401

    # Refresh after logout must fail
    after_logout_refresh = await client.post(
        "/api/v1/auth/refresh",
        json={"refresh_token": new_data["refresh_token"]},
    )
    assert after_logout_refresh.status_code == 401


async def test_refresh_token_reuse_revokes_all_sessions(client: AsyncClient) -> None:
    settings = get_settings()
    tokens = await login_as(client, settings.seed_admin_username, settings.seed_admin_password)

    rotated = await client.post(
        "/api/v1/auth/refresh",
        json={"refresh_token": tokens["refresh_token"]},
    )
    assert rotated.status_code == 200
    new_refresh = rotated.json()["refresh_token"]

    # Replay the already-revoked refresh token -> must fail AND revoke all sessions
    replay = await client.post(
        "/api/v1/auth/refresh",
        json={"refresh_token": tokens["refresh_token"]},
    )
    assert replay.status_code == 401

    # Even the newly rotated token must now be revoked due to reuse detection
    subsequent = await client.post(
        "/api/v1/auth/refresh",
        json={"refresh_token": new_refresh},
    )
    assert subsequent.status_code == 401


async def test_logout_blocks_revoking_another_users_token(
    client: AsyncClient, db_session: AsyncSession
) -> None:
    settings = get_settings()
    admin_tokens = await login_as(client, settings.seed_admin_username, settings.seed_admin_password)

    user_role = (await db_session.execute(select(Role).where(Role.code == "user"))).scalar_one()

    other = User(
        role_id=user_role.id,
        full_name="Outro Colaborador",
        username="OutroColaborador",
        password_hash=hash_password("Outro@2026!"),
        is_active=True,
    )
    db_session.add(other)
    await db_session.commit()

    other_tokens = await login_as(client, "OutroColaborador", "Outro@2026!")

    # User B tries to revoke User A's refresh token -> 403 Forbidden
    hijack_resp = await client.post(
        "/api/v1/auth/logout",
        headers={"Authorization": f"Bearer {other_tokens['access_token']}"},
        json={"refresh_token": admin_tokens["refresh_token"]},
    )
    assert hijack_resp.status_code == 403

    # Admin's refresh token remains valid
    still_valid = await client.post(
        "/api/v1/auth/refresh",
        json={"refresh_token": admin_tokens["refresh_token"]},
    )
    assert still_valid.status_code == 200


async def test_login_rate_limiting_enforced(
    client: AsyncClient, monkeypatch: MonkeyPatch
) -> None:
    settings = get_settings()
    monkeypatch.setattr(settings, "rate_limit_enabled", True)
    reset_rate_limiter()

    for _ in range(10):
        resp = await client.post(
            "/api/v1/auth/login",
            json={"username": "UsuarioInexistente", "password": "wrong-password"},
        )
        assert resp.status_code == 401

    limited = await client.post(
        "/api/v1/auth/login",
        json={"username": "UsuarioInexistente", "password": "wrong-password"},
    )
    assert limited.status_code == 429
    assert "retry-after" in {k.lower() for k in limited.headers.keys()}


async def test_password_recovery_endpoints_removed(client: AsyncClient) -> None:
    assert (
        await client.post("/api/v1/auth/forgot-password", json={"email": "a@b.com"})
    ).status_code == 404
    assert (
        await client.post(
            "/api/v1/auth/reset-password",
            json={"token": "x" * 24, "new_password": "NovaSenha@2026"},
        )
    ).status_code == 404


async def test_user_voluntary_change_password_flow(client: AsyncClient) -> None:
    settings = get_settings()
    tokens = await login_as(client, settings.seed_admin_username, settings.seed_admin_password)
    other_device = await login_as(client, settings.seed_admin_username, settings.seed_admin_password)
    headers = {"Authorization": f"Bearer {tokens['access_token']}"}

    # Wrong current password -> 422
    wrong_resp = await client.post(
        "/api/v1/auth/change-password",
        headers=headers,
        json={
            "current_password": "WrongPassword@2026!",
            "new_password": "AdminNova@2026!",
        },
    )
    assert wrong_resp.status_code == 422

    # Same password as current -> 422
    same_resp = await client.post(
        "/api/v1/auth/change-password",
        headers=headers,
        json={
            "current_password": settings.seed_admin_password,
            "new_password": settings.seed_admin_password,
        },
    )
    assert same_resp.status_code == 422

    # Valid voluntary password change succeeds, keeps current session usable, and revokes other sessions
    ok_resp = await client.post(
        "/api/v1/auth/change-password",
        headers=headers,
        json={
            "current_password": settings.seed_admin_password,
            "new_password": "AdminNova@2026!",
            "current_refresh_token": tokens["refresh_token"],
        },
    )
    assert ok_resp.status_code == 200
    assert ok_resp.json()["must_change_password"] is False
    assert (await client.get("/api/v1/auth/me", headers=headers)).status_code == 200

    # Current device's refresh token remains valid while other device's token was revoked
    own_refresh = await client.post(
        "/api/v1/auth/refresh",
        json={"refresh_token": tokens["refresh_token"]},
    )
    assert own_refresh.status_code == 200
    other_refresh = await client.post(
        "/api/v1/auth/refresh",
        json={"refresh_token": other_device["refresh_token"]},
    )
    assert other_refresh.status_code == 401

    # Old password fails; new password logs in cleanly
    old_login = await client.post(
        "/api/v1/auth/login",
        json={"username": settings.seed_admin_username, "password": settings.seed_admin_password},
    )
    assert old_login.status_code == 401
    new_tokens = await login_as(client, settings.seed_admin_username, "AdminNova@2026!")
    assert new_tokens["user"]["must_change_password"] is False
