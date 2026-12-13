from pathlib import Path
from typing import List, Optional
import uuid
from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile, status
from sqlalchemy.orm import Session

from app.config import get_settings
from app.core.deps import get_current_user
from app.database import crud
from app.database.connection import get_db
from app.models.db_models import User
from app.schemas.auth import MessageResponse
from app.schemas.recording import QualityCheckResponse, RecordingOut, RecordingUploadResponse
from app.services.audio_processor import AudioProcessor
from app.services.pipeline_service import run_quality_check_for_recording

router = APIRouter(prefix="/recordings", tags=["Recordings"])

ALLOWED_TASKS = {"sustained_vowel", "counting", "reading", "conversational"}


@router.post("/upload", response_model=RecordingUploadResponse, status_code=status.HTTP_201_CREATED)
async def upload_recording(
    audio: UploadFile = File(...),
    task_type: str = Form(default="sustained_vowel"),
    duration: Optional[float] = Form(default=None),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    settings = get_settings()
    if task_type not in ALLOWED_TASKS:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Invalid task_type '{task_type}'. Must be one of {sorted(ALLOWED_TASKS)}",
        )

    filename = audio.filename or "recording.wav"
    ext = Path(filename).suffix.lower().lstrip(".") or "wav"
    if ext not in AudioProcessor.SUPPORTED_FORMATS:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Unsupported audio format '.{ext}'. Supported: {sorted(AudioProcessor.SUPPORTED_FORMATS)}",
        )

    content = await audio.read()
    max_bytes = settings.MAX_UPLOAD_MB * 1024 * 1024
    if not content:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Uploaded audio file is empty")
    if len(content) > max_bytes:
        raise HTTPException(
            status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
            detail=f"File exceeds {settings.MAX_UPLOAD_MB} MB limit",
        )

    user_dir = Path(settings.UPLOAD_DIR) / current_user.id
    user_dir.mkdir(parents=True, exist_ok=True)
    stored_path = user_dir / f"{uuid.uuid4()}.{ext}"
    stored_path.write_bytes(content)

    rec = crud.create_recording(
        db,
        user_id=current_user.id,
        file_path=str(stored_path),
        original_filename=filename,
        file_format=ext,
        task_type=task_type,
        duration=duration,
        status="uploaded",
    )

    # Best-effort immediate quality check for WAV or supported formats
    try:
        metrics = run_quality_check_for_recording(db, rec)
        db.refresh(rec)
        rec_duration = metrics.get("duration", rec.duration)
    except Exception:
        rec_duration = rec.duration

    return RecordingUploadResponse(
        success=True,
        recording_id=rec.id,
        status=rec.status,
        duration=rec_duration,
        format=rec.file_format,
        task_type=rec.task_type,
    )


@router.get("", response_model=List[RecordingOut])
def list_recordings(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    rows = crud.list_user_recordings(db, current_user.id)
    return [RecordingOut.model_validate(r) for r in rows]


@router.get("/{recording_id}", response_model=RecordingOut)
def get_recording(
    recording_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    rec = crud.get_recording(db, recording_id, user_id=current_user.id)
    if not rec:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Recording not found")
    return RecordingOut.model_validate(rec)


@router.delete("/{recording_id}", response_model=MessageResponse)
def delete_recording(
    recording_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    rec = crud.get_recording(db, recording_id, user_id=current_user.id)
    if not rec:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Recording not found")

    file_path = Path(rec.file_path)
    if file_path.exists():
        file_path.unlink(missing_ok=True)

    crud.delete_recording(db, rec)
    return MessageResponse(success=True, message="Recording and associated data deleted")


@router.post("/{recording_id}/quality-check", response_model=QualityCheckResponse)
def quality_check(
    recording_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    rec = crud.get_recording(db, recording_id, user_id=current_user.id)
    if not rec:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Recording not found")

    try:
        metrics = run_quality_check_for_recording(db, rec)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc))

    db.refresh(rec)
    return QualityCheckResponse(
        success=True,
        recording_id=rec.id,
        passed=bool(rec.quality_passed),
        status=rec.status,
        metrics=metrics,
        issues=metrics.get("issues", []),
    )
