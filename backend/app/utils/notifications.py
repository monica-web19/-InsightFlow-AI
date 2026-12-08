"""Helper for recording persistent user notifications in SQLite."""

from datetime import datetime, timezone
from sqlalchemy.orm import Session

from app.models.analytics import Notification


def create_notification(
    db: Session,
    user_id: int,
    title: str,
    message: str = "",
    category: str = "system",
    project_id: int | None = None,
) -> Notification:
    notif = Notification(
        user_id=user_id,
        project_id=project_id,
        title=title[:180],
        message=message[:600],
        category=category,
        is_read=False,
        created_at=datetime.now(timezone.utc),
    )
    db.add(notif)
    return notif
