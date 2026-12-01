from fastapi import APIRouter, Depends
from sqlalchemy import desc, select
from sqlalchemy.orm import Session

from app.auth import get_current_user
from app.database import get_db, write_transaction
from app.models import Notification, User

router = APIRouter(prefix="/api/notifications", tags=["notifications"])


@router.get("")
def list_notifications(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    rows = db.scalars(
        select(Notification)
        .where(Notification.user_id == user.id)
        .order_by(desc(Notification.id))
        .limit(50)
    ).all()
    unread = sum(1 for r in rows if not r.is_read)
    return {
        "unread_count": unread,
        "items": [
            {
                "id": n.id,
                "title": n.title,
                "body": n.body,
                "ntype": n.ntype,
                "data": n.data,
                "is_read": n.is_read,
                "created_at": n.created_at.isoformat(),
            }
            for n in rows
        ],
    }


@router.post("/read-all")
def mark_all_read(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    with write_transaction(db):
        rows = db.scalars(
            select(Notification).where(Notification.user_id == user.id, Notification.is_read.is_(False))
        ).all()
        for r in rows:
            r.is_read = True
    return {"marked_read": len(rows)}
