from typing import Any, Dict, List, Optional
from pydantic import BaseModel


class BaselineCreateRequest(BaseModel):
    allow_partial: bool = False


class BaselineFeatureStat(BaseModel):
    median: float
    mad: float
    scale_floor: float = 0.01
    recordings_used: int


class BaselineResponse(BaseModel):
    baseline_status: str
    recordings_used: int
    required_recordings: int
    features: Dict[str, BaselineFeatureStat]


class BaselineProgressResponse(BaseModel):
    baseline_status: str
    eligible_recordings: int
    required_recordings: int
    progress_percent: float
    deviation_history: List[Dict[str, Any]]


class BaselineFeaturesResponse(BaseModel):
    baseline_status: str
    features: Dict[str, BaselineFeatureStat]
