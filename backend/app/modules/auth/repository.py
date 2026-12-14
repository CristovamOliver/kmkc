from datetime import UTC, datetime
from uuid import UUID

from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.auth.models import RefreshToken


class AuthRepository:
    """Data access layer for refresh tokens."""

    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def create_refresh_token(self, token: RefreshToken) -> RefreshToken:
        self.session.add(token)
        await self.session.flush()
        return token

    async def get_refresh_token_by_hash(
        self, token_hash: str, for_update: bool = False
    ) -> RefreshToken | None:
        stmt = select(RefreshToken).where(RefreshToken.token_hash == token_hash)
        if for_update:
            stmt = stmt.with_for_update()
        return (await self.session.execute(stmt)).scalar_one_or_none()

    async def revoke_refresh_token(self, token: RefreshToken) -> None:
        token.revoked_at = datetime.now(UTC)
        await self.session.flush()

    async def revoke_all_user_refresh_tokens(
        self, user_id: UUID, exclude_token_hash: str | None = None
    ) -> None:
        filters = [RefreshToken.user_id == user_id, RefreshToken.revoked_at.is_(None)]
        if exclude_token_hash:
            filters.append(RefreshToken.token_hash != exclude_token_hash)
        stmt = update(RefreshToken).where(*filters).values(revoked_at=datetime.now(UTC))
        await self.session.execute(stmt)
