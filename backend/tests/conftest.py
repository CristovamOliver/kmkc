from collections.abc import AsyncGenerator
from pathlib import Path
from typing import Any

import pytest
from httpx import ASGITransport, AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from app.core.config import get_settings
from app.core.database import Base, get_db_session
from app.core.rate_limit import reset_rate_limiter
from app.core.security import reset_revoked_tokens
from app.main import create_app
from app.modules.auth.models import RefreshToken  # noqa: F401
from app.modules.fiscal_parties.models import FiscalParty  # noqa: F401
from app.modules.invoices.models import Invoice, InvoiceFile, InvoiceStatusHistory  # noqa: F401
from app.modules.notifications.models import Notification  # noqa: F401
from app.modules.reports.models import FiscalReport  # noqa: F401
from app.modules.users.models import (  # noqa: F401
    CompanyUnit,
    Department,
    Permission,
    Role,
    RolePermission,
    User,
    UserPermission,
)
from scripts.seed import seed_initial_data


@pytest.fixture
async def db_session(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> AsyncGenerator[AsyncSession, None]:
    """Provide an isolated async SQLite session and temp storage for each test."""
    storage_dir = tmp_path / "storage"
    storage_dir.mkdir(parents=True, exist_ok=True)
    monkeypatch.setenv("STORAGE_BASE_DIR", str(storage_dir))
    monkeypatch.setenv("ENVIRONMENT", "test")
    monkeypatch.setenv("RATE_LIMIT_ENABLED", "false")
    get_settings.cache_clear()
    reset_rate_limiter()
    reset_revoked_tokens()

    engine = create_async_engine("sqlite+aiosqlite:///:memory:", future=True)
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    session_factory = async_sessionmaker(bind=engine, class_=AsyncSession, expire_on_commit=False)
    async with session_factory() as session:
        await seed_initial_data(session)
        yield session

    await engine.dispose()
    reset_rate_limiter()
    reset_revoked_tokens()
    get_settings.cache_clear()


@pytest.fixture
async def client(db_session: AsyncSession) -> AsyncGenerator[AsyncClient, None]:
    """Provide an HTTPX AsyncClient wired to the FastAPI app with overridden DB session."""
    app = create_app()

    async def override_get_db() -> AsyncGenerator[AsyncSession, None]:
        yield db_session

    app.dependency_overrides[get_db_session] = override_get_db

    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as async_client:
        yield async_client


async def login_as(client: AsyncClient, username: str, password: str) -> dict[str, Any]:
    """Helper to authenticate and return token response payload."""
    resp = await client.post(
        "/api/v1/auth/login",
        json={"username": username, "password": password, "remember_me": True},
    )
    assert resp.status_code == 200, resp.text
    return resp.json()
