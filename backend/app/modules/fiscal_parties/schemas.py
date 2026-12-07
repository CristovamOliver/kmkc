from uuid import UUID

from pydantic import BaseModel, ConfigDict


class FiscalPartyOut(BaseModel):
    """Normalized issuer/recipient party representation."""

    model_config = ConfigDict(from_attributes=True)

    id: UUID
    document_type: str
    document_number: str
    legal_name: str
    trade_name: str | None = None
    city: str | None = None
    state: str | None = None
