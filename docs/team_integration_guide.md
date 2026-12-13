# Team Integration Guide (Member 1 -> Members 2, 3 & 4)

## For Member 2 — Aryan Ahirwar (AI/ML)
1. Train your UCI 174 classifier and UCI 189 regressor inside `ml/training/`.
2. Export your model artifacts into `backend/app/ml_models/`:
   - `parkinsons_classifier.joblib` (or `.pkl`)
   - `updrs_regressor.joblib` (optional)
   - `feature_schema.json` defining exact expected feature names, order, units, and compatible `task_type`s (e.g. `["sustained_vowel"]`).
3. `backend/app/services/model_service.py` automatically discovers `feature_schema.json` and loads your artifacts. If an artifact is missing or `task_type` is incompatible, `ModelService.predict(...)` returns structured research placeholders with `severity_estimate: null` and non-diagnostic disclaimers so the rest of the app never crashes.

## For Member 3 — Krishna Agrawal (Frontend)
1. Base API URL: `http://localhost:8000/api/v1` (CORS already allows `http://localhost:5173` and `http://localhost:3000`).
2. Auth flow:
   - `POST /api/v1/auth/register` or `POST /api/v1/auth/login` returns `access_token` and `refresh_token`.
   - Attach `Authorization: Bearer <access_token>` on all requests.
   - On `401`, call `POST /api/v1/auth/refresh` with `{"refresh_token": "..."}`.
3. Core recording -> analysis flow:
   - Upload audio via `POST /api/v1/recordings/upload` (`FormData`: `audio`, `task_type`).
   - Run analysis via `POST /api/v1/analysis/{recording_id}/run` (returns completed result immediately, or pass `?async_mode=true` and poll `GET /api/v1/analysis/{analysis_id}/status`).
   - Render dashboard from `GET /api/v1/dashboard/overview` and trends from `GET /api/v1/dashboard/trends`.
4. Demo user seeded via `python -m app.seed`:
   - Email: `demo@vitalvoice.ai`
   - Password: `DemoUser123!`

## For Member 4 — Adityaraj Gupta (Audio, Baseline & UX)
1. Audio preprocessing, quality checks, and feature extraction live in:
   - `backend/app/services/audio_processor.py`
   - `backend/app/services/quality_checker.py`
   - `backend/app/services/feature_extractor.py`
   They already provide working WAV/PCM DSP extraction (`pitch_mean`, `jitter`, `shimmer`, `hnr`, `rms_energy`, `zero_crossing_rate`, `pause_ratio`, `speech_rate`, `mfcc_mean_1..3`). You can swap in `praat-parselmouth` + `silero-vad` + `librosa` inside those same class methods without changing any route code!
2. Baseline, triage, and explanation logic live in:
   - `backend/app/services/baseline_service.py` (uses `robust_z = 0.6745 * (x - median) / max(MAD, scale_floor)`, first 5 quality-passing recordings, never auto-adds flagged recordings).
   - `backend/app/services/triage_service.py` (deterministic Green / Amber / Red + independent emergency symptom override).
   - `backend/app/services/explanation_service.py` (structured explanations + optional Gemini narrative formatter).
