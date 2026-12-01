from typing import Any, Optional
from sqlalchemy.orm import Session

from app.models import Notification
from app.socketio_mgr import emit_to_user


def create_notification_sync(
    db: Session,
    user_id: int,
    title: str,
    body: str,
    ntype: str = "info",
    data: Optional[dict[str, Any]] = None,
) -> Notification:
    notif = Notification(
        user_id=user_id,
        title=title,
        body=body,
        ntype=ntype,
        data=data or {},
    )
    db.add(notif)
    db.flush()
    return notif


async def push_notification(notif: Notification) -> None:
    await emit_to_user(
        notif.user_id,
        "notification",
        {
            "id": notif.id,
            "title": notif.title,
            "body": notif.body,
            "ntype": notif.ntype,
            "data": notif.data,
            "is_read": notif.is_read,
            "created_at": notif.created_at.isoformat(),
        },
    )
