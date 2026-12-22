# TransformerGuard AI

**AI-powered predictive maintenance platform for distribution transformers using Machine Learning, remote Parquet dataset integration, and real-time risk analytics.**

> *"Predict Failures. Prevent Outages. Power Reliability."*

---

## Project Overview

**TransformerGuard AI** is a full-stack utility asset intelligence platform built by **Team NEXORA** for **Odisha Energy Innovation Hackathon 2027 (Problem Statement 4: Predictive Maintenance of Distribution Transformers)**. It enables electricity distribution (DISCOM) engineers to monitor transformer fleet health, analyze loading and breakdown histories, train and evaluate Machine Learning models, inspect per-transformer risk explanations, manage alerts, and schedule preventive maintenance.

### Problem Statement

Unexpected distribution transformer failures disrupt power supply for households, commercial feeders, and industrial zones. Traditional reactive maintenance relies on manual inspection logs and post-breakdown repairs, making it difficult for DISCOM teams to identify which transformers are deteriorating before an outage occurs.

### Proposed Solution

TransformerGuard AI unifies asset telemetry, historical breakdown records, maintenance logs, and scikit-learn predictive modeling into an interactive web platform:
- Scores failure risk (`0–100`) and classifies assets into **High (70–100)**, **Medium (40–69)**, and **Low (0–39)** risk tiers.
- Explains **why** each individual transformer is flagged using perturbation-based feature attribution.
- Connects to remote HTTPS Parquet datasets via backend-only manifest configuration without exposing storage URLs or credentials to the browser.
- Provides complete alert lifecycle tracking, technician maintenance scheduling, and CSV/PDF reporting.

---

## Main Features

- **Real Account Authentication & User Profile:**
  - Email & password registration (`bcrypt` hashing + password strength validation).
  - JWT + `HttpOnly` cookie sign-in with **Remember Me** persistence and sliding-window login rate limiting.
  - **Forgot Password / Reset Password** via configured SMTP settings (honestly reports when SMTP is not configured).
  - Dedicated **User Profile** page to update account details and change passwords.
- **Executive Dashboard:** 6 dynamic KPI cards, 6 interactive Recharts visualizations, active alerts feed, maintenance activity, and quick actions.
- **Transformer Management:** Searchable, filterable, sortable, paginated asset registry with Add/Edit/Delete modals, detailed profiles, and sanitized CSV export.
- **Remote Parquet Dataset Integration:** Preserves `requests` + `fsspec("https")` + `pyarrow.parquet` `read(part="", columns=None)` for `/train/` and `/test/` partitions, schema inspection, statistics, 20-row preview, and local CSV upload.
- **AI Failure Prediction & Explainable AI:** Random Forest (primary) + Gradient Boosting (comparison) + Rule Baseline, April–May 2026 time-aware validation split, and individual *"Why Is This Transformer At Risk?"* explanations.
- **Alert Management & Preventive Maintenance:** Non-duplicate alert generation, Acknowledge/Resolve workflows, maintenance table & calendar views, technician assignment, and overdue tracking.
- **Analytics & Reports:** District/risk-filtered analytics with CSV, PDF (ReportLab), and print-ready exports.

---

## Application Screenshots

> Add screenshots of your running instance under `docs/screenshots/` before publishing if desired:
> - `Login & Registration` — Split-screen SaaS authentication with smart grid telemetry illustration.
> - `Executive Dashboard` — Dynamic KPIs, Risk Distribution, Fleet Loading Trend, District Risk, and Maintenance Status.
> - `AI Prediction & Explainable AI` — Ranked transformer risk table and per-asset feature contribution chart.
> - `Preventive Maintenance` — Table & Calendar views with technician assignment.

---

## Technology Stack

| Layer | Technologies |
| :--- | :--- |
| **Frontend** | React 18, TypeScript, Vite, Tailwind CSS, Recharts, Lucide React, React Router |
| **Backend** | Python 3.11+, FastAPI, Uvicorn, SQLAlchemy, Pydantic, bcrypt |
| **Database** | SQLite (with relational foreign keys & WAL mode) |
| **ML & Data** | scikit-learn, Pandas, NumPy, Joblib, PyArrow, fsspec, Requests, ReportLab |

