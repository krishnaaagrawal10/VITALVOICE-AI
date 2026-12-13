# VITALVOICE AI — System Architecture

## 1. Purpose & Positioning
VITALVOICE AI is an AI-powered voice health-monitoring platform designed as a **screening and longitudinal monitoring aid** — **not** a clinical diagnostic system.

Core capabilities:
1. **Population-level pattern analysis**: Evaluates voice features against patterns represented in UCI Parkinson's research datasets (UCI 174 & UCI 189).
2. **Personal voice monitoring**: Establishes an individual baseline from the user's first 5 quality-passing recordings (using median and MAD) and measures robust Z-score deviations over time.
3. **Explainable insights & deterministic triage**: Combines deterministic Green / Amber / Red triage rules and independent emergency symptom overrides with structured plain-language explanations (optionally formatted by Gemini API without inventing thresholds or diagnoses).

## 2. High-Level Request & Processing Flow

```text
React Frontend (Member 3)
  │
  ├── POST /api/v1/auth/*           (JWT access + refresh token rotation & revocation)
  ├── GET/PUT /api/v1/users/*       (Profile, explicit consent, symptom check-ins)
  ├── POST /api/v1/recordings/upload (Multipart WAV/WebM + task_type)
  │     └── Quality check + Audio preprocessing + Metadata persisted in PostgreSQL
  ├── POST /api/v1/analysis/{id}/run
  │     ├── 1. AudioProcessor (mono, 16 kHz) & QualityChecker (duration, SNR, clipping, VAD)
  │     ├── 2. FeatureExtractor (pitch/F0, jitter, shimmer, HNR, MFCC, RMS energy, speech rate, pause ratio, ZCR)
  │     ├── 3. ModelService (UCI 174 classifier score + UCI 189 UPDRS regression if compatible)
  │     ├── 4. BaselineService (robust_z = 0.6745 * (x - median) / max(MAD, scale_floor))
  │     ├── 5. TriageService (deterministic Green/Amber/Red + emergency symptom override)
  │     └── 6. ExplanationService (structured summary; optional Gemini narrative)
  ├── GET/POST /api/v1/baseline/*   (First 5 quality-passing recordings -> median/MAD; never auto-add flagged)
  ├── GET /api/v1/dashboard/*       (Overview, trends, alerts, recent activity)
  └── GET /api/v1/reports/*         (JSON & downloadable PDF reports)
```

## 3. Pluggable Service Boundaries (Member 1 ↔ Member 2 & Member 4)

Member 1 exposes clean Python service interfaces in `backend/app/services/`:
- `audio_processor.py` & `quality_checker.py` & `feature_extractor.py`: Owned by Member 4; includes a working built-in WAV/PCM DSP implementation (using `wave`, `numpy`, `scipy`) plus optional `librosa`/`parselmouth`/`silero-vad` hook points.
- `model_service.py`: Owned by Member 2; automatically loads `backend/app/ml_models/feature_schema.json` and exported `.joblib`/`.pkl` artifacts when dropped in, and falls back gracefully with `"model_status": "stub"` / `severity_estimate: null` when artifacts are absent or task-incompatible.
- `baseline_service.py`, `triage_service.py`, `explanation_service.py`: Owned by Member 4, fully wired into PostgreSQL via Member 1's CRUD layer with complete deterministic baseline & triage implementations ready out of the box.

## 4. Security & Privacy Controls
- Passwords hashed with `bcrypt`.
- Short-lived JWT access tokens + database-tracked refresh tokens (`refresh_tokens` table) enabling real revocation on `/auth/logout` and rotation on `/auth/refresh`.
- Strict ownership checks (`user_id == current_user.id`) on all recordings, analyses, baselines, symptom check-ins, alerts, and reports.
- Explicit informed consent tracking (`POST /users/consent`) and hard deletion of raw audio files + cascading DB records (`DELETE /recordings/{recording_id}`).
