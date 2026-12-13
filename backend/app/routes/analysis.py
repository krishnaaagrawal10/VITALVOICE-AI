from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.core.deps import get_current_user
from app.database import crud
from app.database.connection import get_db
from app.models.db_models import User
from app.schemas.analysis import (
    AnalysisResultResponse,
    AnalysisRunResponse,
    AnalysisStatusResponse,
    ExplanationResponse,
    FeaturesResponse,
)
from app.services.explanation_service import DISCLAIMER
from app.services.feature_extractor import FEATURE_UNITS
from app.services.pipeline_service import execute_analysis_pipeline, run_analysis_background

router = APIRouter(prefix="/analysis", tags=["Analysis"])


@router.post("/{recording_id}/run", response_model=AnalysisRunResponse)
def run_analysis(
    recording_id: str,
    background_tasks: BackgroundTasks,
    async_mode: bool = Query(default=False, description="Run pipeline asynchronously in background"),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    rec = crud.get_recording(db, recording_id, user_id=current_user.id)
    if not rec:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Recording not found")

    analysis = crud.create_analysis(db, recording_id=rec.id, user_id=current_user.id, status="processing")

    if async_mode:
        background_tasks.add_task(run_analysis_background, analysis.id)
        return AnalysisRunResponse(
            success=True,
            analysis_id=analysis.id,
            recording_id=rec.id,
            status="processing",
            message="Voice analysis started",
        )

    completed = execute_analysis_pipeline(db, analysis.id)
    if completed.status == "failed":
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=completed.error_message or "Analysis failed",
        )

    return AnalysisRunResponse(
        success=True,
        analysis_id=completed.id,
        recording_id=rec.id,
        status=completed.status,
        message="Voice analysis completed",
    )


@router.get("/{analysis_id}", response_model=AnalysisResultResponse)
def get_analysis_result(
    analysis_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    analysis = crud.get_analysis(db, analysis_id, user_id=current_user.id)
    if not analysis:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Analysis not found")

    rec = crud.get_recording(db, analysis.recording_id, user_id=current_user.id)
    feature_rows = crud.get_recording_features(db, analysis.recording_id)
    features = {f.feature_name: f.feature_value for f in feature_rows}

    return AnalysisResultResponse(
        analysis_id=analysis.id,
        recording_id=analysis.recording_id,
        status=analysis.status,
        model_version=analysis.model_version,
        quality=(rec.quality_metrics if rec and rec.quality_metrics else {}),
        features=features,
        ml_results=analysis.ml_results or {},
        baseline_comparison=analysis.baseline_comparison or {"available": False, "deviating_features": []},
        triage=analysis.triage_payload or {"level": analysis.triage_level},
        explanation=analysis.explanation,
        disclaimer=DISCLAIMER,
        created_at=analysis.created_at,
        completed_at=analysis.completed_at,
    )


@router.get("/{analysis_id}/features", response_model=FeaturesResponse)
def get_analysis_features(
    analysis_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    analysis = crud.get_analysis(db, analysis_id, user_id=current_user.id)
    if not analysis:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Analysis not found")

    feature_rows = crud.get_recording_features(db, analysis.recording_id)
    features = {f.feature_name: f.feature_value for f in feature_rows}
    units = {f.feature_name: (f.unit or FEATURE_UNITS.get(f.feature_name, "")) for f in feature_rows}
    return FeaturesResponse(
        analysis_id=analysis.id,
        recording_id=analysis.recording_id,
        features=features,
        units=units,
    )


@router.get("/{analysis_id}/explanation", response_model=ExplanationResponse)
def get_analysis_explanation(
    analysis_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    analysis = crud.get_analysis(db, analysis_id, user_id=current_user.id)
    if not analysis:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Analysis not found")
    if not analysis.explanation:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Explanation not yet ready")

    exp = analysis.explanation
    return ExplanationResponse(
        analysis_id=analysis.id,
        triage_level=exp.get("triage_level", analysis.triage_level),
        summary=exp.get("summary", ""),
        feature_changes=exp.get("feature_changes", []),
        next_steps=exp.get("next_steps", []),
        limitations=exp.get("limitations", []),
        disclaimer=exp.get("disclaimer", DISCLAIMER),
    )


@router.get("/{analysis_id}/status", response_model=AnalysisStatusResponse)
def get_analysis_status(
    analysis_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    analysis = crud.get_analysis(db, analysis_id, user_id=current_user.id)
    if not analysis:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Analysis not found")
    return AnalysisStatusResponse(
        analysis_id=analysis.id,
        recording_id=analysis.recording_id,
        status=analysis.status,
        created_at=analysis.created_at,
        completed_at=analysis.completed_at,
        error_message=analysis.error_message,
    )
