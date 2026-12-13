# VITALVOICE AI — API Documentation (Base URL: `/api/v1`)

All protected endpoints require header:
`Authorization: Bearer <access_token>`

Interactive OpenAPI / Swagger UI is served at `GET /docs` and `GET /openapi.json`.

---

## A. Authentication (`/api/v1/auth`)

| Method | Endpoint | Purpose | Auth |
|---|---|---|---|
| `POST` | `/auth/register` | Register a new user | Public |
| `POST` | `/auth/login` | Authenticate & receive access + refresh tokens | Public |
| `POST` | `/auth/refresh` | Exchange valid refresh token for new tokens | Public |
| `GET` | `/auth/me` | Get currently authenticated user | Bearer |
| `POST` | `/auth/logout` | Revoke refresh token / log out | Bearer |

### `POST /api/v1/auth/register`
Request:
```json
{
  "name": "Demo User",
  "email": "user@example.com",
  "password": "use-a-secure-password",
  "age": 21,
  "gender": "prefer_not_to_say"
}
```
Response (`201 Created`):
```json
{
  "success": true,
  "message": "Account created successfully",
  "user": {
    "id": "uuid-string",
    "name": "Demo User",
    "email": "user@example.com",
    "age": 21,
    "gender": "prefer_not_to_say"
  },
  "access_token": "...",
  "refresh_token": "...",
  "token_type": "bearer"
}
```

---

## B. User Profile, Consent & Symptom Check-ins (`/api/v1/users`)

| Method | Endpoint | Purpose |
|---|---|---|
| `GET` | `/users/profile` | Get user profile + consent summary |
| `PUT` | `/users/profile` | Update name, age, gender |
| `POST` | `/users/consent` | Record explicit consent (`voice_monitoring`, `data_storage`, `research_screening`) |
| `GET` | `/users/consent` | Check consent status |
| `POST` | `/users/symptoms` | Submit symptom check-in (evaluates independent emergency override) |
| `GET` | `/users/symptoms` | Get symptom check-in history |

Emergency symptom flags evaluated independently of ML:
- `sudden_speech_difficulty` (sudden slurred speech)
- `facial_drooping`
- `severe_breathlessness_at_rest`

---

## C. Recordings (`/api/v1/recordings`)

| Method | Endpoint | Purpose |
|---|---|---|
| `POST` | `/recordings/upload` | Upload voice recording (`multipart/form-data`: `audio`, `task_type`, optional `duration`) |
| `GET` | `/recordings` | List current user's recordings |
| `GET` | `/recordings/{recording_id}` | Get recording metadata & quality status |
| `DELETE` | `/recordings/{recording_id}` | Delete recording file from storage and DB |
| `POST` | `/recordings/{recording_id}/quality-check` | Run/re-run audio quality validation |

Supported `task_type` values: `sustained_vowel`, `counting`, `reading`, `conversational`.
Supported formats: `.wav`, `.webm`, `.ogg`, `.mp3`, `.m4a`.

---

## D. Analysis (`/api/v1/analysis`)

| Method | Endpoint | Purpose |
|---|---|---|
| `POST` | `/analysis/{recording_id}/run` | Run pipeline (supports `?async_mode=true` for background execution or synchronous default) |
| `GET` | `/analysis/{analysis_id}` | Get full analysis result |
| `GET` | `/analysis/{analysis_id}/features` | Get extracted acoustic features |
| `GET` | `/analysis/{analysis_id}/explanation` | Get structured plain-language explanation & limitations |
| `GET` | `/analysis/{analysis_id}/status` | Poll processing status (`processing`, `completed`, `failed`) |

---

## E. Personal Baseline (`/api/v1/baseline`)

| Method | Endpoint | Purpose |
|---|---|---|
| `GET` | `/baseline` | Get user's baseline status (`pending` / `established`), recordings used, and feature stats |
| `POST` | `/baseline/create` | Create baseline from eligible quality-passing recordings (requires up to 5; defaults to min 5 unless `allow_partial=true` or standard 5) |
| `GET` | `/baseline/progress` | Get baseline progress & historical deviation timeline |
| `POST` | `/baseline/recalculate` | Recalculate median & MAD excluding flagged recordings |
| `GET` | `/baseline/features` | Get feature-wise baseline (`median`, `mad`, `scale_floor`, `sample_count`) |

---

## F. Dashboard & Reports (`/api/v1/dashboard`, `/api/v1/reports`)

| Method | Endpoint | Purpose |
|---|---|---|
| `GET` | `/dashboard/overview` | User summary, total recordings, baseline status, latest analysis, trends, active alerts |
| `GET` | `/dashboard/trends` | Time-series acoustic feature trends |
| `GET` | `/dashboard/alerts` | Previous alerts (with severity & acknowledgement) |
| `GET` | `/dashboard/recent-activity` | Recent recordings & analyses |
| `GET` | `/reports` | List generated health reports |
| `GET` | `/reports/{report_id}` | Get detailed report payload |
| `GET` | `/reports/{report_id}/pdf` | Download report as `application/pdf` |
