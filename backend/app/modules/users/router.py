from uuid import UUID

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db_session
from app.core.dependencies import require_permission
from app.modules.users.models import User
from app.modules.users.schemas import (
    UserCreate,
    UserOut,
    UsersMetadataOut,
    UsersSummaryOut,
    UserUpdate,
)
from app.modules.users.service import UserService
from app.shared.schemas import PaginatedResponse

router = APIRouter(prefix="/users", tags=["Usuários"])


@router.get("/metadata", response_model=UsersMetadataOut)
async def get_users_metadata(
    current_user: User = Depends(require_permission("users:manage")),
    session: AsyncSession = Depends(get_db_session),
) -> UsersMetadataOut:
    """Return available roles, departments, unit, and permissions."""
    return await UserService(session).get_metadata(unit_id=current_user.unit_id)


@router.get("/summary", response_model=UsersSummaryOut)
async def get_users_summary(
    current_user: User = Depends(require_permission("users:manage")),
    session: AsyncSession = Depends(get_db_session),
) -> UsersSummaryOut:
    """Return active user KPIs for the user management screen."""
    return await UserService(session).get_summary(unit_id=current_user.unit_id)


@router.get("", response_model=PaginatedResponse[UserOut])
async def list_users(
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    search: str | None = Query(default=None),
    role_code: str | None = Query(default=None, pattern="^(admin|user)$"),
    is_active: bool | None = Query(default=None),
    current_user: User = Depends(require_permission("users:manage")),
    session: AsyncSession = Depends(get_db_session),
) -> PaginatedResponse[UserOut]:
    """List paginated corporate users within the actor's unit."""
    return await UserService(session).list_users(
        unit_id=current_user.unit_id,
        page=page,
        page_size=page_size,
        search=search,
        role_code=role_code,
        is_active=is_active,
    )


@router.post("", response_model=UserOut, status_code=status.HTTP_201_CREATED)
async def create_user(
    payload: UserCreate,
    current_user: User = Depends(require_permission("users:manage")),
    session: AsyncSession = Depends(get_db_session),
) -> UserOut:
    """Create a new corporate user within the actor's unit."""
    return await UserService(session).create_user(payload=payload, actor=current_user)


@router.get("/{user_id}", response_model=UserOut)
async def get_user(
    user_id: UUID,
    current_user: User = Depends(require_permission("users:manage")),
    session: AsyncSession = Depends(get_db_session),
) -> UserOut:
    """Get a single user by ID within the actor's unit."""
    return await UserService(session).get_user(user_id=user_id, unit_id=current_user.unit_id)


@router.patch("/{user_id}", response_model=UserOut)
async def update_user(
    user_id: UUID,
    payload: UserUpdate,
    current_user: User = Depends(require_permission("users:manage")),
    session: AsyncSession = Depends(get_db_session),
) -> UserOut:
    """Update a user's details, role, active state, or individual permissions."""
    return await UserService(session).update_user(
        user_id=user_id, payload=payload, actor=current_user
    )


@router.post("/{user_id}/deactivate", response_model=UserOut)
async def deactivate_user(
    user_id: UUID,
    current_user: User = Depends(require_permission("users:manage")),
    session: AsyncSession = Depends(get_db_session),
) -> UserOut:
    """Deactivate a user account while preserving fiscal history."""
    return await UserService(session).deactivate_user(user_id=user_id, actor=current_user)
