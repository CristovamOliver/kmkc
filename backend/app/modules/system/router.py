from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db_session
from app.core.dependencies import require_super_admin
from app.modules.system.schemas import ContainerLogsOut, SystemOverviewOut
from app.modules.system.service import SystemMonitorService
from app.modules.users.models import User

router = APIRouter(prefix="/system", tags=["Monitoramento do Sistema"])


@router.get("/overview", response_model=SystemOverviewOut)
async def get_system_overview(
    _: User = Depends(require_super_admin),
    session: AsyncSession = Depends(get_db_session),
) -> SystemOverviewOut:
    """Return host hardware, Docker containers, invoice totals, and storage/DB consumption."""
    return await SystemMonitorService(session).get_overview()


@router.get("/containers/{container_id}/logs", response_model=ContainerLogsOut)
async def get_container_logs(
    container_id: str,
    tail: int = Query(default=200, ge=10, le=2000),
    _: User = Depends(require_super_admin),
    session: AsyncSession = Depends(get_db_session),
) -> ContainerLogsOut:
    """Return the latest stdout/stderr log lines for a Docker container."""
    return await SystemMonitorService(session).get_container_logs(
        container_id=container_id,
        tail=tail,
    )
