# TalentFlow OS

**TalentFlow OS** is an end-to-end B2B SaaS AI Employee Lifecycle Platform built around a single unified **Employee & Access Graph** (`Candidate` → `Employee` → `AssetAndAccess`).

It is structured as a modular monorepo engineered for conflict-free, multi-developer collaboration via isolated backend and frontend module directories.

---

## Architecture & Module Ownership

| Module | Feature Branch | Owner | Backend Package | Frontend Module | AI / ML Stack |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **M1: AI Talent Shortlisting & ATS** | `feat/m1-shortlisting` | Developer A | `backend/app/modules/m1_shortlisting` | `frontend/src/modules/m1_shortlisting` | `pypdf`, `all-MiniLM-L6-v2` (384-dim), Cosine Similarity + Skill-Gap JSON |
| **M2: Smart Interview-to-Offer** | `feat/m2-interviews` | Developer A | `backend/app/modules/m2_interviews` | `frontend/src/modules/m2_interviews` | Panel Rubric Consensus NLP + 1-Click Offer → Employee Transition |
| **M3: AI New-Hire Readiness & Onboarding** | `feat/m3-onboarding` | Developer B | `backend/app/modules/m3_onboarding` | `frontend/src/modules/m3_onboarding` | `XGBoost` + `SHAP` Day-1 Delay Predictor + `scikit-learn` KNN Kit Recommender |
| **M4: Policy & Document Copilot** | `feat/m4-copilot` | Developer B | `backend/app/modules/m4_copilot` | `frontend/src/modules/m4_copilot` | Hybrid `rank-bm25` + `pgvector` RAG + `LangGraph` Letter Generator |
| **M5: Governance & Zero-Leakage Offboarding** | `feat/m5-offboarding` | Joint Integration | `backend/app/modules/m5_offboarding` | `frontend/src/modules/m5_offboarding` | Reverse-Provisioning Checklist + Continuity/Security Exit Risk Scorer |

---

## Tech Stack

- **Frontend:** Next.js 15 (App Router, TypeScript), Tailwind CSS, Lucide Icons, Recharts
- **Backend:** Python 3.12, FastAPI (async), SQLAlchemy 2.0 (async), `asyncpg`, `pgvector`, Pydantic v2
- **Database & Queue:** PostgreSQL 16 (`pgvector/pgvector:pg16`), Redis 7 (`redis:7-alpine`)
- **AI / ML:** `sentence-transformers` (`all-MiniLM-L6-v2`), `xgboost`, `shap`, `scikit-learn`, `rank-bm25`, `langgraph`, `pypdf`

---

## Quickstart

### 1. Start Infrastructure (PostgreSQL + pgvector & Redis)
```bash
docker compose up -d
```

### 2. Start the Backend (FastAPI)
```bash
cd backend
python -m venv .venv
# Windows PowerShell:
.venv\Scripts\Activate.ps1
# macOS/Linux:
# source .venv/bin/activate

pip install -r requirements.txt
uvicorn app.main:app --reload --port 8000
```
- API Docs: http://localhost:8000/docs
- Health Check: http://localhost:8000/health

### 3. Start the Frontend (Next.js 15)
```bash
cd frontend
npm install
npm run dev
```
- Web App: http://localhost:3000

### 4. Seed Demo Data
Click **"Seed Demo Data"** in the top header of the UI, or invoke the endpoint directly:
```bash
curl -X POST http://localhost:8000/api/seed
```

---

## Collaboration Workflow

1. Pull the latest `main` branch before starting a module feature branch.
2. Check out your assigned branch (`feat/m1-shortlisting`, `feat/m2-interviews`, `feat/m3-onboarding`, `feat/m4-copilot`, or `feat/m5-offboarding`).
3. Keep all module-specific schemas, services, AI engines, routers, and React views inside your `mX_*` directories per [`.antigravity/rules.md`](.antigravity/rules.md).
4. Query and update the unified SQLAlchemy models in `backend/app/core/models.py`.
