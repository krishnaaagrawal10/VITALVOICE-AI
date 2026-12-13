from pathlib import Path
from typing import List
from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session

from app.config import get_settings
from app.core.deps import get_current_user
from app.database import crud
from app.database.connection import get_db
from app.models.db_models import User
from app.schemas.dashboard import ReportOut
from app.services.report_service import generate_pdf_report

router = APIRouter(prefix="/reports", tags=["Reports"])


@router.get("", response_model=List[ReportOut])
def list_reports(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    rows = crud.list_user_reports(db, current_user.id)
    return [
        ReportOut(
            id=r.id,
            analysis_id=r.analysis_id,
            title=r.title,
            summary=r.summary,
            pdf_available=True,
            created_at=r.created_at,
        )
        for r in rows
    ]


@router.get("/{report_id}", response_model=ReportOut)
def get_report(
    report_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    report = crud.get_report(db, report_id, user_id=current_user.id)
    if not report:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Report not found")
    return ReportOut(
        id=report.id,
        analysis_id=report.analysis_id,
        title=report.title,
        summary=report.summary,
        pdf_available=True,
        created_at=report.created_at,
    )


@router.get("/{report_id}/pdf")
def download_report_pdf(
    report_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    report = crud.get_report(db, report_id, user_id=current_user.id)
    if not report:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Report not found")

    settings = get_settings()
    pdf_path = Path(report.file_path) if report.file_path else Path(settings.REPORTS_DIR) / f"report_{report.analysis_id}.pdf"
    if not pdf_path.exists():
        generate_pdf_report(str(pdf_path), report.title, report.summary)

    return FileResponse(
        path=str(pdf_path),
        media_type="application/pdf",
        filename=f"vitalvoice_report_{report.id[:8]}.pdf",
    )
