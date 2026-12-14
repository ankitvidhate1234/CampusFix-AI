"""Extensible notification service (in-app persistence + future email/push hooks)."""

from typing import Iterable, Optional
from sqlalchemy.orm import Session
from app.models import Notification, User


def create_notification(
    db: Session,
    *,
    user_id: int,
    college_id: Optional[int],
    event_type: str,
    title: str,
    message: str,
    complaint_id: Optional[int] = None,
    channel: str = "in_app",
) -> Notification:
    """Create an in-app notification record (ready for future email/push dispatchers)."""
    notif = Notification(
        user_id=user_id,
        college_id=college_id,
        complaint_id=complaint_id,
        event_type=event_type,
        title=title,
        message=message,
        channel=channel,
    )
    db.add(notif)
    # Future hook: dispatch_external_channel(notif) for email/WebPush/SMS
    return notif


def notify_college_admins(
    db: Session,
    *,
    college_id: int,
    event_type: str,
    title: str,
    message: str,
    complaint_id: Optional[int] = None,
) -> list[Notification]:
    """Notify all active college admins within a specific college tenant."""
    admins = (
        db.query(User)
        .filter(
            User.college_id == college_id,
            User.role == "college_admin",
            User.is_active.is_(True),
        )
        .all()
    )
    created = []
    for admin in admins:
        created.append(
            create_notification(
                db,
                user_id=admin.id,
                college_id=college_id,
                event_type=event_type,
                title=title,
                message=message,
                complaint_id=complaint_id,
            )
        )
    return created
