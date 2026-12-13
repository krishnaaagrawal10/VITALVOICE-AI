"""
Seeds a demonstration user and clearly labeled synthetic voice recordings + personal baseline
for hackathon testing and frontend integration (Section 10).
"""
from pathlib import Path
import wave
import numpy as np

from app.config import get_settings
from app.core.security import hash_password
from app.database import crud
from app.database.connection import SessionLocal, init_db
from app.services.pipeline_service import execute_analysis_pipeline


def _write_synthetic_wav(path: Path, f0: float = 150.0, duration: float = 4.0, sr: int = 16000) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    t = np.linspace(0, duration, int(sr * duration), endpoint=False)
    # Harmonic vowel-like synthetic waveform + tiny ambient floor
    rng = np.random.default_rng(int(f0 * 10))
    sig = (
        0.40 * np.sin(2 * np.pi * f0 * t)
        + 0.20 * np.sin(2 * np.pi * 2 * f0 * t)
        + 0.10 * np.sin(2 * np.pi * 3 * f0 * t)
        + 0.004 * rng.normal(size=len(t))
    )
    # Add short quiet pauses at start/end so SNR & VAD behave naturally
    sig[: int(0.3 * sr)] *= 0.02
    sig[-int(0.3 * sr) :] *= 0.02
    pcm = np.clip(sig * 32767.0, -32767, 32767).astype(np.int16)

    with wave.open(str(path), "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sr)
        wf.writeframes(pcm.tobytes())


def seed_demo_data() -> None:
    settings = get_settings()
    settings.ensure_directories()
    init_db()

    db = SessionLocal()
    try:
        demo_email = "demo@vitalvoice.ai"
        user = crud.get_user_by_email(db, demo_email)
        if user:
            print(f"Demo user already exists: {demo_email}")
            return

        user = crud.create_user(
            db,
            name="Demo User (Synthetic)",
            email=demo_email,
            password_hash=hash_password("DemoUser123!"),
            age=28,
            gender="prefer_not_to_say",
        )
        crud.record_consent(db, user_id=user.id, consent_type="voice_monitoring", granted=True)
        crud.record_consent(db, user_id=user.id, consent_type="data_storage", granted=True)

        # Create 5 synthetic quality-passing recordings to establish personal baseline
        pitches = [148.0, 150.0, 151.5, 149.2, 150.8]
        for idx, f0 in enumerate(pitches, start=1):
            wav_path = Path(settings.UPLOAD_DIR) / user.id / f"synthetic_baseline_{idx}.wav"
            _write_synthetic_wav(wav_path, f0=f0, duration=4.0)
            rec = crud.create_recording(
                db,
                user_id=user.id,
                file_path=str(wav_path),
                original_filename=f"synthetic_baseline_{idx}.wav",
                file_format="wav",
                task_type="sustained_vowel",
                duration=4.0,
            )
            analysis = crud.create_analysis(db, recording_id=rec.id, user_id=user.id)
            execute_analysis_pipeline(db, analysis.id)

        print(f"Seeded demo account: {demo_email} / DemoUser123! with 5 synthetic baseline recordings.")
    finally:
        db.close()


if __name__ == "__main__":
    seed_demo_data()
