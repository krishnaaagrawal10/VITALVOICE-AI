# VITALVOICE AI

AI-powered voice health-monitoring platform (screening and monitoring aid — **not** a clinical diagnostic system).

> **Important Positioning & Safety Note**: VITALVOICE AI is a research prototype for accessible voice-based health monitoring. Any population-level pattern scores or regression estimates are research outputs, not validated clinical diagnoses or risk probabilities. Emergency symptoms (e.g., sudden slurred speech, facial drooping, severe breathlessness at rest) are handled independently of ML outputs via deterministic emergency overrides.

## Repository Structure

```text
VITALVOICE-AI/
├── backend/              # Member 1 (Ronak Kumar Jain) — FastAPI, Auth, PostgreSQL, Integration
│   ├── app/
│   │   ├── main.py
│   │   ├── config.py
│   │   ├── routes/       # auth, users, recordings, analysis, baseline, dashboard, reports
│   │   ├── services/     # audio, features, quality, model, baseline, triage, explanation adapters
│   │   ├── models/       # SQLAlchemy ORM models
│   │   ├── schemas/      # Pydantic request/response contracts
│   │   ├── ml_models/    # Exported artifacts from Member 2
│   │   └── database/     # connection.py, crud.py
│   ├── alembic/          # Database migrations
│   ├── tests/            # Pytest suite covering all APIs & integration contracts
│   ├── requirements.txt
│   └── Dockerfile
├── frontend/             # Member 3 (Krishna Agrawal) — React + Vite + Tailwind CSS
├── ml/                   # Member 2 (Aryan Ahirwar) — UCI 174 & 189 EDA, training, evaluation
│   ├── datasets/
│   ├── notebooks/
│   ├── preprocessing/
│   ├── feature_extraction/
│   ├── training/
│   ├── evaluation/
│   └── saved_models/
├── docs/                 # Shared team contracts
│   ├── architecture.md
│   ├── api_documentation.md
│   ├── database_schema.md
│   └── team_integration_guide.md
├── docker-compose.yml
├── .env.example
└── README.md
```

## Team Allocation & Integration Contracts

| Member | Role | Branch | Integration Point |
|---|---|---|---|
| **Member 1 — Ronak Kumar Jain** | Team Lead; Backend & Integration | `feature/backend` | FastAPI (`/api/v1`), JWT Auth, PostgreSQL, Docker, Service Contracts |
| **Member 2 — Aryan Ahirwar** | AI/ML Development | `feature/ml` | Exports models + `feature_schema.json` into `ml/saved_models/` & `backend/app/ml_models/` |
| **Member 3 — Krishna Agrawal** | Frontend Development | `feature/frontend` | React + Vite in `frontend/`, consumes `http://localhost:8000/api/v1` |
| **Member 4 — Adityaraj Gupta** | Audio, Baseline & UX | `feature/audio-processing` | Implements audio/feature/baseline/triage logic behind `backend/app/services/*` |

## Quick Start (Backend)

### 1. Local Python Virtual Environment (SQLite dev mode or local PostgreSQL)

```bash
cd backend
python -m venv .venv
# Windows: .venv\Scripts\activate
# Linux/macOS: source .venv/bin/activate
pip install -r requirements.txt
uvicorn app.main:app --reload --port 8000
```

Interactive Swagger docs: `http://localhost:8000/docs`  
API Base URL: `http://localhost:8000/api/v1`

### 2. Docker Compose (FastAPI + PostgreSQL)

```bash
cp .env.example .env
docker compose up --build
```

### 3. Seed Demo Data & Run Tests

```bash
cd backend
python -m app.seed
pytest -v
```

## GitHub Branching Workflow

- `main`: Tested, demo-ready releases only
- `develop`: Integration branch
- `feature/backend`, `feature/ml`, `feature/frontend`, `feature/audio-processing`: Active development branches -> PR into `develop`
