from datetime import datetime, timezone
from typing import Dict, List, Optional
from sqlalchemy import desc
from sqlalchemy.orm import Session

from app.models.db_models import (
    Alert,
    Analysis,
    Baseline,
    Consent,
    ModelVersion,
    Recording,
    RefreshToken,
    Report,
    SymptomCheckin,
    User,
    VoiceFeature,
)


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


# --- Users & Auth ---

def get_user_by_id(db: Session, user_id: str) -> Optional[User]:
    return db.query(User).filter(User.id == user_id).first()


def get_user_by_email(db: Session, email: str) -> Optional[User]:
    return db.query(User).filter(User.email == email.lower().strip()).first()


def create_user(
    db: Session,
    *,
    name: str,
    email: str,
    password_hash: str,
    age: Optional[int] = None,
    gender: Optional[str] = None,
) -> User:
    user = User(
        name=name.strip(),
        email=email.lower().strip(),
        password_hash=password_hash,
        age=age,
        gender=gender,
    )
    db.add(user)
    db.commit()
    db.refresh(user)
    return user


def update_user_profile(
    db: Session,
    user: User,
    *,
    name: Optional[str] = None,
    age: Optional[int] = None,
    gender: Optional[str] = None,
) -> User:
    if name is not None:
        user.name = name.strip()
    if age is not None:
        user.age = age
    if gender is not None:
        user.gender = gender
    user.updated_at = _utcnow()
    db.commit()
    db.refresh(user)
    return user


def store_refresh_token(db: Session, *, user_id: str, token_jti: str, expires_at: datetime) -> RefreshToken:
    token = RefreshToken(user_id=user_id, token_jti=token_jti, expires_at=expires_at)
    db.add(token)
    db.commit()
    db.refresh(token)
    return token


def get_refresh_token(db: Session, token_jti: str) -> Optional[RefreshToken]:
    return db.query(RefreshToken).filter(RefreshToken.token_jti == token_jti).first()


def revoke_refresh_token(db: Session, token_jti: str) -> None:
    token = get_refresh_token(db, token_jti)
    if token and not token.revoked:
        token.revoked = True
        db.commit()


def revoke_all_user_tokens(db: Session, user_id: str) -> int:
    count = (
        db.query(RefreshToken)
        .filter(RefreshToken.user_id == user_id, RefreshToken.revoked.is_(False))
        .update({"revoked": True})
    )
    db.commit()
    return count


# --- Consents & Symptom Check-ins ---

def record_consent(
    db: Session,
    *,
    user_id: str,
    consent_type: str,
    granted: bool,
    version: str = "1.0",
) -> Consent:
    consent = Consent(
        user_id=user_id,
        consent_type=consent_type,
        granted=granted,
        version=version,
    )
    db.add(consent)
    db.commit()
    db.refresh(consent)
    return consent


def get_user_consents(db: Session, user_id: str) -> List[Consent]:
    return (
        db.query(Consent)
        .filter(Consent.user_id == user_id)
        .order_by(desc(Consent.granted_at))
        .all()
    )


def create_symptom_checkin(
    db: Session,
    *,
    user_id: str,
    answers: dict,
    emergency_flag: bool,
) -> SymptomCheckin:
    checkin = SymptomCheckin(
        user_id=user_id,
        answers=answers,
        emergency_flag=emergency_flag,
    )
    db.add(checkin)
    db.commit()
    db.refresh(checkin)
    return checkin


def get_user_symptoms(db: Session, user_id: str, limit: int = 50) -> List[SymptomCheckin]:
    return (
        db.query(SymptomCheckin)
        .filter(SymptomCheckin.user_id == user_id)
        .order_by(desc(SymptomCheckin.created_at))
        .limit(limit)
        .all()
    )


def get_latest_symptom_checkin(db: Session, user_id: str) -> Optional[SymptomCheckin]:
    return (
        db.query(SymptomCheckin)
        .filter(SymptomCheckin.user_id == user_id)
        .order_by(desc(SymptomCheckin.created_at))
        .first()
    )


# --- Recordings & Voice Features ---

def create_recording(
    db: Session,
    *,
    user_id: str,
    file_path: str,
    original_filename: Optional[str],
    file_format: str,
    task_type: str,
    duration: Optional[float] = None,
    status: str = "uploaded",
) -> Recording:
    rec = Recording(
        user_id=user_id,
        file_path=file_path,
        original_filename=original_filename,
        file_format=file_format,
        task_type=task_type,
        duration=duration,
        status=status,
    )
    db.add(rec)
    db.commit()
    db.refresh(rec)
    return rec


def get_recording(db: Session, recording_id: str, user_id: Optional[str] = None) -> Optional[Recording]:
    query = db.query(Recording).filter(Recording.id == recording_id)
    if user_id is not None:
        query = query.filter(Recording.user_id == user_id)
    return query.first()


def list_user_recordings(db: Session, user_id: str, limit: int = 100) -> List[Recording]:
    return (
        db.query(Recording)
        .filter(Recording.user_id == user_id)
        .order_by(desc(Recording.created_at))
        .limit(limit)
        .all()
    )


def update_recording_quality(
    db: Session,
    recording: Recording,
    *,
    passed: bool,
    metrics: dict,
    duration: Optional[float] = None,
    status: Optional[str] = None,
) -> Recording:
    recording.quality_passed = passed
    recording.quality_metrics = metrics
    if duration is not None:
        recording.duration = duration
    recording.status = status or ("quality_passed" if passed else "quality_failed")
    if not passed:
        recording.baseline_eligible = False
    db.commit()
    db.refresh(recording)
    return recording


def delete_recording(db: Session, recording: Recording) -> None:
    db.delete(recording)
    db.commit()


def replace_recording_features(
    db: Session,
    *,
    recording_id: str,
    features: Dict[str, float],
    units: Optional[Dict[str, str]] = None,
) -> List[VoiceFeature]:
    db.query(VoiceFeature).filter(VoiceFeature.recording_id == recording_id).delete()
    units = units or {}
    rows = [
        VoiceFeature(
            recording_id=recording_id,
            feature_name=name,
            feature_value=float(value),
            unit=units.get(name),
        )
        for name, value in features.items()
        if value is not None
    ]
    db.add_all(rows)
    db.commit()
    return rows


def get_recording_features(db: Session, recording_id: str) -> List[VoiceFeature]:
    return db.query(VoiceFeature).filter(VoiceFeature.recording_id == recording_id).all()


def get_baseline_eligible_recordings(db: Session, user_id: str) -> List[Recording]:
    return (
        db.query(Recording)
        .filter(
            Recording.user_id == user_id,
            Recording.quality_passed.is_(True),
            Recording.baseline_eligible.is_(True),
        )
        .order_by(Recording.created_at.asc())
        .all()
    )


# --- Baselines ---

def get_user_baselines(db: Session, user_id: str) -> List[Baseline]:
    return db.query(Baseline).filter(Baseline.user_id == user_id).all()


def upsert_user_baselines(
    db: Session,
    *,
    user_id: str,
    feature_stats: Dict[str, dict],
    recordings_used: int,
    status: str = "established",
) -> List[Baseline]:
    db.query(Baseline).filter(Baseline.user_id == user_id).delete()
    rows = [
        Baseline(
            user_id=user_id,
            feature_name=feature_name,
            median=float(stat["median"]),
            mad=float(stat["mad"]),
            scale_floor=float(stat.get("scale_floor", 0.01)),
            recordings_used=recordings_used,
            status=status,
        )
        for feature_name, stat in feature_stats.items()
    ]
    db.add_all(rows)
    db.commit()
    return rows


# --- Analyses, Alerts, Reports ---

def create_analysis(
    db: Session,
    *,
    recording_id: str,
    user_id: str,
    status: str = "processing",
    model_version: str = "v1.0-research",
) -> Analysis:
    analysis = Analysis(
        recording_id=recording_id,
        user_id=user_id,
        status=status,
        model_version=model_version,
    )
    db.add(analysis)
    db.commit()
    db.refresh(analysis)
    return analysis


def complete_analysis(
    db: Session,
    analysis: Analysis,
    *,
    model_version: str,
    score: Optional[float],
    severity_estimate: Optional[float],
    ml_results: dict,
    baseline_comparison: dict,
    triage_level: str,
    triage_payload: dict,
    explanation: dict,
) -> Analysis:
    analysis.status = "completed"
    analysis.model_version = model_version
    analysis.score = score
    analysis.severity_estimate = severity_estimate
    analysis.ml_results = ml_results
    analysis.baseline_comparison = baseline_comparison
    analysis.triage_level = triage_level
    analysis.triage_payload = triage_payload
    analysis.explanation = explanation
    analysis.completed_at = _utcnow()
    db.commit()
    db.refresh(analysis)
    return analysis


def fail_analysis(db: Session, analysis: Analysis, error_message: str) -> Analysis:
    analysis.status = "failed"
    analysis.error_message = error_message
    analysis.completed_at = _utcnow()
    db.commit()
    db.refresh(analysis)
    return analysis


def get_analysis(db: Session, analysis_id: str, user_id: Optional[str] = None) -> Optional[Analysis]:
    query = db.query(Analysis).filter(Analysis.id == analysis_id)
    if user_id is not None:
        query = query.filter(Analysis.user_id == user_id)
    return query.first()


def list_user_analyses(db: Session, user_id: str, limit: int = 50) -> List[Analysis]:
    return (
        db.query(Analysis)
        .filter(Analysis.user_id == user_id)
        .order_by(desc(Analysis.created_at))
        .limit(limit)
        .all()
    )


def create_alert(
    db: Session,
    *,
    user_id: str,
    analysis_id: Optional[str],
    level: str,
    title: str,
    message: str,
) -> Alert:
    alert = Alert(
        user_id=user_id,
        analysis_id=analysis_id,
        level=level,
        title=title,
        message=message,
    )
    db.add(alert)
    db.commit()
    db.refresh(alert)
    return alert


def list_user_alerts(db: Session, user_id: str, limit: int = 50) -> List[Alert]:
    return (
        db.query(Alert)
        .filter(Alert.user_id == user_id)
        .order_by(desc(Alert.created_at))
        .limit(limit)
        .all()
    )


def create_report(
    db: Session,
    *,
    user_id: str,
    analysis_id: str,
    title: str,
    summary: dict,
    file_path: Optional[str] = None,
) -> Report:
    report = Report(
        user_id=user_id,
        analysis_id=analysis_id,
        title=title,
        summary=summary,
        file_path=file_path,
    )
    db.add(report)
    db.commit()
    db.refresh(report)
    return report


def list_user_reports(db: Session, user_id: str, limit: int = 50) -> List[Report]:
    return (
        db.query(Report)
        .filter(Report.user_id == user_id)
        .order_by(desc(Report.created_at))
        .limit(limit)
        .all()
    )


def get_report(db: Session, report_id: str, user_id: Optional[str] = None) -> Optional[Report]:
    query = db.query(Report).filter(Report.id == report_id)
    if user_id is not None:
        query = query.filter(Report.user_id == user_id)
    return query.first()


def register_model_version(
    db: Session,
    *,
    model_name: str,
    version: str,
    dataset_source: str,
    metrics: Optional[dict] = None,
) -> ModelVersion:
    mv = ModelVersion(
        model_name=model_name,
        version=version,
        dataset_source=dataset_source,
        metrics=metrics or {},
    )
    db.add(mv)
    db.commit()
    db.refresh(mv)
    return mv
