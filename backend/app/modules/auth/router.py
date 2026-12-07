from fastapi import APIRouter, Depends, Request
from fastapi.security import OAuth2PasswordRequestForm
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db_session
from app.core.dependencies import get_current_user
from app.modules.auth.schemas import (
    ForgotPasswordRequest,
    LoginRequest,
    LogoutRequest,
    RefreshTokenRequest,
    ResetPasswordRequest,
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
    session: AsyncSession = Depends(get_db_session),
) -> TokenResponse:
    """OAuth2 password flow token endpoint (Swagger UI compatible)."""
    client_ip = request.client.host if request.client else None
    return await AuthService(session).login(
        email=form_data.username,
        password=form_data.password,
        remember_me=False,
        user_agent=request.headers.get("user-agent"),
        ip_address=client_ip,
    )


@router.post("/login", response_model=TokenResponse)
async def login(
    payload: LoginRequest,
    request: Request,
    session: AsyncSession = Depends(get_db_session),
) -> TokenResponse:
    """Authenticate user with email, password, and optional persistent session."""
    client_ip = request.client.host if request.client else None
    return await AuthService(session).login(
        email=payload.email,
        password=payload.password,
        remember_me=payload.remember_me,
        user_agent=request.headers.get("user-agent"),
        ip_address=client_ip,
    )


@router.post("/refresh", response_model=TokenResponse)
async def refresh_token(
    payload: RefreshTokenRequest,
    request: Request,
    session: AsyncSession = Depends(get_db_session),
) -> TokenResponse:
    """Rotate refresh token and issue a fresh JWT access token."""
    client_ip = request.client.host if request.client else None
    return await AuthService(session).refresh_session(
        raw_refresh_token=payload.refresh_token,
        user_agent=request.headers.get("user-agent"),
        ip_address=client_ip,
    )


@router.post("/logout", response_model=MessageResponse)
async def logout(
    payload: LogoutRequest,
    session: AsyncSession = Depends(get_db_session),
) -> MessageResponse:
    """Revoke active refresh token."""
    await AuthService(session).logout(payload.refresh_token)
    return MessageResponse(message="Sessão encerrada com sucesso.")


@router.get("/me", response_model=UserOut)
async def get_me(current_user: User = Depends(get_current_user)) -> UserOut:
    """Return the authenticated user's profile and effective permissions."""
    return to_user_out(current_user)


@router.post("/forgot-password", response_model=MessageResponse)
async def forgot_password(
    payload: ForgotPasswordRequest,
    session: AsyncSession = Depends(get_db_session),
) -> MessageResponse:
    """Initiate password reset flow without leaking account existence."""
    await AuthService(session).request_password_reset(payload.email)
    return MessageResponse(
        message="Se o e-mail estiver cadastrado, enviaremos instruções para redefinir sua senha."
    )


@router.post("/reset-password", response_model=MessageResponse)
async def reset_password(
    payload: ResetPasswordRequest,
    session: AsyncSession = Depends(get_db_session),
) -> MessageResponse:
    """Complete password reset using a valid one-time token."""
    await AuthService(session).reset_password(payload.token, payload.new_password)
    return MessageResponse(message="Senha redefinida com sucesso.")
