from datetime import datetime
from typing import Any, Dict, List, Optional
from pydantic import BaseModel, ConfigDict


class AnalysisRunResponse(BaseModel):
    success: bool = True
    analysis_id: str
    recording_id: str
    status: str
    message: str


class AnalysisStatusResponse(BaseModel):
    analysis_id: str
    recording_id: str
    status: str
    created_at: datetime
    completed_at: Optional[datetime] = None
    error_message: Optional[str] = None


class AnalysisResultResponse(BaseModel):
    model_config = ConfigDict(protected_namespaces=())

    analysis_id: str
    recording_id: str
    status: str
    model_version: str
    quality: Dict[str, Any]
    features: Dict[str, float]
    ml_results: Dict[str, Any]
    baseline_comparison: Dict[str, Any]
    triage: Dict[str, Any]
    explanation: Optional[Dict[str, Any]] = None
    disclaimer: str
    created_at: datetime
    completed_at: Optional[datetime] = None


class FeaturesResponse(BaseModel):
    analysis_id: str
    recording_id: str
    features: Dict[str, float]
    units: Dict[str, str]


class ExplanationResponse(BaseModel):
    analysis_id: str
    triage_level: str
    summary: str
    feature_changes: List[Dict[str, Any]]
    next_steps: List[str]
    limitations: List[str]
    disclaimer: str
