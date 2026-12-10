from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import (
    ConflictException,
    ForbiddenException,
    NotFoundException,
    ValidationAppException,
)
from app.core.security import hash_password, revoke_user_access_tokens
from app.modules.auth.repository import AuthRepository
from app.modules.users.models import User
from app.modules.users.repository import UserRepository
from app.modules.users.schemas import (
    CompanyUnitOut,
    DepartmentOut,
    PermissionOut,
    RoleOut,
    UserCreate,
    UserOut,
    UsersMetadataOut,
    UsersSummaryOut,
    UserUpdate,
)
from app.shared.schemas import PaginatedResponse


def resolve_effective_permissions(user: User) -> list[str]:
    """Compute effective sorted permission codes by combining role defaults and user overrides."""
    effective = {rp.permission.code for rp in user.role.role_permissions}
    for override in user.permission_overrides:
        if override.granted:
            effective.add(override.permission.code)
        else:
            effective.discard(override.permission.code)
    return sorted(effective)


def to_user_out(user: User) -> UserOut:
    """Convert a User ORM entity into a safe UserOut response schema."""
    return UserOut(
        id=user.id,
        full_name=user.full_name,
        username=user.username,
        role=RoleOut.model_validate(user.role),
        department=DepartmentOut.model_validate(user.department) if user.department else None,
        unit=CompanyUnitOut.model_validate(user.unit),
        is_active=user.is_active,
        must_change_password=user.must_change_password,
        permissions=resolve_effective_permissions(user),
        last_login_at=user.last_login_at,
        created_at=user.created_at,
    )


