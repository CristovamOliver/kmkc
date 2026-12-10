from collections.abc import Callable
from uuid import UUID

import jwt
from fastapi import Depends
from fastapi.security import OAuth2PasswordBearer
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.database import get_db_session
from app.core.exceptions import ForbiddenException, UnauthorizedException
from app.core.security import decode_access_token, is_access_token_revoked
from app.modules.users.models import User
from app.modules.users.repository import UserRepository
from app.modules.users.service import resolve_effective_permissions

oauth2_scheme = OAuth2PasswordBearer(tokenUrl=f"{get_settings().api_prefix}/auth/token")


async def get_authenticated_user(
    token: str = Depends(oauth2_scheme),
    session: AsyncSession = Depends(get_db_session),
) -> User:
    """Validate Bearer JWT token and load active user (allows pending password change)."""
    try:
        payload = decode_access_token(token)
        user_id = UUID(payload["sub"])
        jti = str(payload["jti"])
        issued_ns = payload.get("ts_ns")
    except (jwt.PyJWTError, ValueError, KeyError) as exc:
        raise UnauthorizedException("Token de acesso inválido ou expirado.") from exc

    if is_access_token_revoked(
        jti=jti,
        user_id=user_id,
        issued_ns=issued_ns if isinstance(issued_ns, int) else None,
    ):
        raise UnauthorizedException("Token de acesso revogado. Faça login novamente.")

    user = await UserRepository(session).get_by_id(user_id)
    if not user or not user.is_active:
        raise UnauthorizedException("Usuário inativo ou não encontrado.")
    return user


async def get_current_user(
    current_user: User = Depends(get_authenticated_user),
) -> User:
    """Return authenticated user and block portal access while a temporary password is pending."""
    if current_user.must_change_password:
        raise ForbiddenException(
            "É obrigatório alterar sua senha temporária antes de acessar o sistema."
        )
    return current_user


def require_permission(permission_code: str) -> Callable[..., User]:
    """Dependency factory enforcing a specific granular permission."""

    async def _dependency(current_user: User = Depends(get_current_user)) -> User:
        if current_user.role.code == "super_admin":
            return current_user

        if current_user.role.code == "admin":
            # Admin always retains users:manage unless explicitly checked; resolve all effective perms
            effective = set(resolve_effective_permissions(current_user))
            if permission_code not in effective and permission_code != "users:manage":
                raise ForbiddenException()
            return current_user

        effective = set(resolve_effective_permissions(current_user))
        if permission_code not in effective:
            raise ForbiddenException()
        return current_user

    return _dependency


async def require_admin(current_user: User = Depends(get_current_user)) -> User:
    """Restrict an endpoint exclusively to system administrators."""
    if current_user.role.code not in ("super_admin", "admin"):
        raise ForbiddenException("Apenas administradores do sistema podem executar esta ação.")
    return current_user


async def require_super_admin(current_user: User = Depends(get_current_user)) -> User:
    """Restrict an endpoint exclusively to super administrators."""
    if current_user.role.code != "super_admin":
        raise ForbiddenException("Apenas o Super Administrador pode acessar esta funcionalidade.")
    return current_user
