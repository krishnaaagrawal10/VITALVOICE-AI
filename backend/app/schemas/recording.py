from datetime import datetime
from typing import Any, Dict, List, Optional
from pydantic import BaseModel, ConfigDict


class RecordingUploadResponse(BaseModel):
    success: bool = True
    recording_id: str
    status: str
    duration: Optional[float] = None
    format: str
    task_type: str


class RecordingOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    original_filename: Optional[str] = None
    file_format: str
    task_type: str
    duration: Optional[float] = None
    status: str
    quality_passed: Optional[bool] = None
    quality_metrics: Optional[Dict[str, Any]] = None
    baseline_eligible: bool
    created_at: datetime


class QualityCheckResponse(BaseModel):
    success: bool = True
    recording_id: str
    passed: bool
    status: str
    metrics: Dict[str, Any]
    issues: List[str]
