from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.database import get_db
from app.models.entities import User
from app.services.auth_service import get_current_user
from app.services.dashboard_service import get_executive_dashboard_summary

router = APIRouter(prefix="/api/dashboard", tags=["Executive Dashboard"])


@router.get("/summary")
def dashboard_summary(
    db: Session = Depends(get_db),
    _current_user: User = Depends(get_current_user),
):
    return get_executive_dashboard_summary(db)
