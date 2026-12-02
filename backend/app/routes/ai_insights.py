from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.database import get_db
from app.models.entities import User
from app.services.auth_service import get_current_user
from app.services.insights_service import generate_ai_insights

router = APIRouter(prefix="/api/ai", tags=["AI Insights & Explainability"])


@router.get("/insights")
def ai_insights(
    db: Session = Depends(get_db),
    _current_user: User = Depends(get_current_user),
):
    return generate_ai_insights(db)