class UserService:
    """Business logic for user management and RBAC permissions."""

    def __init__(self, session: AsyncSession) -> None:
        self.session = session
        self.repo = UserRepository(session)
        self.auth_repo = AuthRepository(session)

    async def list_users(
        self,
        unit_id: UUID,
        page: int,
        page_size: int,
        search: str | None = None,
        role_code: str | None = None,
        is_active: bool | None = None,
    ) -> PaginatedResponse[UserOut]:
        users, total = await self.repo.list_paginated(
            unit_id=unit_id,
            page=page,
            page_size=page_size,
            search=search,
            role_code=role_code,
            is_active=is_active,
        )
        return PaginatedResponse.create(
            items=[to_user_out(u) for u in users],
            total=total,
            page=page,
            page_size=page_size,
        )

    async def get_summary(self, unit_id: UUID) -> UsersSummaryOut:
        active_users, admins, standard_users = await self.repo.get_summary(unit_id=unit_id)
        return UsersSummaryOut(
            active_users=active_users,
            admins=admins,
            standard_users=standard_users,
        )

    async def get_metadata(self, unit_id: UUID) -> UsersMetadataOut:
        roles = await self.repo.list_roles()
        departments = await self.repo.list_departments()
        permissions = await self.repo.list_permissions()
        units = await self.repo.list_units(unit_id=unit_id)
        role_defaults = {
            r.code: sorted(rp.permission.code for rp in r.role_permissions) for r in roles
        }
        return UsersMetadataOut(
            roles=[RoleOut.model_validate(r) for r in roles],
            departments=[DepartmentOut.model_validate(d) for d in departments],
            permissions=[PermissionOut.model_validate(p) for p in permissions],
            units=[CompanyUnitOut.model_validate(u) for u in units],
            role_default_permissions=role_defaults,
        )

    async def get_user(self, user_id: UUID, unit_id: UUID) -> UserOut:
        user = await self.repo.get_by_id(user_id, unit_id=unit_id)
        if not user or user.role.code == "super_admin":
            raise NotFoundException("Usuário não encontrado.")
        return to_user_out(user)

    async def create_user(self, payload: UserCreate, actor: User) -> UserOut:
        if payload.role_code == "super_admin":
            raise ForbiddenException("Não é permitido criar contas de Super Administrador.")
        if any(o.permission_code == "system:monitor" for o in payload.permission_overrides):
            raise ForbiddenException("Não é permitido atribuir a permissão system:monitor.")
        if payload.role_code == "user" and any(
            o.permission_code == "users:manage" and o.granted
            for o in payload.permission_overrides
        ):
            raise ForbiddenException(
                "A permissão de gerenciar usuários e permissões é exclusiva de administradores."
            )
        if payload.role_code == "admin" and actor.role.code not in ("admin", "super_admin"):
            raise ForbiddenException(
                "Apenas administradores do sistema podem criar contas de administrador."
            )

        username_value = payload.username
        if await self.repo.get_by_username(username_value):
            raise ConflictException("Já existe um usuário cadastrado com este nome de usuário.")

        role = await self.repo.get_role_by_code(payload.role_code)
        if not role:
            raise ValidationAppException("Perfil de acesso inválido.")

        if payload.department_id is not None:
            dept = await self.repo.get_department_by_id(payload.department_id)
            if not dept:
                raise ValidationAppException("Departamento informado não encontrado.")

        perm_map = await self.repo.get_permissions_by_codes(
            [o.permission_code for o in payload.permission_overrides]
        )
        if len(perm_map) != len({o.permission_code for o in payload.permission_overrides}):
            raise ValidationAppException("Uma ou mais permissões informadas são inválidas.")

        user = User(
            full_name=payload.full_name.strip(),
            username=username_value,
            password_hash=hash_password(payload.password),
            role_id=role.id,
            department_id=payload.department_id,
            unit_id=actor.unit_id,
            is_active=True,
            must_change_password=True,
        )
        await self.repo.create_user(user)
        if payload.permission_overrides:
            overrides = [(perm_map[o.permission_code], o.granted) for o in payload.permission_overrides]
            await self.repo.replace_permission_overrides(user, overrides, granted_by=actor.id)

        await self.session.commit()
        created = await self.repo.get_by_id(user.id, unit_id=actor.unit_id)
        assert created is not None
        return to_user_out(created)

    async def update_user(self, user_id: UUID, payload: UserUpdate, actor: User) -> UserOut:
        user = await self.repo.get_by_id(user_id, unit_id=actor.unit_id)
        if not user or user.role.code == "super_admin":
            raise NotFoundException("Usuário não encontrado.")

        if user.role.code == "admin" and actor.role.code not in ("admin", "super_admin"):
            raise ForbiddenException(
                "Apenas administradores do sistema podem alterar contas de administrador."
            )

        if payload.full_name is not None:
            user.full_name = payload.full_name.strip()

        if payload.role_code is not None:
            if payload.role_code == "super_admin":
                raise ForbiddenException("Não é permitido atribuir o perfil de Super Administrador.")
            if payload.role_code == "admin" and actor.role.code not in ("admin", "super_admin"):
                raise ForbiddenException(
                    "Apenas administradores do sistema podem atribuir o perfil de administrador."
                )
            role = await self.repo.get_role_by_code(payload.role_code)
            if not role:
                raise ValidationAppException("Perfil de acesso inválido.")
            if user.id == actor.id and role.code != actor.role.code:
                raise ValidationAppException("Você não pode rebaixar seu próprio perfil de acesso.")
            user.role_id = role.id

        if payload.department_id is not None:
            dept = await self.repo.get_department_by_id(payload.department_id)
            if not dept:
                raise ValidationAppException("Departamento informado não encontrado.")
            user.department_id = dept.id

        should_revoke_sessions = False
        if payload.is_active is not None:
            if user.id == actor.id and not payload.is_active:
                raise ValidationAppException("Você não pode desativar sua própria conta.")
            if not payload.is_active and user.is_active:
                should_revoke_sessions = True
            user.is_active = payload.is_active

        if payload.password is not None:
            user.password_hash = hash_password(payload.password)
            if user.id != actor.id:
                user.must_change_password = True
            should_revoke_sessions = True

        effective_role_code = payload.role_code or user.role.code

        if payload.permission_overrides is not None:
            if any(o.permission_code == "system:monitor" for o in payload.permission_overrides):
                raise ForbiddenException("Não é permitido atribuir a permissão system:monitor.")
            if effective_role_code == "user" and any(
                o.permission_code == "users:manage" and o.granted
                for o in payload.permission_overrides
            ):
                raise ForbiddenException(
                    "A permissão de gerenciar usuários e permissões é exclusiva de administradores."
                )
            perm_map = await self.repo.get_permissions_by_codes(
                [o.permission_code for o in payload.permission_overrides]
            )
            if len(perm_map) != len({o.permission_code for o in payload.permission_overrides}):
                raise ValidationAppException("Uma ou mais permissões informadas são inválidas.")
            overrides = [
                (perm_map[o.permission_code], o.granted) for o in payload.permission_overrides
            ]
            await self.repo.replace_permission_overrides(user, overrides, granted_by=actor.id)

        if should_revoke_sessions:
            await self.auth_repo.revoke_all_user_refresh_tokens(user.id)
            revoke_user_access_tokens(user.id)

        await self.session.commit()
        updated = await self.repo.get_by_id(user.id, unit_id=actor.unit_id)
        assert updated is not None
        return to_user_out(updated)

    async def deactivate_user(self, user_id: UUID, actor: User) -> UserOut:
        user = await self.repo.get_by_id(user_id, unit_id=actor.unit_id)
        if not user or user.role.code == "super_admin":
            raise NotFoundException("Usuário não encontrado.")
        if user.id == actor.id:
            raise ValidationAppException("Você não pode desativar sua própria conta.")
        if user.role.code == "admin" and actor.role.code not in ("admin", "super_admin"):
            raise ForbiddenException(
                "Apenas administradores do sistema podem desativar contas de administrador."
            )
        await self.repo.soft_deactivate(user)
        await self.auth_repo.revoke_all_user_refresh_tokens(user.id)
        revoke_user_access_tokens(user.id)
        await self.session.commit()
        refreshed = await self.repo.get_by_id(user.id, unit_id=actor.unit_id)
        assert refreshed is not None
        return to_user_out(refreshed)