---

## Architecture

```text
Browser (React + TypeScript + Tailwind + Recharts)
        │  HTTPS / Vite Proxy (/api/*) + HttpOnly Cookie / Bearer JWT
        ▼
FastAPI REST API (backend/main.py)
  ├── Auth & Profile (bcrypt, HS256 JWT, rate limiter, SMTP reset)
  ├── Asset, Alert & Maintenance Services ──▶ SQLite (SQLAlchemy ORM)
  ├── Remote Parquet Loader (dataset_loader.py) ──▶ fsspec HTTPS + PyArrow
  └── ML Pipeline (data_preprocessing.py, model_training.py, prediction.py) ──▶ Joblib
```

---

## Project Folder Structure

```text
TransformerGuard-AI/
├── backend/
│   ├── main.py                  # FastAPI entrypoint & REST endpoints
│   ├── config.py                # Environment settings & risk thresholds
│   ├── database.py              # SQLAlchemy engine & SQLite initialization
│   ├── models.py                # Relational SQLite tables
│   ├── schemas.py               # Pydantic request/response schemas
│   ├── auth.py                  # bcrypt, JWT, rate limiting & SMTP reset
│   ├── seed_data.py             # 329 synthetic Odisha demo transformers
│   ├── dataset_loader.py        # Remote HTTPS Parquet manifest loader
│   ├── data_preprocessing.py    # Schema-agnostic preprocessing pipeline
│   ├── model_training.py        # Random Forest / GB training & evaluation
│   ├── prediction.py            # Scoring & perturbation Explainable AI
│   ├── alert_service.py         # Alert generation & lifecycle helpers
│   ├── maintenance_service.py   # Maintenance scheduling helpers
│   ├── report_service.py        # Sanitized CSV & PDF export utilities
│   ├── requirements.txt
│   ├── .env.example
│   └── tests/test_api.py        # Automated backend pytest suite
├── frontend/
│   ├── src/
│   │   ├── components/          # UI primitives, AuthShell, RiskGauge, ExplainableAI
│   │   ├── layouts/             # Collapsible sidebar & topbar layout
│   │   ├── pages/               # Login, Register, Forgot/Reset Password, Dashboard, etc.
│   │   ├── hooks/               # Auth & Toast contexts
│   │   ├── services/            # Typed API client
│   │   └── types/               # TypeScript interfaces
│   └── package.json
├── .env.example
├── .gitignore
├── CONTRIBUTING.md
├── LICENSE
└── README.md
```

---

## Installation & Execution Instructions

### 1. Clone the Repository

```bash
git clone https://github.com/<your-username>/TransformerGuard-AI.git
cd TransformerGuard-AI
```

### 2. Backend Setup & Execution

```powershell
cd backend
python -m pip install -r requirements.txt
Copy-Item .env.example .env
python -m uvicorn main:app --reload --port 8000
```

- **Backend API:** `http://localhost:8000`
- **Swagger API Docs:** `http://localhost:8000/docs`

### 3. Frontend Setup & Execution

Open a second terminal:

```powershell
cd frontend
npm install
npm run dev
```

- **Web App:** `http://localhost:5173`

---

## Environment Configuration

Configure `backend/.env` (never commit `.env` to Git):

```env
MANIFEST_URL=
MANIFEST_AUTH_TOKEN=
SECRET_KEY=replace-with-a-strong-random-secret-key
ACCESS_TOKEN_EXPIRE_MINUTES=480
REMEMBER_ME_EXPIRE_MINUTES=43200
FRONTEND_URL=http://localhost:5173
SMTP_HOST=
SMTP_PORT=587
SMTP_USERNAME=
SMTP_PASSWORD=
SMTP_FROM_EMAIL=
SMTP_USE_TLS=true
DATABASE_URL=sqlite:///./data/transformerguard.db
CORS_ORIGINS=http://localhost:5173,http://127.0.0.1:5173
```

