from typing import Dict, List
from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.config import get_settings
from app.core.deps import get_current_user
from app.database import crud
from app.database.connection import get_db
from app.models.db_models import User
from app.schemas.dashboard import (
    AlertOut,
    DashboardOverviewResponse,
    RecentActivityResponse,
    TrendsResponse,
)
from app.services.explanation_service import DISCLAIMER

router = APIRouter(prefix="/dashboard", tags=["Dashboard"])

TREND_FEATURES = ["pitch_mean", "jitter", "shimmer", "hnr", "rms_energy", "pause_ratio"]


def _build_trends(db: Session, user_id: str, limit: int = 20):
    recordings = list(reversed(crud.list_user_recordings(db, user_id, limit=limit)))
    timestamps: List[str] = []
    series: Dict[str, List[float]] = {k: [] for k in TREND_FEATURES}

    for rec in recordings:
        feats = {f.feature_name: f.feature_value for f in crud.get_recording_features(db, rec.id)}
        if not feats:
            continue
        timestamps.append(rec.created_at.strftime("%Y-%m-%d %H:%M"))
        for key in TREND_FEATURES:
            if key in feats:
                series[key].append(round(float(feats[key]), 4))

    return timestamps, {k: v for k, v in series.items() if v}


@router.get("/overview", response_model=DashboardOverviewResponse)
def get_dashboard_overview(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    settings = get_settings()
    recordings = crud.list_user_recordings(db, current_user.id)
    baselines = crud.get_user_baselines(db, current_user.id)
    analyses = crud.list_user_analyses(db, current_user.id, limit=10)
    alerts = crud.list_user_alerts(db, current_user.id, limit=10)
    _, trend_series = _build_trends(db, current_user.id, limit=15)

    latest_completed = next((a for a in analyses if a.status == "completed"), None)
    latest_payload = None
    if latest_completed:
        latest_payload = {
            "analysis_id": latest_completed.id,
            "level": latest_completed.triage_level,
            "date": latest_completed.created_at.strftime("%Y-%m-%d"),
            "score": latest_completed.score,
        }

    return DashboardOverviewResponse(
        user={"id": current_user.id, "name": current_user.name, "email": current_user.email},
        total_recordings=len(recordings),
        baseline_status=baselines[0].status if baselines else "pending",
        baseline_recordings_used=baselines[0].recordings_used if baselines else len(
            crud.get_baseline_eligible_recordings(db, current_user.id)
        ),
        baseline_required_recordings=settings.BASELINE_REQUIRED_RECORDINGS,
        latest_analysis=latest_payload,
        voice_trend=trend_series,
        alerts=[AlertOut.model_validate(a) for a in alerts],
        disclaimer=DISCLAIMER,
    )


@router.get("/trends", response_model=TrendsResponse)
def get_dashboard_trends(
    limit: int = Query(default=20, ge=1, le=100),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    timestamps, series = _build_trends(db, current_user.id, limit=limit)
    return TrendsResponse(timestamps=timestamps, features=series)


@router.get("/alerts", response_model=List[AlertOut])
def get_dashboard_alerts(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    alerts = crud.list_user_alerts(db, current_user.id)
    return [AlertOut.model_validate(a) for a in alerts]


@router.get("/recent-activity", response_model=RecentActivityResponse)
def get_recent_activity(
    limit: int = Query(default=10, ge=1, le=50),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    recs = crud.list_user_recordings(db, current_user.id, limit=limit)
    analyses = crud.list_user_analyses(db, current_user.id, limit=limit)
    return RecentActivityResponse(
        recordings=[
            {
                "id": r.id,
                "task_type": r.task_type,
                "duration": r.duration,
                "status": r.status,
                "quality_passed": r.quality_passed,
                "created_at": r.created_at.isoformat(),
            }
            for r in recs
        ],
        analyses=[
            {
                "id": a.id,
                "recording_id": a.recording_id,
                "status": a.status,
                "triage_level": a.triage_level,
                "score": a.score,
                "created_at": a.created_at.isoformat(),
            }
            for a in analyses
        ],
    )
