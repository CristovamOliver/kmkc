from datetime import date

from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db_session
from app.core.dependencies import get_current_user
from app.modules.clients.schemas import ClientOptionOut, ClientsListOut
from app.modules.clients.service import ClientService
from app.modules.users.models import User

router = APIRouter(prefix="/clients", tags=["Clientes"])


@router.get("/options", response_model=list[ClientOptionOut])
async def list_client_options(
    current_user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db_session),
) -> list[ClientOptionOut]:
    """List distinct active clients in the user's unit for per-client report export."""
    return await ClientService(session).list_client_options(unit_id=current_user.unit_id)


@router.get("", response_model=ClientsListOut)
async def list_clients(
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    search: str | None = Query(default=None),
    operation_type: str | None = Query(default=None, pattern="^(INBOUND|OUTBOUND)$"),
    status: str | None = Query(default=None, pattern="^(PAID|PENDING)$"),
    competence_month: date | None = Query(default=None),
    period_preset: str | None = Query(default=None, pattern="^(LAST_7_DAYS|LAST_14_DAYS)$"),
    sort_by: str = Query(
        default="created_at",
        pattern="^(created_at|issue_date|total_amount|receivable_amount|received_amount|legal_name|status)$",
    ),
    sort_dir: str = Query(default="desc", pattern="^(asc|desc)$"),
    current_user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db_session),
) -> ClientsListOut:
    """List clients grouped by active invoices with total invoiced and received amounts."""
    return await ClientService(session).list_clients(
        unit_id=current_user.unit_id,
        page=page,
        page_size=page_size,
        search=search,
        operation_type=operation_type,
        status=status,
        competence_month=competence_month,
        period_preset=period_preset,
        sort_by=sort_by,
        sort_dir=sort_dir,
    )
