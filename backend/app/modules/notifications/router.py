from uuid import UUID

from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db_session
from app.core.dependencies import get_current_user
from app.core.exceptions import NotFoundException
from app.modules.notifications.repository import NotificationRepository
from app.modules.notifications.schemas import NotificationFeedOut, NotificationOut
from app.modules.users.models import User
from app.shared.schemas import MessageResponse

router = APIRouter(prefix="/notifications", tags=["Notificações"])


@router.get("", response_model=NotificationFeedOut)
async def list_notifications(
    limit: int = Query(default=20, ge=1, le=50),
    current_user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db_session),
) -> NotificationFeedOut:
    """List recent notifications and unread count for the logged-in user."""
    items, unread_count = await NotificationRepository(session).list_for_user(
        user_id=current_user.id, limit=limit
    )
    return NotificationFeedOut(
        unread_count=unread_count,
        items=[NotificationOut.model_validate(item) for item in items],
    )


@router.post("/{notification_id}/read", response_model=NotificationOut)
async def mark_notification_read(
    notification_id: UUID,
    current_user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db_session),
) -> NotificationOut:
    """Mark a single notification as read."""
    repo = NotificationRepository(session)
    entity = await repo.mark_read(notification_id=notification_id, user_id=current_user.id)
    if not entity:
        raise NotFoundException("Notificação não encontrada.")
    await session.commit()
    return NotificationOut.model_validate(entity)


@router.post("/read-all", response_model=MessageResponse)
async def mark_all_notifications_read(
    current_user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db_session),
) -> MessageResponse:
    """Mark all unread notifications as read."""
    await NotificationRepository(session).mark_all_read(user_id=current_user.id)
    await session.commit()
    return MessageResponse(message="Todas as notificações foram marcadas como lidas.")
