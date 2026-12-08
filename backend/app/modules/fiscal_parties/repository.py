import re

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import ValidationAppException
from app.modules.fiscal_parties.models import FiscalParty


def normalize_document(raw_doc: str) -> tuple[str, str]:
    """Strip punctuation and classify as CNPJ (14 digits) or CPF (11 digits)."""
    digits = re.sub(r"\D", "", raw_doc or "")
    if len(digits) == 14:
        return "CNPJ", digits
    if len(digits) == 11:
        return "CPF", digits
    raise ValidationAppException(
        "Documento fiscal inválido. Informe um CNPJ (14 dígitos) ou CPF (11 dígitos)."
    )


class FiscalPartyRepository:
    """Data access layer for normalized fiscal parties."""

    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def get_by_document(self, document_number: str) -> FiscalParty | None:
        stmt = select(FiscalParty).where(FiscalParty.document_number == document_number)
        return (await self.session.execute(stmt)).scalar_one_or_none()

    async def upsert_party(
        self,
        raw_document: str,
        legal_name: str | None = None,
        trade_name: str | None = None,
        state_registration: str | None = None,
        city: str | None = None,
        state: str | None = None,
        overwrite_name: bool = False,
    ) -> FiscalParty:
        doc_type, doc_digits = normalize_document(raw_document)
        existing = await self.get_by_document(doc_digits)
        if existing:
            cleaned_name = legal_name.strip()[:200] if legal_name and legal_name.strip() else None
            if cleaned_name and (overwrite_name or existing.legal_name.startswith("Participante ")):
                existing.legal_name = cleaned_name
            if trade_name and not existing.trade_name:
                existing.trade_name = trade_name[:150]
            if city and not existing.city:
                existing.city = city[:100]
            if state and len(state.strip()) == 2 and not existing.state:
                existing.state = state.strip().upper()
            await self.session.flush()
            return existing

        fallback_name = legal_name.strip()[:200] if legal_name and legal_name.strip() else f"Participante {doc_digits}"
        party = FiscalParty(
            document_type=doc_type,
            document_number=doc_digits,
            legal_name=fallback_name,
            trade_name=trade_name.strip()[:150] if trade_name else None,
            state_registration=state_registration.strip()[:30] if state_registration else None,
            city=city.strip()[:100] if city else None,
            state=state.strip().upper() if state and len(state.strip()) == 2 else None,
        )
        self.session.add(party)
        await self.session.flush()
        return party

    async def search(self, query: str | None = None, limit: int = 20) -> list[FiscalParty]:
        stmt = select(FiscalParty)
        if query and query.strip():
            term = f"%{query.strip()}%"
            digits = re.sub(r"\D", "", query)
            cond = FiscalParty.legal_name.ilike(term)
            if digits:
                cond = cond | FiscalParty.document_number.ilike(f"%{digits}%")
            stmt = stmt.where(cond)
        stmt = stmt.order_by(FiscalParty.legal_name.asc()).limit(limit)
        return list((await self.session.execute(stmt)).scalars().all())
