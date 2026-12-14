import logging
from datetime import UTC, datetime, timedelta
from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.exceptions import ForbiddenException, UnauthorizedException, ValidationAppException
from app.core.security import (
    create_access_token,
    decode_access_token,
    generate_opaque_token,
    hash_password,
    hash_token,
    revoke_access_token_jti,
    revoke_user_access_tokens,
    verify_dummy_password,
    verify_password,
)
from app.modules.auth.models import RefreshToken
from app.modules.auth.repository import AuthRepository
from app.modules.auth.schemas import TokenResponse
from app.modules.users.repository import UserRepository
from app.modules.users.service import to_user_out

logger = logging.getLogger("kmkc.auth")


def _ensure_utc(dt: datetime) -> datetime:
    """Normalize naive datetimes (e.g. SQLite test driver) to UTC."""
    if dt.tzinfo is None:
        return dt.replace(tzinfo=UTC)
    return dt


class AuthService:
    """Authentication and refresh token rotation use cases."""

    def __init__(self, session: AsyncSession) -> None:
        self.session = session
        self.auth_repo = AuthRepository(session)
        self.user_repo = UserRepository(session)
        self.settings = get_settings()

    async def login(
        self,
        username: str,
        password: str,
        remember_me: bool = False,
        user_agent: str | None = None,
        ip_address: str | None = None,
    ) -> TokenResponse:
        user = await self.user_repo.get_by_username(username)
        if not user:
            verify_dummy_password(password)
            raise UnauthorizedException("Usuário ou senha inválidos.")
        if not verify_password(password, user.password_hash):
            raise UnauthorizedException("Usuário ou senha inválidos.")
        if not user.is_active:
            raise UnauthorizedException("Conta desativada. Procure o administrador.")

        access_token, expires_in = create_access_token(
            subject=user.id,
            role=user.role.code,
        )

        raw_refresh = generate_opaque_token()
        days = (
            self.settings.refresh_token_remember_days
            if remember_me
            else self.settings.refresh_token_expire_days
        )
        refresh_entity = RefreshToken(
            user_id=user.id,
            token_hash=hash_token(raw_refresh),
            remember_me=remember_me,
            expires_at=datetime.now(UTC) + timedelta(days=days),
            user_agent=user_agent[:512] if user_agent else None,
            ip_address=ip_address,
        )
        await self.auth_repo.create_refresh_token(refresh_entity)

        user.last_login_at = datetime.now(UTC)
        await self.session.commit()

        return TokenResponse(
            access_token=access_token,
            refresh_token=raw_refresh,
            expires_in=expires_in,
            user=to_user_out(user),
        )

    async def refresh_session(
        self,
        raw_refresh_token: str,
        user_agent: str | None = None,
        ip_address: str | None = None,
    ) -> TokenResponse:
        token_entity = await self.auth_repo.get_refresh_token_by_hash(
            hash_token(raw_refresh_token), for_update=True
        )
        if not token_entity:
            raise UnauthorizedException("Sessão inválida ou encerrada.")
        if token_entity.revoked_at is not None:
            logger.warning(
                "Revoked refresh token reuse detected; revoking all active sessions for user",
                extra={"extra_data": {"user_id": str(token_entity.user_id)}},
            )
            await self.auth_repo.revoke_all_user_refresh_tokens(token_entity.user_id)
            revoke_user_access_tokens(token_entity.user_id)
            await self.session.commit()
            raise UnauthorizedException("Sessão inválida ou encerrada. Faça login novamente.")
        if _ensure_utc(token_entity.expires_at) <= datetime.now(UTC):
            raise UnauthorizedException("Sessão expirada. Faça login novamente.")

        user = await self.user_repo.get_by_id(token_entity.user_id)
        if not user or not user.is_active:
            raise UnauthorizedException("Usuário inativo ou não encontrado.")

        await self.auth_repo.revoke_refresh_token(token_entity)

        access_token, expires_in = create_access_token(
            subject=user.id,
            role=user.role.code,
        )

        new_raw_refresh = generate_opaque_token()
        days = (
            self.settings.refresh_token_remember_days
            if token_entity.remember_me
            else self.settings.refresh_token_expire_days
        )
        await self.auth_repo.create_refresh_token(
            RefreshToken(
                user_id=user.id,
                token_hash=hash_token(new_raw_refresh),
                remember_me=token_entity.remember_me,
                expires_at=datetime.now(UTC) + timedelta(days=days),
                user_agent=user_agent[:512] if user_agent else None,
                ip_address=ip_address,
            )
        )
        await self.session.commit()

        return TokenResponse(
            access_token=access_token,
            refresh_token=new_raw_refresh,
            expires_in=expires_in,
            user=to_user_out(user),
        )

    async def logout(
        self, raw_refresh_token: str, user_id: UUID, raw_access_token: str | None = None
    ) -> None:
        token_entity = await self.auth_repo.get_refresh_token_by_hash(
            hash_token(raw_refresh_token), for_update=True
        )
        if token_entity and token_entity.user_id != user_id:
            raise ForbiddenException("Token de sessão não pertence ao usuário autenticado.")
        if token_entity and token_entity.revoked_at is None:
            await self.auth_repo.revoke_refresh_token(token_entity)
            await self.session.commit()

        if raw_access_token:
            try:
                payload = decode_access_token(raw_access_token)
                revoke_access_token_jti(str(payload["jti"]), float(payload["exp"]))
            except Exception:
                pass

    async def change_password(
        self,
        user_id: UUID,
        current_password: str,
        new_password: str,
        current_refresh_token: str | None = None,
    ):
        user = await self.user_repo.get_by_id(user_id)
        if not user or not user.is_active:
            raise UnauthorizedException("Usuário inativo ou não encontrado.")
        if not verify_password(current_password, user.password_hash):
            raise ValidationAppException("A senha atual informada está incorreta.")
        if current_password == new_password:
            raise ValidationAppException("A nova senha deve ser diferente da senha atual.")

        user.password_hash = hash_password(new_password)
        user.must_change_password = False
        exclude_hash = hash_token(current_refresh_token) if current_refresh_token else None
        await self.auth_repo.revoke_all_user_refresh_tokens(
            user.id, exclude_token_hash=exclude_hash
        )
        await self.session.commit()
        refreshed = await self.user_repo.get_by_id(user.id)
        assert refreshed is not None
        return to_user_out(refreshed)
