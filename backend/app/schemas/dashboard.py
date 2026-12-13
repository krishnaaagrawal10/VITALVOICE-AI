from datetime import datetime
from typing import Any, Dict, List, Optional
from pydantic import BaseModel, ConfigDict


class AlertOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    analysis_id: Optional[str] = None
    level: str
    title: str
    message: str
    acknowledged: bool
    created_at: datetime


class DashboardOverviewResponse(BaseModel):
    user: Dict[str, Any]
    total_recordings: int
    baseline_status: str
    baseline_recordings_used: int
    baseline_required_recordings: int
    latest_analysis: Optional[Dict[str, Any]] = None
    voice_trend: Dict[str, List[float]]
    alerts: List[AlertOut]
    disclaimer: str


class TrendsResponse(BaseModel):
    timestamps: List[str]
    features: Dict[str, List[float]]


class RecentActivityResponse(BaseModel):
    recordings: List[Dict[str, Any]]
    analyses: List[Dict[str, Any]]


class ReportOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    analysis_id: str
    title: str
    summary: Dict[str, Any]
    pdf_available: bool = True
    created_at: datetime
