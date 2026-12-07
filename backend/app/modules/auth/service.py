import asyncio
import logging
import smtplib
from datetime import UTC, datetime, timedelta
from email.message import EmailMessage

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.exceptions import UnauthorizedException, ValidationAppException
from app.core.security import (
    create_access_token,
    generate_opaque_token,
    hash_password,
    hash_token,
    verify_password,
)
from app.modules.auth.models import PasswordResetToken, RefreshToken
from app.modules.auth.repository import AuthRepository
from app.modules.auth.schemas import TokenResponse
from app.modules.users.repository import UserRepository
from app.modules.users.service import resolve_effective_permissions, to_user_out

logger = logging.getLogger("kmkc.auth")


def _ensure_utc(dt: datetime) -> datetime:
    """Normalize naive datetimes (e.g. SQLite test driver) to UTC."""
    if dt.tzinfo is None:
        return dt.replace(tzinfo=UTC)
    return dt


class AuthService:
    """Authentication, token rotation, and password recovery use cases."""

    def __init__(self, session: AsyncSession) -> None:
        self.session = session
        self.auth_repo = AuthRepository(session)
        self.user_repo = UserRepository(session)
        self.settings = get_settings()

    async def login(
        self,
        email: str,
        password: str,
        remember_me: bool = False,
        user_agent: str | None = None,
        ip_address: str | None = None,
    ) -> TokenResponse:
        user = await self.user_repo.get_by_email(email)
        if not user or not verify_password(password, user.password_hash):
            raise UnauthorizedException("E-mail ou senha inválidos.")
        if not user.is_active:
            raise UnauthorizedException("Conta desativada. Procure o administrador.")

        permissions = resolve_effective_permissions(user)
        access_token, expires_in = create_access_token(
            subject=user.id,
            role=user.role.code,
            permissions=permissions,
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
        token_entity = await self.auth_repo.get_refresh_token_by_hash(hash_token(raw_refresh_token))
        if not token_entity or token_entity.revoked_at is not None:
            raise UnauthorizedException("Sessão inválida ou encerrada.")
        if _ensure_utc(token_entity.expires_at) <= datetime.now(UTC):
            raise UnauthorizedException("Sessão expirada. Faça login novamente.")

        user = await self.user_repo.get_by_id(token_entity.user_id)
        if not user or not user.is_active:
            raise UnauthorizedException("Usuário inativo ou não encontrado.")

        await self.auth_repo.revoke_refresh_token(token_entity)

        permissions = resolve_effective_permissions(user)
        access_token, expires_in = create_access_token(
            subject=user.id,
            role=user.role.code,
            permissions=permissions,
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

    async def logout(self, raw_refresh_token: str) -> None:
        token_entity = await self.auth_repo.get_refresh_token_by_hash(hash_token(raw_refresh_token))
        if token_entity and token_entity.revoked_at is None:
            await self.auth_repo.revoke_refresh_token(token_entity)
            await self.session.commit()

    async def request_password_reset(self, email: str) -> None:
        user = await self.user_repo.get_by_email(email)
        if not user or not user.is_active:
            return

        raw_token = generate_opaque_token(32)
        reset_entity = PasswordResetToken(
            user_id=user.id,
            token_hash=hash_token(raw_token),
            expires_at=datetime.now(UTC) + timedelta(minutes=self.settings.password_reset_expire_minutes),
        )
        await self.auth_repo.create_password_reset_token(reset_entity)
        await self.session.commit()

        reset_link = f"{self.settings.frontend_base_url.rstrip('/')}/redefinir-senha?token={raw_token}"
        await self._dispatch_reset_email(user.email, user.full_name, reset_link)

    async def _dispatch_reset_email(self, to_email: str, full_name: str, reset_link: str) -> None:
        if not self.settings.smtp_host:
            if self.settings.environment == "development" or self.settings.debug:
                logger.info(
                    "Password reset link generated (SMTP disabled in development)",
                    extra={"extra_data": {"email": to_email, "reset_link": reset_link}},
                )
            else:
                logger.warning(
                    "SMTP not configured; password reset e-mail was not sent",
                    extra={"extra_data": {"email": to_email}},
                )
            return

        msg = EmailMessage()
        msg["Subject"] = "KMKC Notas — Redefinição de senha"
        msg["From"] = self.settings.smtp_from_email
        msg["To"] = to_email
        msg.set_content(
            f"Olá, {full_name}.\n\n"
            f"Recebemos uma solicitação para redefinir sua senha no portal KMKC Notas.\n"
            f"Acesse o link abaixo (válido por {self.settings.password_reset_expire_minutes} minutos):\n\n"
            f"{reset_link}\n\n"
            "Se você não solicitou esta alteração, ignore este e-mail."
        )
        try:
            await asyncio.to_thread(self._send_smtp_message, msg)
        except Exception:
            logger.exception(
                "Failed to send password reset e-mail",
                extra={"extra_data": {"email": to_email}},
            )

    def _send_smtp_message(self, msg: EmailMessage) -> None:
        with smtplib.SMTP(self.settings.smtp_host, self.settings.smtp_port, timeout=10) as smtp:
            if self.settings.smtp_use_tls:
                smtp.starttls()
            if self.settings.smtp_user:
                smtp.login(self.settings.smtp_user, self.settings.smtp_password)
            smtp.send_message(msg)

    async def reset_password(self, raw_token: str, new_password: str) -> None:
        reset_entity = await self.auth_repo.get_password_reset_token_by_hash(hash_token(raw_token))
        if not reset_entity or reset_entity.used_at is not None:
            raise ValidationAppException("Token de recuperação inválido ou já utilizado.")
        if _ensure_utc(reset_entity.expires_at) <= datetime.now(UTC):
            raise ValidationAppException("Token de recuperação expirado. Solicite um novo link.")

        user = await self.user_repo.get_by_id(reset_entity.user_id)
        if not user or not user.is_active:
            raise ValidationAppException("Usuário inválido ou desativado.")

        user.password_hash = hash_password(new_password)
        reset_entity.used_at = datetime.now(UTC)
        await self.auth_repo.revoke_all_user_refresh_tokens(user.id)
        await self.session.commit()
