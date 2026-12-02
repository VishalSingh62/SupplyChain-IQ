from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.database import get_db
from app.models.entities import Notification, User
from app.services.auth_service import get_current_user

router = APIRouter(prefix="/api/notifications", tags=["Notifications"])


@router.get("")
def list_notifications(
    db: Session = Depends(get_db),
    _current_user: User = Depends(get_current_user),
):
    rows = db.query(Notification).order_by(Notification.created_at.desc()).limit(30).all()
    unread_count = sum(1 for r in rows if not r.is_read)
    return {
        "unread_count": unread_count,
        "items": [
            {
                "id": n.id,
                "title": n.title,
                "message": n.message,
                "severity": n.severity,
                "category": n.category,
                "entity_type": n.entity_type,
                "entity_id": n.entity_id,
                "is_read": n.is_read,
                "created_at": n.created_at.isoformat(),
            }
            for n in rows
        ],
    }


@router.patch("/{notif_id}/read")
def mark_read(
    notif_id: int,
    db: Session = Depends(get_db),
    _current_user: User = Depends(get_current_user),
):
    notif = db.query(Notification).filter(Notification.id == notif_id).first()
    if not notif:
        raise HTTPException(status_code=404, detail="Notification not found")
    notif.is_read = True
    db.commit()
    return {"id": notif.id, "is_read": True}


@router.post("/read-all")
def mark_all_read(
    db: Session = Depends(get_db),
    _current_user: User = Depends(get_current_user),
):
    db.query(Notification).filter(Notification.is_read.is_(False)).update({Notification.is_read: True})
    db.commit()
    return {"status": "ok"}