---

## Database Setup

- The SQLite database (`backend/data/transformerguard.db`) is created automatically on backend startup via SQLAlchemy (`init_db()`).
- On first run, `seed_data.py` populates **329 clearly labelled synthetic demonstration transformers** (`TFR-001` – `TFR-329`), technicians, loading histories, breakdowns, alerts, and maintenance records so every module works immediately out of the box.

---

## Remote Parquet Dataset Configuration

1. Set `MANIFEST_URL` (and optional `MANIFEST_AUTH_TOKEN`) in `backend/.env`.
2. The manifest JSON must return `{"files": [{"path": "/train/...", "url": "https://..."}, ...]}`.
3. Open **Dataset Management** in the UI and click **Connect Dataset** to load `/train/` and `/test/` partitions via `fsspec("https")` and `pyarrow.parquet`.
4. If `MANIFEST_URL` is empty, the system honestly reports that remote data is unconfigured and allows running with clearly marked synthetic demonstration data.

---

## Machine Learning Workflow

1. **Inspect Schema (`data_preprocessing.py`):** Dynamically detects numeric, categorical, datetime, ID, and binary failure target columns without assuming fixed names. Rejects datasets lacking valid failure labels rather than fabricating them.
2. **Time-Aware Split (`model_training.py`):** Prefers **Training before April 2026** and **Validation April–May 2026** when matching timestamps and both classes exist.
3. **Train & Evaluate:** Trains Random Forest (primary) and Gradient Boosting (comparison) alongside a rule baseline; computes Precision, Recall, F1, ROC-AUC, Confusion Matrix, and Precision@K / Recall@K.
4. **Predict & Explain (`prediction.py`):** Persists Joblib artifacts, scores assets (`failure_probability * 100`), ranks transformers, and computes per-prediction perturbation explanations.

---

## API Documentation

| Group | Endpoints |
| :--- | :--- |
| **Auth & Profile** | `POST /api/auth/register`, `POST /api/auth/login`, `POST /api/auth/logout`, `GET /api/auth/me`, `PUT /api/auth/profile`, `POST /api/auth/change-password`, `POST /api/auth/forgot-password`, `POST /api/auth/reset-password` |
| **Dashboard** | `GET /api/dashboard/summary`, `GET /api/dashboard/charts` |
| **Transformers** | `GET /api/transformers`, `GET /api/transformers/{id}`, `POST /api/transformers`, `PUT /api/transformers/{id}`, `DELETE /api/transformers/{id}` |
| **Datasets** | `GET /api/dataset/status`, `POST /api/dataset/connect`, `POST /api/dataset/load/train`, `POST /api/dataset/load/test`, `GET /api/dataset/schema`, `GET /api/dataset/statistics`, `GET /api/dataset/preview`, `POST /api/dataset/upload` |
| **ML & Predictions** | `POST /api/model/train`, `GET /api/model/status`, `GET /api/model/metrics`, `POST /api/model/predict`, `GET /api/model/rankings` |
| **Alerts & Maint.** | `GET /api/alerts`, `POST /api/alerts/generate`, `PUT /api/alerts/{id}/acknowledge`, `PUT /api/alerts/{id}/resolve`, `GET /api/maintenance`, `POST /api/maintenance`, `PUT /api/maintenance/{id}`, `GET /api/maintenance/calendar` |
| **Reports** | `GET /api/reports/summary`, `GET /api/reports/export?format=csv\|pdf` |

---

## Creating an Account

1. Start both backend and frontend servers.
2. Open `http://localhost:5173/register` (or click **Create an account** on the Sign In page).
3. Enter your **Full Name**, **Email**, **Department**, and a strong **Password** (minimum 8 characters, uppercase, lowercase, and a number).
4. Submit to register in SQLite, then sign in on `/login`.

---

## Future Enhancements

- Live SCADA / Smart Meter MQTT ingestion pipeline.
- Multi-tenant DISCOM circle/division RBAC permissions.
- Automated scheduled retraining & drift monitoring.

---

## License

Licensed under the [MIT License](LICENSE).
