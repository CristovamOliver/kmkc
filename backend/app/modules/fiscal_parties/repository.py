import hashlib
import re
import unicodedata

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import ValidationAppException
from app.modules.fiscal_parties.models import FiscalParty

_SYNTHETIC_FOREIGN_DOC_RE = re.compile(r"^EX[0-9A-F]{12}$")
_TRAILING_ID_MARKER_RE = re.compile(
    r"\s*(?:[-–—/.,:#]\s*)?(?:c\.?\s*i\.?|r\.?\s*g\.?|c\.?\s*p\.?\s*f\.?|c\.?\s*n\.?\s*p\.?\s*j\.?|doc\.?|ruc|nit|passaporte)\s*[:.#\-/]?\s*\d.*$",
    re.IGNORECASE,
)
_TRAILING_NUMBER_SUFFIX_RE = re.compile(r"\s*[-–—/.,:#]*\s*\d.*$")


def normalize_client_display_name(raw_name: str | None) -> str:
    """Return full client name stripping trailing ID markers, numbers, and any trailing suffix."""
    cleaned = re.sub(r"\s+", " ", (raw_name or "")).strip()
    if not cleaned:
        return ""

    # 1. Strip explicit trailing document markers followed by digits (e.g. "C.i. 5285202", "CI 4661806 LP")
    candidate = _TRAILING_ID_MARKER_RE.sub("", cleaned).strip(" -–—/,:#")
    # 2. Strip any trailing numeric sequence and anything after it (e.g. "4661806", "3871808-SC")
    #    Only when there is already a real name (at least 2 letters) before the digits.
    match = _TRAILING_NUMBER_SUFFIX_RE.search(candidate)
    if match:
        prefix = candidate[: match.start()].strip(" -–—/,:#")
        if sum(ch.isalpha() for ch in prefix) >= 2:
            candidate = prefix

    # Clean trailing punctuation like dangling hyphens/slashes while keeping valid name text
    candidate = candidate.strip(" -–—/,:#")
    return candidate if sum(ch.isalpha() for ch in candidate) >= 2 else cleaned


def client_group_key(raw_name: str | None) -> str:
    """Accent-insensitive, case-insensitive grouping key based on normalized full client name."""
    display = normalize_client_display_name(raw_name)
    decomposed = unicodedata.normalize("NFKD", display)
    ascii_only = "".join(ch for ch in decomposed if not unicodedata.combining(ch))
    return re.sub(r"\s+", " ", ascii_only).strip().upper()


def is_synthetic_document(raw_doc: str | None) -> bool:
    """Check whether a stored document_number is a synthetic key for a foreign/unregistered party."""
    return bool(raw_doc and _SYNTHETIC_FOREIGN_DOC_RE.fullmatch(raw_doc.strip().upper()))


def make_synthetic_document_for_name(legal_name: str) -> str:
    """Create a deterministic 14-char synthetic document key for recipients without CPF/CNPJ."""
    normalized = re.sub(r"\s+", " ", legal_name).strip().upper()
    digest = hashlib.sha256(normalized.encode("utf-8")).hexdigest()[:12].upper()
    return f"EX{digest}"


def normalize_document(raw_doc: str) -> tuple[str, str]:
    """Strip punctuation and classify as CNPJ (14 digits), CPF (11 digits), or synthetic EX key."""
    trimmed = (raw_doc or "").strip().upper()
    if _SYNTHETIC_FOREIGN_DOC_RE.fullmatch(trimmed):
        return "EXT", trimmed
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

    async def get_by_legal_name(self, legal_name: str) -> FiscalParty | None:
        normalized = re.sub(r"\s+", " ", legal_name).strip().lower()
        stmt = (
            select(FiscalParty)
            .where(func.lower(FiscalParty.legal_name) == normalized)
            .order_by(FiscalParty.created_at.asc())
            .limit(1)
        )
        return (await self.session.execute(stmt)).scalar_one_or_none()

    async def upsert_party_by_name(
        self,
        legal_name: str,
        city: str | None = None,
        state: str | None = None,
    ) -> FiscalParty:
        """Create or reuse a FiscalParty identified by legal_name (e.g., foreign/EX recipients)."""
        cleaned = re.sub(r"\s+", " ", legal_name).strip()[:200]
        existing = await self.get_by_legal_name(cleaned)
        if existing:
            return existing

        synthetic_doc = make_synthetic_document_for_name(cleaned)
        existing_by_doc = await self.get_by_document(synthetic_doc)
        if existing_by_doc:
            return existing_by_doc

        party = FiscalParty(
            document_type="EXT",
            document_number=synthetic_doc,
            legal_name=cleaned,
            city=city.strip()[:100] if city else None,
            state=state.strip().upper() if state and len(state.strip()) == 2 else None,
        )
        self.session.add(party)
        await self.session.flush()
        return party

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
