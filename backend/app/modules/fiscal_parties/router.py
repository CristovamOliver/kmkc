from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db_session
from app.core.dependencies import get_current_user
from app.modules.fiscal_parties.repository import FiscalPartyRepository
from app.modules.fiscal_parties.schemas import FiscalPartyOut
from app.modules.users.models import User

router = APIRouter(prefix="/fiscal-parties", tags=["Participantes Fiscais"])


@router.get("", response_model=list[FiscalPartyOut])
async def search_fiscal_parties(
    q: str | None = Query(default=None),
    limit: int = Query(default=20, ge=1, le=100),
    _: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db_session),
) -> list[FiscalPartyOut]:
    """Search normalized issuers and recipients by name or CNPJ/CPF."""
    parties = await FiscalPartyRepository(session).search(query=q, limit=limit)
    return [FiscalPartyOut.model_validate(p) for p in parties]
