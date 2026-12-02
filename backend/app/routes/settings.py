from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.database import get_db
from app.models.entities import SystemSetting, User
from app.schemas.schemas import SystemSettingUpdate
from app.services.auth_service import get_current_user, require_admin

router = APIRouter(prefix="/api/settings", tags=["Settings"])


class RoleUpdatePayload(BaseModel):
    role: str
    is_active: bool


@router.get("")
def get_settings_list(
    db: Session = Depends(get_db),
    _current_user: User = Depends(get_current_user),
):
    rows = db.query(SystemSetting).order_by(SystemSetting.setting_key).all()
    return {
        "settings": [
            {
                "setting_key": s.setting_key,
                "setting_value": s.setting_value,
                "description": s.description,
                "updated_at": s.updated_at.isoformat(),
            }
            for s in rows
        ]
    }


@router.put("")
def upsert_setting(
    payload: SystemSettingUpdate,
    db: Session = Depends(get_db),
    _admin: User = Depends(require_admin),
):
    s = db.query(SystemSetting).filter(SystemSetting.setting_key == payload.setting_key).first()
    if not s:
        s = SystemSetting(
            setting_key=payload.setting_key,
            setting_value=payload.setting_value,
            description=payload.description,
        )
        db.add(s)
    else:
        s.setting_value = payload.setting_value
        if payload.description:
            s.description = payload.description
    db.commit()
    return {"setting_key": s.setting_key, "setting_value": s.setting_value}


@router.get("/users")
def list_users(
    db: Session = Depends(get_db),
    _admin: User = Depends(require_admin),
):
    users = db.query(User).order_by(User.id).all()
    return {
        "users": [
            {
                "id": u.id,
                "email": u.email,
                "full_name": u.full_name,
                "role": u.role,
                "is_active": u.is_active,
                "created_at": u.created_at.isoformat(),
            }
            for u in users
        ]
    }


@router.patch("/users/{user_id}")
def update_user_role(
    user_id: int,
    payload: RoleUpdatePayload,
    db: Session = Depends(get_db),
    admin: User = Depends(require_admin),
):
    if payload.role not in ("admin", "analyst"):
        raise HTTPException(status_code=400, detail="Role must be admin or analyst")
    user = db.query(User).filter(User.id == user_id).first()
    if not user:
        raise HTTPException(status_code=404, detail="User not found")
    if user.id == admin.id and not payload.is_active:
        raise HTTPException(status_code=400, detail="Cannot deactivate current admin")
    user.role = payload.role
    user.is_active = payload.is_active
    db.commit()
    return {"id": user.id, "role": user.role, "is_active": user.is_active}
