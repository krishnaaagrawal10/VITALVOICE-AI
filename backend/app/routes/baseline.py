from typing import Dict, List
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.config import get_settings
from app.core.deps import get_current_user
from app.database import crud
from app.database.connection import get_db
from app.models.db_models import User
from app.schemas.baseline import (
    BaselineCreateRequest,
    BaselineFeaturesResponse,
    BaselineFeatureStat,
    BaselineProgressResponse,
    BaselineResponse,
)
from app.services.baseline_service import BaselineService

router = APIRouter(prefix="/baseline", tags=["Personal Baseline"])


def _format_features(rows) -> Dict[str, BaselineFeatureStat]:
    return {
        row.feature_name: BaselineFeatureStat(
            median=row.median,
            mad=row.mad,
            scale_floor=row.scale_floor,
            recordings_used=row.recordings_used,
        )
        for row in rows
    }


def _build_or_recalculate_baseline(db: Session, user_id: str, allow_partial: bool = False):
    settings = get_settings()
    eligible = crud.get_baseline_eligible_recordings(db, user_id)

    feature_maps: List[Dict[str, float]] = []
    for rec in eligible:
        feats = {f.feature_name: f.feature_value for f in crud.get_recording_features(db, rec.id)}
        if feats:
            feature_maps.append(feats)

    required = settings.BASELINE_REQUIRED_RECORDINGS
    if not allow_partial and len(feature_maps) < required:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"At least {required} analyzed quality-passing recordings are required to establish a baseline (found {len(feature_maps)}).",
        )
    if not feature_maps:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="No analyzed quality-passing recordings available to create baseline.",
        )

    selected = feature_maps[:required] if len(feature_maps) >= required else feature_maps
    service = BaselineService()
    stats = service.compute_baseline_stats(selected)
    rows = crud.upsert_user_baselines(
        db,
        user_id=user_id,
        feature_stats=stats,
        recordings_used=len(selected),
        status="established" if len(selected) >= required else "provisional",
    )
    return rows, len(selected)


@router.get("", response_model=BaselineResponse)
def get_baseline(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    settings = get_settings()
    rows = crud.get_user_baselines(db, current_user.id)
    if not rows:
        eligible = crud.get_baseline_eligible_recordings(db, current_user.id)
        return BaselineResponse(
            baseline_status="pending",
            recordings_used=len(eligible),
            required_recordings=settings.BASELINE_REQUIRED_RECORDINGS,
            features={},
        )

    return BaselineResponse(
        baseline_status=rows[0].status,
        recordings_used=rows[0].recordings_used,
        required_recordings=settings.BASELINE_REQUIRED_RECORDINGS,
        features=_format_features(rows),
    )


@router.post("/create", response_model=BaselineResponse, status_code=status.HTTP_201_CREATED)
def create_baseline(
    payload: BaselineCreateRequest = BaselineCreateRequest(),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    settings = get_settings()
    rows, used = _build_or_recalculate_baseline(db, current_user.id, allow_partial=payload.allow_partial)
    return BaselineResponse(
        baseline_status=rows[0].status,
        recordings_used=used,
        required_recordings=settings.BASELINE_REQUIRED_RECORDINGS,
        features=_format_features(rows),
    )


@router.get("/progress", response_model=BaselineProgressResponse)
def get_baseline_progress(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    settings = get_settings()
    required = settings.BASELINE_REQUIRED_RECORDINGS
    eligible = crud.get_baseline_eligible_recordings(db, current_user.id)
    rows = crud.get_user_baselines(db, current_user.id)
    analyses = crud.list_user_analyses(db, current_user.id, limit=30)

    deviation_history = [
        {
            "analysis_id": a.id,
            "recording_id": a.recording_id,
            "created_at": a.created_at.isoformat(),
            "triage_level": a.triage_level,
            "deviating_features": (a.baseline_comparison or {}).get("deviating_features", []),
            "max_abs_z": (a.baseline_comparison or {}).get("max_abs_z", 0.0),
        }
        for a in reversed(analyses)
        if a.status == "completed"
    ]

    progress = min(100.0, round((len(eligible) / max(1, required)) * 100.0, 1))
    return BaselineProgressResponse(
        baseline_status=rows[0].status if rows else "pending",
        eligible_recordings=len(eligible),
        required_recordings=required,
        progress_percent=progress,
        deviation_history=deviation_history,
    )


@router.post("/recalculate", response_model=BaselineResponse)
def recalculate_baseline(
    payload: BaselineCreateRequest = BaselineCreateRequest(allow_partial=True),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    settings = get_settings()
    rows, used = _build_or_recalculate_baseline(db, current_user.id, allow_partial=payload.allow_partial)
    return BaselineResponse(
        baseline_status=rows[0].status,
        recordings_used=used,
        required_recordings=settings.BASELINE_REQUIRED_RECORDINGS,
        features=_format_features(rows),
    )


@router.get("/features", response_model=BaselineFeaturesResponse)
def get_baseline_features(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    rows = crud.get_user_baselines(db, current_user.id)
    return BaselineFeaturesResponse(
        baseline_status=rows[0].status if rows else "pending",
        features=_format_features(rows),
    )
