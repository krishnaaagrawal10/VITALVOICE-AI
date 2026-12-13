from datetime import datetime
from typing import List, Optional
from pydantic import BaseModel, ConfigDict, Field

from app.schemas.common import ValidatedEmail


class UserProfileUpdate(BaseModel):
    name: Optional[str] = Field(default=None, min_length=1, max_length=120)
    age: Optional[int] = Field(default=None, ge=1, le=120)
    gender: Optional[str] = Field(default=None, max_length=50)


class ConsentCreateRequest(BaseModel):
    consent_type: str = Field(
        ...,
        description="e.g. voice_monitoring, data_storage, research_screening",
        min_length=2,
        max_length=80,
    )
    granted: bool = True
    version: str = Field(default="1.0", max_length=20)


class ConsentOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    consent_type: str
    granted: bool
    version: str
    granted_at: datetime


class ConsentStatusResponse(BaseModel):
    user_id: str
    has_required_consent: bool
    consents: List[ConsentOut]


class UserProfileResponse(BaseModel):
    id: str
    name: str
    email: ValidatedEmail
    age: Optional[int] = None
    gender: Optional[str] = None
    has_required_consent: bool
    created_at: datetime


class SymptomCheckinRequest(BaseModel):
    noticed_voice_changes: bool = False
    unusual_breathing_difficulty: bool = False
    sudden_speech_difficulty: bool = False
    facial_drooping: bool = False
    severe_breathlessness_at_rest: bool = False
    notes: Optional[str] = Field(default=None, max_length=1000)


class SymptomCheckinOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    answers: dict
    emergency_flag: bool
    created_at: datetime
    guidance: Optional[str] = None
