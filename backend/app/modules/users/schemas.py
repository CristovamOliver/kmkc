import re
from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, field_validator

USERNAME_REGEX = re.compile(r"^[A-Za-z]{2,20}$")
USERNAME_ERROR_MSG = (
    "O usuário deve ter entre 2 e 20 caracteres e conter apenas letras de A a Z "
    "(sem espaços, números, acentos ou caracteres especiais)."
)


class RoleOut(BaseModel):
    """Role representation."""

    model_config = ConfigDict(from_attributes=True)

    id: UUID
    code: str
    name: str
    description: str | None = None


class DepartmentOut(BaseModel):
    """Department representation."""

    model_config = ConfigDict(from_attributes=True)

    id: UUID
    code: str
    name: str
    is_active: bool


class PermissionOut(BaseModel):
    """Granular permission representation."""

    model_config = ConfigDict(from_attributes=True)

    id: UUID
    code: str
    name: str
    description: str | None = None


class CompanyUnitOut(BaseModel):
    """Company unit representation."""

    model_config = ConfigDict(from_attributes=True)

    id: UUID
    code: str
    legal_name: str
    trade_name: str
    cnpj: str
    is_headquarters: bool


class UserPermissionOverrideIn(BaseModel):
    """Explicit permission grant or revocation for a user."""

    permission_code: str
    granted: bool


class UserOut(BaseModel):
    """Safe user output contract (never exposes password_hash)."""

    id: UUID
    full_name: str
    username: str
    role: RoleOut
    department: DepartmentOut | None = None
    unit: CompanyUnitOut
    is_active: bool
    must_change_password: bool = False
    permissions: list[str]
    last_login_at: datetime | None = None
    created_at: datetime


class UserCreate(BaseModel):
    """Payload to create a new corporate user."""

    full_name: str = Field(min_length=2, max_length=150)
    username: str = Field(min_length=2, max_length=20)
    password: str = Field(min_length=8, max_length=128)
    role_code: str = Field(pattern="^(super_admin|admin|user)$")
    department_id: UUID | None = None
    permission_overrides: list[UserPermissionOverrideIn] = Field(default_factory=list)

    @field_validator("username")
    @classmethod
    def validate_username_format(cls, value: str) -> str:
        if not USERNAME_REGEX.fullmatch(value):
            raise ValueError(USERNAME_ERROR_MSG)
        return value


class UserUpdate(BaseModel):
    """Payload to update user metadata, role, status, or permission overrides."""

    full_name: str | None = Field(default=None, min_length=2, max_length=150)
    role_code: str | None = Field(default=None, pattern="^(super_admin|admin|user)$")
    department_id: UUID | None = None
    is_active: bool | None = None
    password: str | None = Field(default=None, min_length=8, max_length=128)
    permission_overrides: list[UserPermissionOverrideIn] | None = None


class UsersSummaryOut(BaseModel):
    """KPI summary cards for user management screen."""

    active_users: int
    admins: int
    standard_users: int


class UsersMetadataOut(BaseModel):
    """Catalog metadata for user forms."""

    roles: list[RoleOut]
    departments: list[DepartmentOut]
    permissions: list[PermissionOut]
    units: list[CompanyUnitOut]
    role_default_permissions: dict[str, list[str]]
