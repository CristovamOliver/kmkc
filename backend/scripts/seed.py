import asyncio
import logging

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.database import AsyncSessionFactory
from app.core.logging import configure_logging
from app.core.security import hash_password
from app.modules.fiscal_parties.models import FiscalParty
from app.modules.users.models import (
    CompanyUnit,
    Department,
    Permission,
    Role,
    RolePermission,
    User,
)

logger = logging.getLogger("kmkc.seed")

DEFAULT_PERMISSIONS = [
    ("invoices:upload", "Enviar e registrar notas fiscais (PDF / XML)", "Permite importar PDFs e XMLs e cadastrar notas"),
    ("invoices:export", "Exportar lotes de XML, DANFE e relatórios", "Permite baixar arquivos e gerar pacotes contábeis"),
    ("invoices:update_status", "Atualizar status de pagamento", "Permite marcar notas como Pago ou Pendente"),
    ("invoices:cancel", "Cancelar notas fiscais registradas", "Permite cancelar notas fiscais com justificativa"),
    ("users:manage", "Gerenciar usuários e permissões", "Permite cadastrar, editar e desativar colaboradores"),
]

DEFAULT_DEPARTMENTS = [
    ("DIRETORIA_FISCAL", "Diretoria Fiscal"),
    ("CONTROLADORIA", "Controladoria"),
    ("MANUTENCAO_FROTA", "Manutenção Frota"),
    ("OPERACOES_TURISMO", "Operações & Turismo"),
    ("FINANCEIRO", "Financeiro"),
]


async def seed_initial_data(session: AsyncSession) -> None:
    """Idempotently populate Matriz, departments, roles, permissions, and initial admin user."""
    settings = get_settings()

    # 1. Company Unit (Matriz)
    unit = (
        await session.execute(select(CompanyUnit).where(CompanyUnit.code == "MATRIZ"))
    ).scalar_one_or_none()
    if not unit:
        unit = CompanyUnit(
            code="MATRIZ",
            legal_name=settings.matriz_legal_name,
            trade_name=settings.matriz_trade_name,
            cnpj=settings.matriz_cnpj,
            is_headquarters=True,
            is_active=True,
        )
        session.add(unit)
        await session.flush()

    # Also ensure Matriz exists as a FiscalParty for seamless inbound/outbound matching
    matriz_party = (
        await session.execute(
            select(FiscalParty).where(FiscalParty.document_number == settings.matriz_cnpj)
        )
    ).scalar_one_or_none()
    if not matriz_party:
        session.add(
            FiscalParty(
                document_type="CNPJ",
                document_number=settings.matriz_cnpj,
                legal_name=settings.matriz_legal_name,
                trade_name=settings.matriz_trade_name,
            )
        )

    # 2. Departments
    dept_map: dict[str, Department] = {}
    for code, name in DEFAULT_DEPARTMENTS:
        dept = (
            await session.execute(select(Department).where(Department.code == code))
        ).scalar_one_or_none()
        if not dept:
            dept = Department(code=code, name=name, is_active=True)
            session.add(dept)
            await session.flush()
        dept_map[code] = dept

    # 3. Roles (Administrador and Usuário)
    roles_spec = {
        "admin": ("Administrador", "Acesso integral ao portal fiscal e gerenciamento de usuários"),
        "user": ("Usuário", "Operador fiscal com envio, consulta e exportação de notas"),
    }
    role_map: dict[str, Role] = {}
    for code, (name, description) in roles_spec.items():
        role = (await session.execute(select(Role).where(Role.code == code))).scalar_one_or_none()
        if not role:
            role = Role(code=code, name=name, description=description, is_system=True)
            session.add(role)
            await session.flush()
        role_map[code] = role

    # 4. Permissions
    perm_map: dict[str, Permission] = {}
    for code, name, desc in DEFAULT_PERMISSIONS:
        perm = (
            await session.execute(select(Permission).where(Permission.code == code))
        ).scalar_one_or_none()
        if not perm:
            perm = Permission(code=code, name=name, description=desc)
            session.add(perm)
            await session.flush()
        perm_map[code] = perm

    # 5. Role default permissions
    role_defaults = {
        "admin": list(perm_map.keys()),
        "user": ["invoices:upload", "invoices:export", "invoices:update_status"],
    }
    for role_code, perm_codes in role_defaults.items():
        role = role_map[role_code]
        for perm_code in perm_codes:
            perm = perm_map[perm_code]
            exists = (
                await session.execute(
                    select(RolePermission).where(
                        RolePermission.role_id == role.id,
                        RolePermission.permission_id == perm.id,
                    )
                )
            ).scalar_one_or_none()
            if not exists:
                session.add(RolePermission(role_id=role.id, permission_id=perm.id))

    # 6. Initial Admin User
    admin_username = settings.seed_admin_username.strip()
    admin_user = (
        await session.execute(
            select(User).where(func.lower(User.username) == admin_username.lower())
        )
    ).scalar_one_or_none()
    if not admin_user:
        admin_user = User(
            full_name=settings.seed_admin_name,
            username=admin_username,
            password_hash=hash_password(settings.seed_admin_password),
            role_id=role_map["admin"].id,
            department_id=dept_map["DIRETORIA_FISCAL"].id,
            unit_id=unit.id,
            is_active=True,
        )
        session.add(admin_user)
        logger.info("Seeded initial admin user: %s", admin_username)

    await session.commit()
    logger.info("Database seed completed successfully.")


async def _main() -> None:
    configure_logging()
    async with AsyncSessionFactory() as session:
        await seed_initial_data(session)


if __name__ == "__main__":
    asyncio.run(_main())
