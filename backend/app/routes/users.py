from typing import List
from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session

from app.core.deps import get_current_user
from app.database import crud
from app.database.connection import get_db
from app.models.db_models import User
from app.schemas.user import (
    ConsentCreateRequest,
    ConsentOut,
    ConsentStatusResponse,
    SymptomCheckinOut,
    SymptomCheckinRequest,
    UserProfileResponse,
    UserProfileUpdate,
)

router = APIRouter(prefix="/users", tags=["Users, Consent & Symptoms"])


def _has_required_consent(db: Session, user_id: str) -> bool:
    consents = crud.get_user_consents(db, user_id)
    latest_by_type = {}
    for c in consents:
        if c.consent_type not in latest_by_type:
            latest_by_type[c.consent_type] = c.granted
    return bool(latest_by_type.get("voice_monitoring", False))


@router.get("/profile", response_model=UserProfileResponse)
def get_profile(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return UserProfileResponse(
        id=current_user.id,
        name=current_user.name,
        email=current_user.email,
        age=current_user.age,
        gender=current_user.gender,
        has_required_consent=_has_required_consent(db, current_user.id),
        created_at=current_user.created_at,
    )


@router.put("/profile", response_model=UserProfileResponse)
def update_profile(
    payload: UserProfileUpdate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    updated = crud.update_user_profile(
        db,
        current_user,
        name=payload.name,
        age=payload.age,
        gender=payload.gender,
    )
    return UserProfileResponse(
        id=updated.id,
        name=updated.name,
        email=updated.email,
        age=updated.age,
        gender=updated.gender,
        has_required_consent=_has_required_consent(db, updated.id),
        created_at=updated.created_at,
    )


@router.post("/consent", response_model=ConsentOut, status_code=status.HTTP_201_CREATED)
def submit_consent(
    payload: ConsentCreateRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    consent = crud.record_consent(
        db,
        user_id=current_user.id,
        consent_type=payload.consent_type,
        granted=payload.granted,
        version=payload.version,
    )
    return ConsentOut.model_validate(consent)


@router.get("/consent", response_model=ConsentStatusResponse)
def get_consent_status(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    consents = crud.get_user_consents(db, current_user.id)
    return ConsentStatusResponse(
        user_id=current_user.id,
        has_required_consent=_has_required_consent(db, current_user.id),
        consents=[ConsentOut.model_validate(c) for c in consents],
    )


@router.post("/symptoms", response_model=SymptomCheckinOut, status_code=status.HTTP_201_CREATED)
def submit_symptom_checkin(
    payload: SymptomCheckinRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    # Emergency symptom override is completely independent of ML outputs
    emergency_flag = bool(
        payload.sudden_speech_difficulty
        or payload.facial_drooping
        or payload.severe_breathlessness_at_rest
    )
    checkin = crud.create_symptom_checkin(
        db,
        user_id=current_user.id,
        answers=payload.model_dump(),
        emergency_flag=emergency_flag,
    )

    if emergency_flag:
        guidance = (
            "EMERGENCY NOTICE: You reported acute warning symptoms (sudden speech difficulty, "
            "facial drooping, or severe breathlessness at rest). Seek immediate emergency "
            "medical care regardless of any voice screening score."
        )
        crud.create_alert(
            db,
            user_id=current_user.id,
            analysis_id=None,
            level="emergency",
            title="Emergency Symptom Override Triggered",
            message=guidance,
        )
    else:
        guidance = (
            "Symptom check-in recorded. Continue routine monitoring and consult a healthcare "
            "professional if symptoms persist or worsen."
        )

    return SymptomCheckinOut(
        id=checkin.id,
        answers=checkin.answers,
        emergency_flag=checkin.emergency_flag,
        created_at=checkin.created_at,
        guidance=guidance,
    )


@router.get("/symptoms", response_model=List[SymptomCheckinOut])
def get_symptom_history(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    rows = crud.get_user_symptoms(db, current_user.id)
    return [
        SymptomCheckinOut(
            id=r.id,
            answers=r.answers,
            emergency_flag=r.emergency_flag,
            created_at=r.created_at,
        )
        for r in rows
    ]
