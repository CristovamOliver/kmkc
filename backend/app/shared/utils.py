import unicodedata
from datetime import UTC, datetime, timedelta, timezone
from decimal import ROUND_HALF_UP, Decimal

BRT = timezone(timedelta(hours=-3))
DEFAULT_RECEIVABLE_PERCENTAGE = Decimal("5.00")


def utcnow() -> datetime:
    """Return timezone-aware UTC timestamp."""
    return datetime.now(UTC)


def strip_accents(value: str) -> str:
    """Decompose Unicode diacritics and return accent-free text."""
    normalized = unicodedata.normalize("NFKD", value or "")
    return "".join(ch for ch in normalized if not unicodedata.combining(ch))


def calculate_receivable(amount: Decimal, percentage: Decimal | None = None) -> Decimal:
    """Compute rounded commission/receivable amount from invoice total and percentage."""
    pct = Decimal(percentage) if percentage is not None else DEFAULT_RECEIVABLE_PERCENTAGE
    return (Decimal(amount) * pct / Decimal("100")).quantize(
        Decimal("0.01"), rounding=ROUND_HALF_UP
    )


def format_brl(value: Decimal) -> str:
    """Format Decimal monetary value in pt-BR currency string."""
    return f"R$ {Decimal(value):,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")
