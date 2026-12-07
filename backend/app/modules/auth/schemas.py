from pydantic import BaseModel, EmailStr, Field

from app.modules.users.schemas import UserOut


class LoginRequest(BaseModel):
    """JSON login request supporting persistent session flag."""

    email: EmailStr
    password: str = Field(min_length=1, max_length=128)
    remember_me: bool = False


class TokenResponse(BaseModel):
    """JWT access + opaque refresh token response."""

    access_token: str
    refresh_token: str | None = None
    token_type: str = "bearer"
    expires_in: int
    user: UserOut | None = None


class RefreshTokenRequest(BaseModel):
    """Refresh token rotation request."""

    refresh_token: str = Field(min_length=16)


class LogoutRequest(BaseModel):
    """Logout request revoking the current refresh token."""

    refresh_token: str = Field(min_length=16)


class ForgotPasswordRequest(BaseModel):
    """Password recovery request."""

    email: EmailStr


class ResetPasswordRequest(BaseModel):
    """Password reset confirmation payload."""

    token: str = Field(min_length=16)
    new_password: str = Field(min_length=8, max_length=128)
