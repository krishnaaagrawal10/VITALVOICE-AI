from datetime import datetime
from typing import Optional
from pydantic import BaseModel, ConfigDict, Field

from app.schemas.common import ValidatedEmail


class UserOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    name: str
    email: ValidatedEmail
    age: Optional[int] = None
    gender: Optional[str] = None
    created_at: Optional[datetime] = None


class RegisterRequest(BaseModel):
    name: str = Field(..., min_length=1, max_length=120)
    email: ValidatedEmail
    password: str = Field(..., min_length=8, max_length=128)
    age: Optional[int] = Field(default=None, ge=1, le=120)
    gender: Optional[str] = Field(default=None, max_length=50)


class LoginRequest(BaseModel):
    email: ValidatedEmail
    password: str = Field(..., min_length=1)


class RefreshRequest(BaseModel):
    refresh_token: str


class LogoutRequest(BaseModel):
    refresh_token: Optional[str] = None


class AuthResponse(BaseModel):
    success: bool = True
    message: str
    user: UserOut
    access_token: str
    refresh_token: str
    token_type: str = "bearer"


class TokenPairResponse(BaseModel):
    success: bool = True
    access_token: str
    refresh_token: str
    token_type: str = "bearer"


class MessageResponse(BaseModel):
    success: bool = True
    message: str
