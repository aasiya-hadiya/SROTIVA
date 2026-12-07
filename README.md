# SROTIVA — AI-Powered Healthcare Supply Intelligence Platform

**Tagline:** *Keeping Essential Medicines in Motion.*

SROTIVA is an enterprise healthcare supply-chain intelligence platform built for the hackathon challenge:
**"The Last-Mile Healthcare Crisis: Preventing Essential Medicine Stockouts Before They Happen."**

> **Simulation Notice:** All facilities, medicine batches, consumption histories, transfers, and procurement orders in this demonstration dataset are **simulated** (`is_simulated = true`). No real patient data or real-world physical medicine transfers occur. Cost calculations use a consistent currency (`INR`).

---

## Core Capabilities

1. **Predictive Stockout Intelligence** — Deterministic average daily consumption (ADC), demand trend detection, days-of-stock remaining, estimated stockout dates, and lead-time-aware risk tiers.
2. **Medicine Expiry Intelligence** — Batch-level expiry tracking, First-Expired-First-Out (FEFO) consumption simulation, projected wastage quantities/values, and mitigation actions.
3. **Smart Resource Redistribution** — Surplus-to-shortfall matching constrained by donor safety stock, shelf life, cold-chain compatibility, and transit time, governed by a strict multi-stage simulated workflow (`PROPOSED` -> `APPROVED` [reserves stock] -> `DISPATCHED` -> `RECEIVED`) with full audit logging.
4. **Intelligent Procurement Planning** — Reorder points (ROP), statistical safety stock, recommended order quantities factoring in pending POs and approved inbound transfers, and supplier lead-time timelines.
5. **AI Decision Intelligence** — Google Gemini API integration on the backend explaining verified platform calculations (with graceful deterministic fallback when Gemini is unavailable).

---

## Architecture & Persistence

- **Frontend:** React + TypeScript + Tailwind CSS + Recharts (`frontend/`)
- **Backend:** Python + FastAPI + SQLAlchemy 2.0 + Pandas/NumPy + Google GenAI SDK (`backend/`)
- **Persistence:** Database-independent SQLAlchemy repository layer via `DATABASE_URL`.
  - **Local testing:** SQLite (`sqlite:///./srotiva_local.db`)
  - **Cloud Run production (`asia-south1`, Mumbai):** External persistent PostgreSQL (e.g., managed Postgres such as Supabase/Neon free tier or Cloud SQL) — Cloud Run local filesystem is never used for production persistence.
- **Security:** All API keys (`GEMINI_API_KEY`, `DATABASE_URL`) remain strictly on the backend via environment variables / Secret Manager.

---

## Local Development Setup

### Backend
```bash
cd backend
python -m venv .venv
# Windows PowerShell: .\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
uvicorn app.main:app --reload --port 8000
```

Health endpoints:
- `GET http://localhost:8000/api/v1/health`
- `GET http://localhost:8000/api/v1/health/db`

### Run Backend Tests
```bash
cd backend
pytest
```

### Frontend
```bash
cd frontend
npm install
npm run dev
npm run build
npm test
```

---

## Cloud Run Deployment (`asia-south1` / Mumbai)

The unified [Dockerfile](./Dockerfile) builds `frontend/dist` and serves both the React SPA and `/api/v1/*` from FastAPI on `0.0.0.0:${PORT:-8080}`.

1. **Provision a Persistent External PostgreSQL Database (No Local SQLite in Production):**
   - Recommended free-tier option: **Supabase PostgreSQL (`ap-south-1`, Mumbai)** or **Neon Serverless PostgreSQL** (`postgresql://...?sslmode=require`; `database.py` automatically normalizes `postgres://`/`postgresql://` to `postgresql+psycopg://`).
   - Alternative GCP-native option: **Cloud SQL for PostgreSQL** (incurs monthly instance charges).
2. **Store Secrets in Google Secret Manager:**
   - `srotiva-database-url`: PostgreSQL connection string (`DATABASE_URL`).
   - `srotiva-gemini-api-key`: Optional Google Gemini API key (`GEMINI_API_KEY`; deterministic fallback works if omitted or unavailable).
3. **Deploy to Cloud Run (`asia-south1`):**
   ```bash
   gcloud run deploy srotiva \
     --source . \
     --region asia-south1 \
     --platform managed \
     --allow-unauthenticated \
     --set-env-vars "APP_ENV=production,CLOUD_RUN_REGION=asia-south1,CURRENCY=INR,GEMINI_MODEL=gemini-2.5-flash" \
     --set-secrets "DATABASE_URL=srotiva-database-url:latest,GEMINI_API_KEY=srotiva-gemini-api-key:latest"
   ```
