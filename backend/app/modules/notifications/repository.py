from datetime import UTC, datetime
from uuid import UUID

from sqlalchemy import func, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.notifications.models import Notification


class NotificationRepository:
    """Data access layer for user notifications."""

    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def create(
        self,
        user_id: UUID,
        category: str,
        title: str,
        message: str,
        invoice_id: UUID | None = None,
    ) -> Notification:
        entity = Notification(
            user_id=user_id,
            invoice_id=invoice_id,
            category=category,
            title=title[:150],
            message=message[:500],
        )
        self.session.add(entity)
        await self.session.flush()
        return entity

    async def list_for_user(self, user_id: UUID, limit: int = 20) -> tuple[list[Notification], int]:
        unread_count = (
            await self.session.execute(
                select(func.count(Notification.id)).where(
                    Notification.user_id == user_id,
                    Notification.is_read.is_(False),
                )
            )
        ).scalar_one()

        items = list(
            (
                await self.session.execute(
                    select(Notification)
                    .where(Notification.user_id == user_id)
                    .order_by(Notification.created_at.desc())
                    .limit(limit)
                )
            )
            .scalars()
            .all()
        )
        return items, unread_count

    async def mark_read(self, notification_id: UUID, user_id: UUID) -> Notification | None:
        stmt = select(Notification).where(
            Notification.id == notification_id, Notification.user_id == user_id
        )
        entity = (await self.session.execute(stmt)).scalar_one_or_none()
        if entity and not entity.is_read:
            entity.is_read = True
            entity.read_at = datetime.now(UTC)
            await self.session.flush()
        return entity

    async def mark_all_read(self, user_id: UUID) -> None:
        await self.session.execute(
            update(Notification)
            .where(Notification.user_id == user_id, Notification.is_read.is_(False))
            .values(is_read=True, read_at=datetime.now(UTC))
        )
