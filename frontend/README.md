# VITALVOICE AI - Frontend (React + Vite)

Drop this folder into the repo as `frontend/` (branch `feature/frontend`).

    cd frontend && npm install && cp .env.example .env && npm run dev     # http://localhost:5173

Backend: `cd backend && python -m app.seed && uvicorn app.main:app --reload --port 8000`
Demo login: demo@vitalvoice.ai / DemoUser123!  (button on the login screen)

No backend? Set `VITE_USE_MOCK=true` in `.env` for synthetic demo data (same response shapes).

## Flow
Login/Register -> Consent (POST /users/consent) -> Dashboard -> Record (symptom check POST /users/symptoms,
upload, POST /analysis/{id}/run) -> Results (+PDF via /reports) -> History.

## Notes
- All backend calls live in `src/services/api.js` (token refresh on 401 included).
- Audio is converted to 16 kHz mono WAV in the browser (src/utils/wav.js) because the backend only decodes WAV without extra libs. Task type = `sustained_vowel` (matches feature_schema.json).
- Styling is plain CSS (README says Tailwind: add it later if the team wants).
- TODO: baseline page, reports list page, react-router, profile page.
