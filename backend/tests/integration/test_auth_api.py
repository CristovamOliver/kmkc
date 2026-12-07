from httpx import AsyncClient
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.security import generate_opaque_token, hash_token
from app.modules.auth.models import PasswordResetToken
from app.modules.users.models import User


async def test_login_refresh_and_logout_flow(client: AsyncClient) -> None:
    settings = get_settings()
    login_resp = await client.post(
        "/api/v1/auth/login",
        json={
            "email": settings.seed_admin_email,
            "password": settings.seed_admin_password,
            "remember_me": True,
        },
    )
    assert login_resp.status_code == 200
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
    assert me_resp.json()["email"] == settings.seed_admin_email

    # Refresh token rotation
    refresh_resp = await client.post(
        "/api/v1/auth/refresh",
        json={"refresh_token": data["refresh_token"]},
    )
    assert refresh_resp.status_code == 200
    new_data = refresh_resp.json()
    assert new_data["refresh_token"] != data["refresh_token"]

    # Old refresh token is now revoked
    reuse_resp = await client.post(
        "/api/v1/auth/refresh",
        json={"refresh_token": data["refresh_token"]},
    )
    assert reuse_resp.status_code == 401

    # Logout revokes current token
    logout_resp = await client.post(
        "/api/v1/auth/logout",
        json={"refresh_token": new_data["refresh_token"]},
    )
    assert logout_resp.status_code == 200


async def test_password_reset_flow(client: AsyncClient, db_session: AsyncSession) -> None:
    settings = get_settings()
    user = (
        await db_session.execute(select(User).where(User.email == settings.seed_admin_email))
    ).scalar_one()

    from datetime import UTC, datetime, timedelta

    raw_token = generate_opaque_token(32)
    db_session.add(
        PasswordResetToken(
            user_id=user.id,
            token_hash=hash_token(raw_token),
            expires_at=datetime.now(UTC) + timedelta(minutes=15),
        )
    )
    await db_session.commit()

    reset_resp = await client.post(
        "/api/v1/auth/reset-password",
        json={"token": raw_token, "new_password": "NovaSenha@2026"},
    )
    assert reset_resp.status_code == 200

    # Login with new password succeeds
    login_resp = await client.post(
        "/api/v1/auth/login",
        json={"email": settings.seed_admin_email, "password": "NovaSenha@2026"},
    )
    assert login_resp.status_code == 200
