# VITALVOICE AI — PostgreSQL Database Schema

Engine: PostgreSQL 16 (SQLAlchemy 2.0 ORM, UUID string primary keys for cross-DB portability and clean JSON serialization).

## Tables & Columns

1. **`users`**
   - `id` (UUID string, PK)
   - `name` (String, not null)
   - `email` (String, unique, indexed, not null)
   - `password_hash` (String, not null)
   - `age` (Integer, nullable)
   - `gender` (String, nullable)
   - `created_at`, `updated_at` (DateTime UTC)

2. **`refresh_tokens`** (JWT session & logout revocation)
   - `id` (UUID string, PK)
   - `user_id` (FK -> `users.id`, indexed, cascade delete)
   - `token_jti` (String, unique, indexed)
   - `expires_at` (DateTime UTC)
   - `revoked` (Boolean, default False)
   - `created_at` (DateTime UTC)

3. **`consents`**
   - `id` (UUID string, PK)
   - `user_id` (FK -> `users.id`, indexed, cascade delete)
   - `consent_type` (String: `voice_monitoring`, `data_storage`, `research_screening`)
   - `granted` (Boolean, default True)
   - `version` (String, default `"1.0"`)
   - `granted_at` (DateTime UTC)

4. **`symptom_checkins`**
   - `id` (UUID string, PK)
   - `user_id` (FK -> `users.id`, indexed, cascade delete)
   - `answers` (JSON: `{noticed_voice_changes, unusual_breathing_difficulty, sudden_speech_difficulty, facial_drooping, severe_breathlessness_at_rest, notes}`)
   - `emergency_flag` (Boolean, default False)
   - `created_at` (DateTime UTC)

5. **`recordings`**
   - `id` (UUID string, PK)
   - `user_id` (FK -> `users.id`, indexed, cascade delete)
   - `file_path` (String, not null)
   - `original_filename` (String)
   - `file_format` (String: `wav`, `webm`, etc.)
   - `task_type` (String: `sustained_vowel`, `counting`, `reading`, `conversational`)
   - `duration` (Float, seconds)
   - `status` (String: `uploaded`, `quality_passed`, `quality_failed`, `analyzed`)
   - `quality_passed` (Boolean, nullable)
   - `quality_metrics` (JSON: `{snr_db, clipping_ratio, speech_ratio, duration, issues}`)
   - `baseline_eligible` (Boolean, default True)
   - `created_at` (DateTime UTC)

6. **`voice_features`**
   - `id` (UUID string, PK)
   - `recording_id` (FK -> `recordings.id`, indexed, cascade delete)
   - `feature_name` (String, indexed)
   - `feature_value` (Float)
   - `unit` (String, nullable)
   - `created_at` (DateTime UTC)

7. **`baselines`**
   - `id` (UUID string, PK)
   - `user_id` (FK -> `users.id`, indexed, cascade delete)
   - `feature_name` (String, indexed)
   - `median` (Float, not null)
   - `mad` (Float, not null)
   - `scale_floor` (Float, not null)
   - `recordings_used` (Integer, default 5)
   - `status` (String: `established`)
   - `updated_at` (DateTime UTC)

8. **`analyses`**
   - `id` (UUID string, PK)
   - `recording_id` (FK -> `recordings.id`, indexed, cascade delete)
   - `user_id` (FK -> `users.id`, indexed, cascade delete)
   - `status` (String: `processing`, `completed`, `failed`)
   - `model_version` (String)
   - `score` (Float, nullable — pattern score placeholder/model output, not clinical probability)
   - `severity_estimate` (Float, nullable — UPDRS estimate only when compatible)
   - `ml_results` (JSON)
   - `baseline_comparison` (JSON)
   - `triage_level` (String: `green`, `amber`, `red`, `emergency`)
   - `triage_payload` (JSON)
   - `explanation` (JSON)
   - `error_message` (String, nullable)
   - `created_at`, `completed_at` (DateTime UTC)

9. **`alerts`**
   - `id` (UUID string, PK)
   - `user_id` (FK -> `users.id`, indexed, cascade delete)
   - `analysis_id` (FK -> `analyses.id`, nullable, cascade delete)
   - `level` (String: `amber`, `red`, `emergency`)
   - `title` (String)
   - `message` (String)
   - `acknowledged` (Boolean, default False)
   - `created_at` (DateTime UTC)

10. **`reports`**
    - `id` (UUID string, PK)
    - `user_id` (FK -> `users.id`, indexed, cascade delete)
    - `analysis_id` (FK -> `analyses.id`, indexed, cascade delete)
    - `title` (String)
    - `summary` (JSON)
    - `file_path` (String, nullable — generated PDF path)
    - `created_at` (DateTime UTC)

11. **`model_versions`**
    - `id` (UUID string, PK)
    - `model_name` (String)
    - `version` (String)
    - `dataset_source` (String)
    - `metrics` (JSON)
    - `is_active` (Boolean, default True)
    - `created_at` (DateTime UTC)
