from fastapi import APIRouter, Depends, Query
from fastapi.responses import Response
from sqlalchemy.orm import Session

from app.database import get_db
from app.models.entities import User
from app.services.auth_service import get_current_user
from app.services.report_service import generate_csv_report, generate_pdf_executive_report

router = APIRouter(prefix="/api/reports", tags=["Reports & Exports"])


@router.get("/export/csv")
def export_csv(
    report_type: str = Query(default="inventory", pattern="^(inventory|shipments|replenishment)$"),
    db: Session = Depends(get_db),
    _current_user: User = Depends(get_current_user),
):
    content, filename = generate_csv_report(db, report_type=report_type)
    return Response(
        content=content,
        media_type="text/csv",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


@router.get("/export/pdf")
def export_pdf(
    db: Session = Depends(get_db),
    _current_user: User = Depends(get_current_user),
):
    pdf_bytes, filename = generate_pdf_executive_report(db)
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )
