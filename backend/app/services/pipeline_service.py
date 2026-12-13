from pathlib import Path
from sqlalchemy.orm import Session

from app.config import get_settings
from app.database import crud
from app.database.connection import SessionLocal
from app.models.db_models import Analysis, Recording
from app.services.audio_processor import AudioProcessor
from app.services.baseline_service import BaselineService
from app.services.explanation_service import ExplanationService
from app.services.feature_extractor import FEATURE_UNITS, FeatureExtractor
from app.services.model_service import ModelService
from app.services.quality_checker import QualityChecker
from app.services.report_service import generate_pdf_report
from app.services.triage_service import TriageService


def run_quality_check_for_recording(db: Session, recording: Recording) -> dict:
    processor = AudioProcessor()
    checker = QualityChecker()

    audio = processor.load_and_preprocess(recording.file_path)
    quality = checker.evaluate(audio)
    metrics = quality.to_dict()
    crud.update_recording_quality(
        db,
        recording,
        passed=quality.passed,
        metrics=metrics,
        duration=quality.duration,
    )
    return metrics


def execute_analysis_pipeline(db: Session, analysis_id: str) -> Analysis:
    analysis = crud.get_analysis(db, analysis_id)
    if not analysis:
        raise ValueError(f"Analysis {analysis_id} not found")

    recording = crud.get_recording(db, analysis.recording_id)
    if not recording:
        return crud.fail_analysis(db, analysis, "Recording not found")

    try:
        processor = AudioProcessor()
        checker = QualityChecker()
        extractor = FeatureExtractor()
        model_service = ModelService()
        baseline_service = BaselineService()
        triage_service = TriageService()
        explanation_service = ExplanationService()

        # 1. Audio preprocessing & quality validation
        audio = processor.load_and_preprocess(recording.file_path)
        quality = checker.evaluate(audio)
        quality_dict = quality.to_dict()
        crud.update_recording_quality(
            db,
            recording,
            passed=quality.passed,
            metrics=quality_dict,
            duration=quality.duration,
            status="analyzed" if quality.passed else "quality_failed",
        )

        # 2. Feature extraction
        features, units = extractor.extract(audio, task_type=recording.task_type)
        crud.replace_recording_features(db, recording_id=recording.id, features=features, units=units)

        # 3. ML inference (UCI models when available, else non-diagnostic placeholder)
        ml_results = model_service.predict(features, task_type=recording.task_type)

        # 4. Personal baseline comparison (first 5 quality-passing eligible recordings)
        settings = get_settings()
        baseline_rows = crud.get_user_baselines(db, analysis.user_id)
        if not baseline_rows:
            eligible = crud.get_baseline_eligible_recordings(db, analysis.user_id)
            if len(eligible) >= settings.BASELINE_REQUIRED_RECORDINGS:
                seed_recs = eligible[: settings.BASELINE_REQUIRED_RECORDINGS]
                feature_maps = [
                    {f.feature_name: f.feature_value for f in crud.get_recording_features(db, rec.id)}
                    for rec in seed_recs
                ]
                feature_maps = [fm for fm in feature_maps if fm]
                if len(feature_maps) >= settings.BASELINE_REQUIRED_RECORDINGS:
                    stats = baseline_service.compute_baseline_stats(feature_maps)
                    baseline_rows = crud.upsert_user_baselines(
                        db,
                        user_id=analysis.user_id,
                        feature_stats=stats,
                        recordings_used=len(feature_maps),
                    )

        baseline_comparison = baseline_service.compare(features, baseline_rows)

        # Do not automatically include flagged recordings in future baseline updates
        if baseline_comparison.get("deviating_features"):
            recording.baseline_eligible = False
            db.commit()

        # 5. Deterministic triage + emergency symptom override
        latest_checkin = crud.get_latest_symptom_checkin(db, analysis.user_id)
        latest_symptoms = latest_checkin.answers if latest_checkin else None
        triage = triage_service.evaluate(
            baseline_comparison=baseline_comparison,
            ml_results=ml_results,
            latest_symptoms=latest_symptoms,
        )

        # 6. Structured explanation
        explanation = explanation_service.generate(
            quality=quality_dict,
            features=features,
            ml_results=ml_results,
            baseline_comparison=baseline_comparison,
            triage=triage,
        )

        completed = crud.complete_analysis(
            db,
            analysis,
            model_version=ml_results.get("model_version", "v1.0-research"),
            score=ml_results.get("parkinsons_pattern_score"),
            severity_estimate=ml_results.get("severity_estimate"),
            ml_results=ml_results,
            baseline_comparison=baseline_comparison,
            triage_level=triage["level"],
            triage_payload=triage,
            explanation=explanation,
        )

        # 7. Create alert if amber/red/emergency
        if triage["level"] in ("amber", "red", "emergency"):
            crud.create_alert(
                db,
                user_id=analysis.user_id,
                analysis_id=completed.id,
                level=triage["level"],
                title=f"Voice Monitoring {triage['level'].title()} Notice",
                message=triage["message"],
            )

        # 8. Auto-generate report summary + PDF
        report_summary = {
            "analysis_id": completed.id,
            "recording_id": recording.id,
            "triage_level": triage["level"],
            "summary_text": explanation["summary"],
            "features": features,
            "units": FEATURE_UNITS,
            "deviating_features": baseline_comparison.get("deviating_features", []),
            "recommendation": triage["recommendation"],
            "created_at": completed.created_at.isoformat(),
        }
        pdf_path = str(Path(settings.REPORTS_DIR) / f"report_{completed.id}.pdf")
        generate_pdf_report(pdf_path, f"Voice Health Report ({completed.id[:8]})", report_summary)
        crud.create_report(
            db,
            user_id=analysis.user_id,
            analysis_id=completed.id,
            title=f"Voice Monitoring Report - {completed.created_at.strftime('%Y-%m-%d')}",
            summary=report_summary,
            file_path=pdf_path,
        )

        return completed
    except Exception as exc:
        return crud.fail_analysis(db, analysis, str(exc))


def run_analysis_background(analysis_id: str) -> None:
    db = SessionLocal()
    try:
        execute_analysis_pipeline(db, analysis_id)
    finally:
        db.close()
