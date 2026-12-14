from fastapi import APIRouter, Depends, Request
from fastapi.security import OAuth2PasswordRequestForm
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db_session
from app.core.dependencies import get_authenticated_user, oauth2_scheme
from app.core.rate_limit import extract_client_ip, rate_limit
from app.modules.auth.schemas import (
    ChangePasswordRequest,
    LoginRequest,
    LogoutRequest,
    RefreshTokenRequest,
    TokenResponse,
)
from app.modules.auth.service import AuthService
from app.modules.users.models import User
from app.modules.users.schemas import UserOut
from app.modules.users.service import to_user_out
from app.shared.schemas import MessageResponse

router = APIRouter(prefix="/auth", tags=["Autenticação"])


@router.post("/token", response_model=TokenResponse, include_in_schema=True)
async def oauth2_token(
    request: Request,
    form_data: OAuth2PasswordRequestForm = Depends(),
    _: None = Depends(rate_limit("auth_login", max_requests=10, window_seconds=60)),
    session: AsyncSession = Depends(get_db_session),
) -> TokenResponse:
    """OAuth2 password flow token endpoint (Swagger UI compatible)."""
    return await AuthService(session).login(
        username=form_data.username,
        password=form_data.password,
        remember_me=False,
        user_agent=request.headers.get("user-agent"),
        ip_address=extract_client_ip(request),
    )


@router.post("/login", response_model=TokenResponse)
async def login(
    payload: LoginRequest,
    request: Request,
    _: None = Depends(rate_limit("auth_login", max_requests=10, window_seconds=60)),
    session: AsyncSession = Depends(get_db_session),
) -> TokenResponse:
    """Authenticate user with username, password, and optional persistent session."""
    return await AuthService(session).login(
        username=payload.username,
        password=payload.password,
        remember_me=payload.remember_me,
        user_agent=request.headers.get("user-agent"),
        ip_address=extract_client_ip(request),
    )


@router.post("/refresh", response_model=TokenResponse)
async def refresh_token(
    payload: RefreshTokenRequest,
    request: Request,
    _: None = Depends(rate_limit("auth_refresh", max_requests=30, window_seconds=60)),
    session: AsyncSession = Depends(get_db_session),
) -> TokenResponse:
    """Rotate refresh token and issue a fresh JWT access token."""
    return await AuthService(session).refresh_session(
        raw_refresh_token=payload.refresh_token,
        user_agent=request.headers.get("user-agent"),
        ip_address=extract_client_ip(request),
    )


@router.post("/logout", response_model=MessageResponse)
async def logout(
    payload: LogoutRequest,
    token: str = Depends(oauth2_scheme),
    current_user: User = Depends(get_authenticated_user),
    session: AsyncSession = Depends(get_db_session),
) -> MessageResponse:
    """Revoke active refresh token and immediately invalidate the current access JWT."""
    await AuthService(session).logout(
        payload.refresh_token,
        user_id=current_user.id,
        raw_access_token=token,
    )
    return MessageResponse(message="Sessão encerrada com sucesso.")


@router.get("/me", response_model=UserOut)
async def get_me(current_user: User = Depends(get_authenticated_user)) -> UserOut:
    """Return the authenticated user's profile and effective permissions."""
    return to_user_out(current_user)


@router.post("/change-password", response_model=UserOut)
async def change_password(
    payload: ChangePasswordRequest,
    _: None = Depends(rate_limit("auth_change_password", max_requests=10, window_seconds=60)),
    current_user: User = Depends(get_authenticated_user),
    session: AsyncSession = Depends(get_db_session),
) -> UserOut:
    """Change the authenticated user's password and clear must_change_password flag."""
    return await AuthService(session).change_password(
        user_id=current_user.id,
        current_password=payload.current_password,
        new_password=payload.new_password,
        current_refresh_token=payload.current_refresh_token,
    )
