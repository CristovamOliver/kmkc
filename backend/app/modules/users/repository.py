from datetime import UTC, datetime
from uuid import UUID

from sqlalchemy import delete, func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.modules.users.models import (
    CompanyUnit,
    Department,
    Permission,
    Role,
    RolePermission,
    User,
    UserPermission,
)


class UserRepository:
    """Data access layer for users, roles, departments, units, and permissions."""

    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    def _base_user_query(self):
        return (
            select(User)
            .where(User.deleted_at.is_(None))
            .execution_options(populate_existing=True)
            .options(
                selectinload(User.role)
                .selectinload(Role.role_permissions)
                .selectinload(RolePermission.permission),
                selectinload(User.department),
                selectinload(User.unit),
                selectinload(User.permission_overrides).selectinload(UserPermission.permission),
            )
        )

    async def get_by_id(self, user_id: UUID, unit_id: UUID | None = None) -> User | None:
        stmt = self._base_user_query().where(User.id == user_id)
        if unit_id is not None:
            stmt = stmt.where(User.unit_id == unit_id)
        return (await self.session.execute(stmt)).scalar_one_or_none()

    async def get_by_username(self, username: str) -> User | None:
        stmt = self._base_user_query().where(func.lower(User.username) == username.lower())
        return (await self.session.execute(stmt)).scalar_one_or_none()

    async def list_paginated(
        self,
        unit_id: UUID | None = None,
        page: int = 1,
        page_size: int = 20,
        search: str | None = None,
        role_code: str | None = None,
        is_active: bool | None = None,
    ) -> tuple[list[User], int]:
        filters = [
            User.deleted_at.is_(None),
            User.role_id.notin_(select(Role.id).where(Role.code == "super_admin")),
        ]
        if unit_id is not None:
            filters.append(User.unit_id == unit_id)
        if search:
            term = f"%{search.strip()}%"
            filters.append(User.full_name.ilike(term) | User.username.ilike(term))
        if is_active is not None:
            filters.append(User.is_active == is_active)
        if role_code:
            role_sub = select(Role.id).where(Role.code == role_code)
            filters.append(User.role_id.in_(role_sub))

        count_stmt = select(func.count(User.id)).where(*filters)
        total = (await self.session.execute(count_stmt)).scalar_one()

        items_stmt = (
            self._base_user_query()
            .where(*filters)
            .order_by(User.created_at.desc())
            .offset((page - 1) * page_size)
            .limit(page_size)
        )
        items = list((await self.session.execute(items_stmt)).scalars().all())
        return items, total

    async def get_summary(self, unit_id: UUID | None = None) -> tuple[int, int, int]:
        base_filters = [
            User.deleted_at.is_(None),
            User.is_active.is_(True),
            User.role_id.notin_(select(Role.id).where(Role.code == "super_admin")),
        ]
        if unit_id is not None:
            base_filters.append(User.unit_id == unit_id)

        active_users = (
            await self.session.execute(select(func.count(User.id)).where(*base_filters))
        ).scalar_one()
        admins = (
            await self.session.execute(
                select(func.count(User.id))
                .join(Role, User.role_id == Role.id)
                .where(*base_filters, Role.code == "admin")
            )
        ).scalar_one()
        standard_users = (
            await self.session.execute(
                select(func.count(User.id))
                .join(Role, User.role_id == Role.id)
                .where(*base_filters, Role.code == "user")
            )
        ).scalar_one()
        return active_users, admins, standard_users

    async def get_role_by_code(self, code: str) -> Role | None:
        stmt = (
            select(Role)
            .where(Role.code == code)
            .options(selectinload(Role.role_permissions).selectinload(RolePermission.permission))
        )
        return (await self.session.execute(stmt)).scalar_one_or_none()

    async def get_department_by_id(self, department_id: UUID) -> Department | None:
        return (
            await self.session.execute(select(Department).where(Department.id == department_id))
        ).scalar_one_or_none()

    async def get_headquarters_unit(self) -> CompanyUnit | None:
        stmt = select(CompanyUnit).where(
            CompanyUnit.is_headquarters.is_(True), CompanyUnit.is_active.is_(True)
        )
        return (await self.session.execute(stmt)).scalar_one_or_none()

    async def list_roles(self) -> list[Role]:
        stmt = (
            select(Role)
            .where(Role.code != "super_admin")
            .options(selectinload(Role.role_permissions).selectinload(RolePermission.permission))
            .order_by(Role.name.asc())
        )
        return list((await self.session.execute(stmt)).scalars().all())

    async def list_departments(self) -> list[Department]:
        stmt = select(Department).where(Department.is_active.is_(True)).order_by(Department.name.asc())
        return list((await self.session.execute(stmt)).scalars().all())

    async def list_permissions(self) -> list[Permission]:
        stmt = (
            select(Permission)
            .where(Permission.code != "system:monitor")
            .order_by(Permission.code.asc())
        )
        return list((await self.session.execute(stmt)).scalars().all())

    async def list_units(self, unit_id: UUID | None = None) -> list[CompanyUnit]:
        stmt = select(CompanyUnit).where(CompanyUnit.is_active.is_(True))
        if unit_id is not None:
            stmt = stmt.where(CompanyUnit.id == unit_id)
        stmt = stmt.order_by(CompanyUnit.trade_name.asc())
        return list((await self.session.execute(stmt)).scalars().all())

    async def get_permissions_by_codes(self, codes: list[str]) -> dict[str, Permission]:
        if not codes:
            return {}
        stmt = select(Permission).where(Permission.code.in_(codes))
        perms = (await self.session.execute(stmt)).scalars().all()
        return {p.code: p for p in perms}

    async def create_user(self, user: User) -> User:
        self.session.add(user)
        await self.session.flush()
        return user

    async def replace_permission_overrides(
        self,
        user: User,
        overrides: list[tuple[Permission, bool]],
        granted_by: UUID | None,
    ) -> None:
        await self.session.execute(
            delete(UserPermission).where(UserPermission.user_id == user.id)
        )
        for perm, granted in overrides:
            self.session.add(
                UserPermission(
                    user_id=user.id,
                    permission_id=perm.id,
                    granted=granted,
                    granted_by=granted_by,
                )
            )
        await self.session.flush()

    async def soft_deactivate(self, user: User) -> User:
        user.is_active = False
        user.updated_at = datetime.now(UTC)
        await self.session.flush()
        return user
