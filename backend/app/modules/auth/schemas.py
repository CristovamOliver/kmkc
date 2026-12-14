from pydantic import BaseModel, Field

from app.modules.users.schemas import UserOut


class LoginRequest(BaseModel):
    """JSON login request supporting persistent session flag."""

    username: str = Field(min_length=1, max_length=50)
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


class ChangePasswordRequest(BaseModel):
    """Authenticated password change payload (including mandatory first-login change)."""

    current_password: str = Field(min_length=1, max_length=128)
    new_password: str = Field(min_length=8, max_length=128)
    current_refresh_token: str | None = Field(default=None, min_length=16)
