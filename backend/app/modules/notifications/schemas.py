from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict


class NotificationOut(BaseModel):
    """Notification item returned to the authenticated user."""

    model_config = ConfigDict(from_attributes=True)

    id: UUID
    invoice_id: UUID | None = None
    category: str
    title: str
    message: str
    is_read: bool
    read_at: datetime | None = None
    created_at: datetime


class NotificationFeedOut(BaseModel):
    """Notification feed with unread badge count."""

    unread_count: int
    items: list[NotificationOut]
