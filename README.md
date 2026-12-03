# TriageFlow — Pre-Dispatch Order Risk & Courier Triage Engine

> Pre-dispatch late-delivery risk scoring, plain-English SHAP driver explanations, and INR (`₹`) courier triage engine built for warehouse operators and fulfillment leaders.

[![Python](https://img.shields.io/badge/Python-3.11%2B-blue)](https://www.python.org/downloads/)
[![FastAPI](https://img.shields.io/badge/FastAPI-0.110%2B-009688)](https://fastapi.tiangolo.com/)
[![LightGBM](https://img.shields.io/badge/LightGBM-4.3%2B-2e7d32)](https://lightgbm.readthedocs.io/)
[![React](https://img.shields.io/badge/React-19%20%2B%20Vite-149eca)](https://react.dev/)
[![Docker](https://img.shields.io/badge/Docker-Compose-2496ed)](docker/docker-compose.yml)
[![CI](https://github.com/githubmofo/TriageFlow/actions/workflows/ci.yml/badge.svg)](.github/workflows/ci.yml)

---

## 1. Project Overview

**TriageFlow** helps e-commerce and fulfillment teams catch likely carrier delays **before parcels leave the warehouse**. At order creation, it predicts late-delivery probability with a calibrated `LightGBM` model, translates `SHAP` drivers into plain-English risk reasons, and recommends only cost-justified actions in Indian Rupees (`₹`) — upgrading to express air (`₹120`) or sending a proactive customer ETA update (`₹5`) instead of absorbing `₹450` Return-to-Origin (RTO) losses or wasted blanket upgrades.

**What this project includes end to end:**
- **Leakage-Free ML Pipeline:** Chronological `70/15/15` training on `96,470` Olist orders with strict pre-dispatch validation, `23` engineered features, Platt probability calibration, and `shap.TreeExplainer` reason tags.
- **FastAPI Microservice (`11` Endpoints):** Single-order and batch CSV scoring, SQLite/PostgreSQL persistence with automatic migrations, hourly `APScheduler` alerts, sliding-window rate limiting, and privacy-first Day-1 conversion telemetry.
- **Dual-Parity Ops Cockpit (`React 19` + `Streamlit`):** Plain-English **Business View** and diagnostic **Technical View** across 4 core operations screens plus **Privacy Policy**, **Terms of Service**, **Custom 404**, and **Cookie Consent** controls.
- **Containerized Production Edge:** `Docker Compose` (`triageflow-api` + `triageflow-ui`) with Nginx `gzip`, `1y` immutable asset caching, OWASP security headers, proxy HTTPS redirect, `sitemap.xml`, `robots.txt`, and compressed WebP social previews.

| Evaluation Metric | Validation (`Apr–Jun 2018`, `5.34%` Base Rate) | Holdout Test (`Jun–Aug 2018`, `6.61%` Base Rate) |
| :--- | :---: | :---: |
| **Calibrated LightGBM PR-AUC** | **`0.1789`** (`3.35x` lift over base rate) | `0.0834` (`1.26x` over base rate) |
| **Logistic Regression Baseline PR-AUC** | `0.1642` | `0.1030` |
| **Brier Score (Platt Calibration Impact)** | **`0.0473`** (improved from `0.1187` raw) | **`0.0665`** (vs `0.3366` Logistic baseline) |
| **Recall @ Top 10% Review Capacity** | **`36.87%`** (`3.69x` inspection lift) | `14.11%` (`1.41x` inspection lift) |
| **Cost-Optimal Net Savings (`LightGBM` vs `Logistic`)** | **`+₹24,750.00`** (`2.368x` ROI) vs `-₹1,05,250.00` | **`-₹1,287.50`** vs `-₹2,13,892.50` |

---

## 2. Key Features

### Data & ML Engine
- **Relational Order-Grain Ingestion (`src/data/build_dataset.py`):** Merges 6 Olist relational CSVs (`96,470` delivered orders, `8.11%` overall late rate) using median geolocation centroids and vectorized great-circle Haversine distance (`haversine_km`).
- **Leakage-Free Feature Pipeline (`src/features/pipeline.py`):** Custom scikit-learn `OrderRiskFeaturePipeline` computing `23` strictly pre-dispatch features (SLA velocity `km_per_sla_day`, volumetric & chargeable weight at divisor `5000.0`, seasonality, and Bayesian-smoothed `m = 10.0` seller/route/category late rates fitted solely on train).
- **Calibrated Gradient Boosting (`src/models/train.py`, `src/models/evaluate.py`):** Chronological `70% / 15% / 15%` split (`67,529` / `14,470` / `14,471`) with early-stopped `LightGBM` and validation Platt calibration (`LogisticRegression`).

### Business Explainability & Cost Engine
- **SHAP Reason Attribution (`src/explain/business_mapper.py`):** Runs `shap.TreeExplainer` on the uncalibrated tree ensemble and maps positive drivers into deduplicated plain-English warehouse badges.
- **INR-Rational Decision Rules (`OrderRiskExplainer`):** Selects `UPGRADE_COURIER` (`₹120` cost, `65%` mitigation), `PRIORITY_DISPATCH_AND_NUDGE`, `PROACTIVE_ETA_NUDGE` (`₹5` cost, `20%` mitigation), or `AUTO_DISPATCH` (`₹0`) based on expected loss avoided vs. intervention cost.

### Backend Microservices, Security & Telemetry
- **FastAPI REST Service (`api/main.py`, `api/routers/`):** Exposes `11` typed Pydantic v2 endpoints (`/health` + `10` `/v1/*` routes) for single scoring, batch CSV auditing, 100-order demo resets, triage queues, intervention logging, scorecards, policy simulation, and Day-1 conversion telemetry.
- **Persistence & Auto-Migration (`src/core/database.py`, `api/scheduler.py`):** SQLAlchemy 2.0 ORM (`scored_orders` with `last_action_*` columns, `ops_actions` audit log, and `analytics_events`) backed by SQLite (with automatic `ALTER TABLE` startup migrations) or PostgreSQL, plus a 60-minute `APScheduler` webhook alert scan on unreviewed `HIGH`-risk orders.
- **API & Edge Hardening (`api/security.py`, `frontend/nginx.conf`):** Sliding-window per-IP `POST` rate limiting (`HTTP 429`), bot honeypot validation (`HTTP 422`), OWASP response headers (`CSP`, `X-Frame-Options`, `X-Content-Type-Options`, `Referrer-Policy`, `Strict-Transport-Security`), and proxy-aware `HTTP -> HTTPS` redirection.

### Dual-Parity Ops Interfaces: React Cockpit (`frontend/`) & Streamlit UI (`ui/`)
- **Live Order Delivery & Return Protection (`CommandCenterPage.tsx`, `ui/app.py`):** Sidebar defaults to plain-English **Business View** (with optional **Technical View** toggle for `PR-AUC`, `Brier Score`, raw `+SHAP`, and HTTP `422` leakage check), rolling INR (`₹`) tickers, always-active **🔄 Reset & Seed 100 Demo Orders**, `5–25%` Daily Ops Capacity Planner slider, **Today's Order Risk Breakdown**, and **System Reliability & Savings Proof**.
- **Live Order Triage & Intervention Tracking (`LiveTriagePage.tsx`, `ui/pages/1_Live_Order_Triage.py`):** 4-card top KPI strip, exact-outcome filter pills (`Priority Packed`, `Courier Upgraded`, `Customer Notified`, `No Intervention Needed`), plain-English reason pills (`Major Factor` vs `Contributing Factor`), 1-click intervention logging with color-coded outcome badges (`⚡ PRIORITY PACKED`, `🚀 COURIER UPGRADED`, `💬 CUSTOMER NOTIFIED`, `➖ NO INTERVENTION NEEDED`) and `"Executed: ... · by ..."` footers, batch CSV scanner, and `"Test Single Order"` with 1-click sample fill.
- **Seller & Route Delay Scorecards (`ScorecardsPage.tsx`, `ui/pages/2_Seller_Route_Scorecard.py`):** 4-card KPI strip including **Total Delay Exposure (₹)**, `"How to Use This Report"` callout, animated SVG `CorridorTrajectoryMap`, and Top 15 sellers enriched with modal `seller_state` plus `Needs SLA Review` (`>=25%`) vs `Monitor` status badges.
- **What-If Policy Simulator (`PolicySimulatorPage.tsx`, `ui/pages/3_What_If_Simulator.py`):** 4-card KPI strip, synchronized preset buttons (`Balanced Guard`, `Long-Haul Only`, `High-Value Protection`), **AI Smart Risk Targeting ROI** comparison anchored to `model_card.json`, and animated INR `WaterfallRoiChart` beside a plain-English financial takeaway (`Ctrl/Cmd+K` navigation in React).

### Launch Readiness: SEO, Legal, Speed & Day-1 Tracking
- **SEO & URL Routing (`router.ts`, `frontend/public/`):** History API routes (`/`, `/triage`, `/scorecards`, `/simulator`, `/privacy`, `/terms`, fallback `* -> /404`) with per-route document metadata, `sitemap.xml`, `robots.txt`, vector `favicon.svg` (`440 B`), and compressed `og-preview.webp` (`31 KB`).
- **Privacy, Terms & Consent (`PrivacyPolicyPage.tsx`, `TermsPage.tsx`, `CookieConsentBanner.tsx`):** Opt-in analytics gate blocking telemetry until accepted, accessible footer navigation, and custom `NotFoundPage` recovery.
- **Load Speed, Contrast & Mobile (`vite.config.ts`, `tokens.css`):** `React.lazy` + `Suspense` route code-splitting and vendor chunking (cutting the main bundle from `451.67 kB` to `252.95 kB` / `76.96 kB` gzip), Nginx `gzip` + `1y` `/assets/` caching, WCAG AA OKLCH contrast tokens, and mobile header controls/stacking forms.
- **Day-1 Funnel Analytics (`analytics.ts`, `telemetry.py`):** Records consented, zero-PII events (`page_view`, `demo_seeded`, `order_scored`, `manifest_audited`, `action_logged`, `simulation_run`, `not_found_hit`) and computes live session conversion rates via `GET /v1/telemetry/funnel`.

---

## 3. Tech Stack

| Layer | Technologies | Architectural Role |
| :--- | :--- | :--- |
| **Data & Features** | `Python 3.11`, `pandas`, `NumPy`, `PyArrow`, `PyYAML`, `scikit-learn` | Order-grain Parquet ingestion, anti-leakage checks, shared `23`-feature transformer |
| **Modeling & XAI** | `LightGBM`, `scikit-learn` (`LogisticRegression`), `SHAP`, `joblib` | Imbalanced tree training, Platt probability calibration, `TreeExplainer` reason attribution |
| **Backend & Ops DB** | `FastAPI`, `Uvicorn`, `Pydantic Settings`, `SQLAlchemy 2.0`, `APScheduler`, `HTTPX` | Strict pre-dispatch validation, single/batch scoring endpoints, SQLite/Postgres logging, hourly alerts |
| **Frontend UI** | `React 19`, `TypeScript`, `Vite`, `Tailwind CSS v4`, `Framer Motion`, `Nginx` | Cargo Telemetry Cockpit SPA + custom SVG charts proxied to FastAPI (legacy `Streamlit` UI kept in `ui/`) |
| **Quality & DevOps** | `pytest`, `Vitest`, `Ruff`, `Docker`, `Docker Compose`, `GitHub Actions`, `Makefile` | Automated backend/frontend verification, containerized Nginx + API orchestration, GHCR CD |

---

## 4. System Architecture

```
+-------------------------------------------------------------------------------+
| OFFLINE CHRONOLOGICAL TRAINING (src/data -> src/features -> src/models)       |
|                                                                               |
|  data/raw/*.csv ──► build_dataset.py ──► orders_master.parquet (96,470 rows)  |
|                          │                                                    |
|                          ▼ (70% / 15% / 15% chronological split)              |
|               OrderRiskFeaturePipeline (23 leak-free pre-dispatch features)   |
|                          │                                                    |
|                          ├──► balanced LGBMClassifier ──► raw_model           |
|                          └──► Validation Platt Calibrator ──► model bundle    |
+-------------------------------------------------------------------------------+
                                       │
                                       ▼
+-------------------------------------------------------------------------------+
| ONLINE MICROSERVICE & SCHEDULER (api/main.py · Port 8000)                     |
|                                                                               |
|  OrderRiskExplainer (Lifespan Singleton)                                      |
|    ├── TreeExplainer(raw_model) ──► Top 3 positive plain-English SHAP reasons |
|    ├── Platt Calibrator         ──► Calibrated P(late) + Risk Tier            |
|    └── INR Cost Rules           ──► UPGRADE_COURIER / NUDGE / AUTO_DISPATCH   |
|                                                                               |
|  SQLAlchemy 2.0 (scored_orders, ops_actions) ◄──► APScheduler (60m alert scan)|
+-------------------------------------------------------------------------------+
                                       ▲
                                       │ HTTP / JSON & Multipart CSV
                                       ▼
+-------------------------------------------------------------------------------+
| 4-SCREEN CARGO TELEMETRY COCKPIT (React 19 + Nginx/Vite · Port 8501)         |
|  [1] Command Center  [2] Live Triage & SHAP Drawer  [3] Corridors  [4] ROI    |
+-------------------------------------------------------------------------------+
```

Full blueprint, SQLAlchemy table definitions, and Indian D2C COD/RTO migration notes: [`docs/architecture.md`](docs/architecture.md).

---

## 5. Project Structure

```text
TriageFlow/
├── .github/workflows/
│   ├── ci.yml                              # Ruff lint, CI smoke-artifact bootstrap, pytest, compose config
│   └── cd.yml                              # Tag/manual Docker builds pushed to ghcr.io
├── api/
│   ├── routers/
│   │   ├── analytics.py                    # /v1/dashboard-summary, /v1/scorecards, /v1/simulate-policy
│   │   ├── operations.py                   # /v1/triage-queue, /v1/log-action
│   │   ├── scoring.py                      # /v1/score-order, /v1/audit-manifest, /v1/demo/reset-seed
│   │   └── telemetry.py                    # /v1/telemetry/event, /v1/telemetry/funnel
│   ├── dependencies.py                     # Singleton OrderRiskExplainer injection
│   ├── main.py                             # FastAPI lifespan, CORS, security middleware, /health
│   ├── scheduler.py                        # 60-minute APScheduler unreviewed HIGH-risk webhook alert job
│   ├── schemas.py                          # Pydantic v2 contracts, leakage & honeypot validation
│   └── security.py                         # OWASP security headers & per-IP POST rate limiter (429)
├── configs/
│   ├── config.yaml                         # Paths, forbidden leakage columns, split ratios, LightGBM & INR params
│   └── logging.yaml                        # Logging configuration
├── data/
│   ├── raw/                                # Olist raw CSVs (git-ignored)
│   ├── processed/                          # orders_master.parquet & ops_logs.db (git-ignored)
│   └── samples/sample_manifest_100.csv     # 100 pre-dispatch holdout rows (no is_late column)
├── docker/
│   ├── Dockerfile.api                      # python:3.11-slim + libgomp1 + Uvicorn healthcheck
│   ├── Dockerfile.ui                       # node:22-alpine Vite build -> nginx:1.27-alpine (/api proxy)
│   └── docker-compose.yml                  # Orchestrated triageflow-api (:8000) + triageflow-ui (:8501)
├── docs/
│   ├── api_contract.md                     # Complete REST payload & status code specification
│   ├── architecture.md                     # End-to-end blueprint, schema & D2C migration guide
│   └── case_study.md                       # 1-page executive brief & drift analysis
├── frontend/
│   ├── public/                             # favicon.svg, og-preview.webp, robots.txt, sitemap.xml, sample CSV
│   ├── src/components/                     # WaybillCard, RiskGaugeDial, CorridorMap, Waterfall, Drawer, Consent
│   ├── src/lib/                            # apiClient, router.ts, analytics.ts, INR formatters
│   ├── src/pages/                          # CommandCenter, LiveTriage, Scorecards, Simulator, Privacy, Terms, 404
│   ├── nginx.conf                          # Gzip, proxy HTTPS redirect, OWASP headers & /api proxy
│   ├── DESIGN.md                           # OKLCH Cargo Telemetry design system & taste-skill dials
│   └── package.json                        # React 19, Vite, Tailwind CSS v4, Framer Motion, Vitest
├── models/
│   ├── artifacts/order_risk_v1.joblib      # Feature pipeline + raw LightGBM + Platt calibrator (git-ignored)
│   ├── artifacts/shap_explainer.joblib     # Cached TreeExplainer artifact (git-ignored)
│   └── model_card.json                     # Verified benchmark metrics & drift notes
├── notebooks/
│   ├── 01_eda_and_leakage_audit.ipynb      # Exploratory leakage audit & delay analysis
│   └── 02_error_and_shap_analysis.ipynb    # Error & SHAP deep-dive placeholder
├── scripts/
│   ├── ci_seed_smoke_artifacts.py          # Synthetic artifact bootstrap for CI runners
│   ├── generate_sample_manifest.py         # Generates sample_manifest_100.csv from holdout slice
│   └── run_training_pipeline.py            # End-to-end dataset + training + model card CLI
├── src/
│   ├── core/                               # Settings loader & SQLAlchemy 2.0 ORM database layer
│   ├── data/                               # Raw CSV validator & relational Parquet builder
│   ├── explain/                            # SHAP attribution & INR decision engine
│   ├── features/                           # Shared 23-feature OrderRiskFeaturePipeline
│   └── models/                             # Evaluation metrics, INR ROI sweep & LightGBM trainer
├── tests/                                  # 29 Python tests (leakage, model, SHAP, API, security, telemetry, UI)
├── ui/                                     # Streamlit Ops Dashboard (full Business/Technical parity via `make ui-streamlit`)
├── .dockerignore                           # Excludes .venv, raw data, and local node_modules from builds
├── .env.example                            # Environment variable template
├── Makefile                                # Developer workflow shortcuts
├── pyproject.toml                          # Ruff & Pytest configuration
└── requirements.txt                        # Pinned Python dependencies
```

---

## 6. Installation & Setup

### Option A: Docker Compose (Fastest End-to-End Run)

Ensure Docker Desktop is running and `data/processed/orders_master.parquet` + `models/artifacts/order_risk_v1.joblib` exist locally (or generate them once via `make train`), then build and launch both connected containers:

```bash
# 1. Build images & start containers in detached mode
docker compose -f docker/docker-compose.yml up --build -d

# 2. Verify container status & health
docker compose -f docker/docker-compose.yml ps
```

| Container | URL | Notes |
| :--- | :--- | :--- |
| **`triageflow-ui`** | **http://127.0.0.1:8501** | React Cargo Telemetry Cockpit served via Nginx (proxies `/api/*` to `api:8000`) |
| **`triageflow-api`** | **http://127.0.0.1:8000/docs** | FastAPI + LightGBM + SHAP backend (`HEALTHCHECK` on `/health`) |

```bash
# Tail container logs
docker compose -f docker/docker-compose.yml logs -f

# Stop and remove containers (mounts keep data/processed/ops_logs.db safe)
docker compose -f docker/docker-compose.yml down
```

### Option B: Local Python (`venv`) + Node (`frontend/`)

1. **Clone and create a virtual environment (Python 3.11+ & Node 20+):**
   ```bash
   git clone https://github.com/githubmofo/TriageFlow.git
   cd TriageFlow
   python -m venv .venv
   # Linux/macOS:
   source .venv/bin/activate
   # Windows PowerShell:
   .venv\Scripts\Activate.ps1
   ```

2. **Install Python + frontend dependencies and configure environment variables:**
   ```bash
   pip install --upgrade pip
   pip install -r requirements.txt
   npm --prefix frontend install
   cp .env.example .env
   ```

   Key `.env` variables:
   - `API_BASE_URL=http://127.0.0.1:8000`
   - `DATABASE_URL=sqlite:///data/processed/ops_logs.db`
   - `MODEL_ARTIFACT_PATH=models/artifacts/order_risk_v1.joblib`
   - `EXPLAINER_ARTIFACT_PATH=models/artifacts/shap_explainer.joblib`
   - `ALERT_WEBHOOK_URL=` *(optional Slack/Teams webhook)*
   - `RATE_LIMIT_MAX_POSTS=60` *(optional sliding-window 60s POST cap per IP; defaults to 60)*
   - `LOG_LEVEL=INFO`

3. **Place Olist Raw CSVs in `data/raw/`** *(only required to regenerate Parquet/model artifacts from scratch)*:
   Required files per `configs/config.yaml`:
   - `olist_orders_dataset.csv`
   - `olist_order_items_dataset.csv`
   - `olist_customers_dataset.csv`
   - `olist_sellers_dataset.csv`
   - `olist_products_dataset.csv`
   - `olist_geolocation_dataset.csv`

---

## 7. Usage Guide

Run the full ML lifecycle and live services step by step:

```bash
# 1. Build clean order-grain master Parquet (96,470 rows)
python -m src.data.build_dataset

# 2. Train LightGBM + Platt calibrator, optimize INR thresholds, and write model_card.json
python -m scripts.run_training_pipeline

# 3. Verify SHAP business attribution on 5 diverse holdout orders
python -m src.explain.business_mapper

# 4. Launch FastAPI scoring microservice (Terminal 1)
uvicorn api.main:app --reload --port 8000

# 5. Launch React Cargo Telemetry Cockpit (Terminal 2, port 8501)
npm --prefix frontend run dev

# (Optional legacy Streamlit UI)
streamlit run ui/app.py --server.port 8501
```

### `Makefile` Developer Shortcuts

| Command | Action |
| :--- | :--- |
| `make setup` | Install Python (`requirements.txt`) and frontend (`npm`) dependencies |
| `make data` | Run `python -m src.data.build_dataset` |
| `make train` | Run `python -m scripts.run_training_pipeline` |
| `make explain` | Print sample SHAP decisions (`python -m src.explain.business_mapper`) |
| `make api` | Start FastAPI dev server (`uvicorn api.main:app --reload --port 8000`) |
| `make ui` | Start React Vite Cargo Telemetry Cockpit (`npm --prefix frontend run dev` on `:8501`) |
| `make ui-streamlit` | Start legacy Streamlit dashboard (`streamlit run ui/app.py --server.port 8501`) |
| `make lint` | Run `ruff check src api ui tests scripts` and `npm --prefix frontend run build` |
| `make test` | Run `pytest -v` and `npm --prefix frontend test` |
| `make docker-up` / `make docker-down` | Build/start or stop `docker/docker-compose.yml` |

---

## 8. 4-Screen Ops Walkthrough & 60-Second Demo

Both the **React Cargo Telemetry Cockpit** (`frontend/`, served on `:8501` in Docker or `make ui`) and **Streamlit Ops Dashboard** (`ui/app.py`, via `make ui-streamlit`) expose the exact same 4 operational screens:

| Screen | Route · Module (`frontend/` · `ui/`) | Primary Capabilities |
| :--- | :--- | :--- |
| **1. Command Center** | `/` · `CommandCenterPage.tsx` · `ui/app.py` | **Business View / Technical View** toggle, rolling INR (`₹`) exposure & savings tickers, **🔄 Reset & Seed 100 Demo Orders**, `5–25%` **Daily Ops Capacity Planner**, **Today's Order Risk Breakdown**, and **System Reliability & Savings Proof** |
| **2. Live Order Triage** | `/triage` · `LiveTriagePage.tsx` · `ui/pages/1_Live_Order_Triage.py` | 4-card top KPI strip, exact-outcome filter pills, plain-English driver badges (`Major Factor` / `Contributing Factor`), 1-click parcel interventions (`⚡ PRIORITY PACKED`, `🚀 COURIER UPGRADED`, `💬 CUSTOMER NOTIFIED`, `➖ NO INTERVENTION NEEDED`), CSV batch audit, and **Test Single Order** with honeypot spam check |
| **3. Seller & Route Scorecards** | `/scorecards` · `ScorecardsPage.tsx` · `ui/pages/2_Seller_Route_Scorecard.py` | 4-card KPI strip (**Total Delay Exposure (₹)**), `How to Use This Report` callout, interactive SVG `CorridorTrajectoryMap`, and Top 15 sellers with `seller_state` + `Needs SLA Review` (`>=25%`) / `Monitor` badges |
| **4. What-If Policy Simulator** | `/simulator` · `PolicySimulatorPage.tsx` · `ui/pages/3_What_If_Simulator.py` | 4-card KPI strip, 1-click strategy presets (`Balanced Guard`, `Long-Haul Only`, `High-Value Protection`), **AI Smart Risk Targeting ROI** comparison, and interactive INR Waterfall + plain-English Financial Takeaway |
| **5. Legal, 404 & Consent** | `/privacy`, `/terms`, `*` (`404`) · `CookieConsentBanner.tsx` | Privacy Policy & Terms of Service reachable offline/online, custom `404` route recovery, and opt-in cookie/telemetry preference bar |

### 60-Second Executive Demo Script
1. **Verify Engine & Seed Queue (`0:00–0:15`):** Open `http://127.0.0.1:8501`, confirm the green `ONLINE` indicator in the left rail (or press `Ctrl/Cmd+K`), and click **🔄 Reset & Seed 100 Demo Orders** (`POST /v1/demo/reset-seed`) to reset and score `sample_manifest_100.csv` cleanly anytime.
2. **Switch Perspective & Plan Capacity (`0:15–0:25`):** Use **Daily Ops Capacity Planner** (`5% -> 25%`) on Screen 1, inspect **System Reliability & Savings Proof**, and toggle **Business View / Technical View** in the sidebar to reveal model internals (`PR-AUC`, `Brier`, raw `+SHAP`).
3. **Inspect Drivers & Execute Parcel Action (`0:25–0:45`):** Open **Live Order Triage**, review plain-English drivers (`Major Factor` vs `Contributing Factor`), click a quick intervention button (`Priority Packed`, `Courier Upgraded`, `Customer Notified`, or `No Intervention Needed`) or open the slide-over inspector drawer, then filter cards by exact outcome pill.
4. **Explore Corridors & Policy Waterfall (`0:45–1:00`):** Review `Needs SLA Review` (`>=25%`) sellers and route arcs on **Seller & Route Scorecards**, then toggle 1-click presets (`Balanced Guard`, `Long-Haul Only`, `High-Value Protection`) on **What-If Simulator** to compare your rule against **AI Smart Risk Targeting ROI**.

---

## 9. API Documentation

Interactive Swagger/OpenAPI docs are served automatically at `http://127.0.0.1:8000/docs`.

| Endpoint | Method | Purpose |
| :--- | :--- | :--- |
| `/health` | `GET` | Liveness probe returning `{"status": "healthy"}` |
| `/v1/score-order` | `POST` | Score a single pre-dispatch order, reject leakage fields (`422`), return SHAP reasons + INR action |
| `/v1/audit-manifest` | `POST` | Batch-score uploaded pre-dispatch CSV manifest, upsert `scored_orders`, return sorted queue |
| `/v1/demo/reset-seed` | `POST` | Clear `sample_manifest_100.csv` rows from `ops_actions`/`scored_orders` and re-seed 100 clean scored orders |
| `/v1/triage-queue` | `GET` | Filter prioritized orders (`risk_tier`, `status`, `action_taken`) with `last_action_*` fields, sorted by descending `risk_score` |
| `/v1/log-action` | `POST` | Validate `ActionCode` (`PRIORITY_PACKED`, `COURIER_UPGRADED`, `CUSTOMER_NOTIFIED`, `NO_INTERVENTION_NEEDED`), record `ops_actions`, and stamp `scored_orders` |
| `/v1/dashboard-summary` | `GET` | Aggregate SQLite KPIs alongside `models/model_card.json` benchmarks |
| `/v1/scorecards` | `GET` | Top 15 high-delay sellers (`>=25` orders, with modal `seller_state`) and Top 15 corridors (`>=50` orders) |
| `/v1/simulate-policy` | `POST` | Evaluate custom distance/weight express courier rules over the holdout test split |
| `/v1/telemetry/event` | `POST` | Record opt-in, zero-PII traffic & conversion events (`page_view`, `order_scored`, `action_logged`, etc.) |
| `/v1/telemetry/funnel` | `GET` | Return live Day-1 unique sessions, top pages, event counts, and session conversion rate (`%`) |

### Example `POST /v1/score-order` Call

```bash
curl -X POST http://127.0.0.1:8000/v1/score-order \
  -H "Content-Type: application/json" \
  -d '{
    "order_id": "demo_ord_901",
    "order_purchase_timestamp": "2026-11-18T14:30:00",
    "order_estimated_delivery_date": "2026-11-23T14:30:00",
    "item_count": 2,
    "total_price": 2800.0,
    "total_freight": 85.0,
    "total_weight_g": 4500.0,
    "total_volume_cm3": 18000.0,
    "seller_id": "unseen_seller_01",
    "primary_category": "electronics",
    "customer_state": "AM",
    "seller_state": "SP",
    "cust_lat": -3.1190,
    "cust_lng": -60.0217,
    "seller_lat": -23.5505,
    "seller_lng": -46.6333
  }'
```

Full JSON request/response schemas and `httpx` client examples: [`docs/api_contract.md`](docs/api_contract.md).

---

## 10. Key Engineering Decisions

1. **Chronological Splitting & Point-in-Time Bayesian Encoding:** Random k-fold splits leak future carrier congestion and seller reputation backward in time. Orders are sorted strictly by `order_purchase_timestamp` (`70% / 15% / 15%`), `forbidden_leakage_columns` are banned at ingestion, feature transform, and API boundaries, and historical rates are smoothed (`m = 10.0`) using training statistics only.
2. **LightGBM + Platt Calibration Over Raw Classification Accuracy:** Because late deliveries are an `8.11%` minority event, accuracy hides failure. Optimizing PR-AUC (`0.1789`) and applying validation Platt calibration (`Brier: 0.1187 -> 0.0473`) converts balanced tree scores into trustworthy probabilities suitable for financial break-even math.
3. **Single `OrderRiskFeaturePipeline` Prevents Training-Serving Skew:** Both batch training (`src/models/train.py`) and live inference (`OrderRiskExplainer`) serialize and invoke the exact same fitted scikit-learn transformer (`order_risk_v1.joblib`), ensuring identical missing-value imputation, Haversine fallback, and Bayesian smoothing parity.
4. **Economics-Driven INR Thresholds (`₹`):** Rather than hardcoding a heuristic `0.50` cutoff, interventions trigger only when expected loss avoided exceeds spend (`UPGRADE_COURIER` at `65%` mitigation vs. `₹120`; `PROACTIVE_ETA_NUDGE` at `20%` mitigation vs. `₹5`).

---

## 11. Testing & CI/CD

Run all backend and frontend checks locally via:

```bash
ruff check src api ui tests scripts
pytest -v
npm --prefix frontend run build
npm --prefix frontend test
```

### Automated Test Suites (`29 Python + 4 Frontend passed`)
- **`tests/test_leakage_and_features.py` (9 tests):** Validates `config.yaml` schema, missing CSV errors, leakage column blocking, Haversine distance & `NaN` handling, order-grain collapse, point-in-time historical fit isolation, cold-start unseen entities, and train/val column parity.
- **`tests/test_model_artifacts.py` (3 tests):** Verifies saved artifact existence, probability bounds (`[0, 1]`), threshold ordering, and `model_card.json` PR-AUC lift over baselines.
- **`tests/test_explainability.py` (3 tests):** Verifies cached `TreeExplainer` loading, deduplicated SHAP business labels, and economically rational action tiering across `sample_manifest_100.csv`.
- **`tests/test_api_endpoints.py` (7 tests):** Runs isolated `TestClient` integration tests against temporary SQLite DBs for `/health`, `/v1/score-order` (`<500ms` latency & `422` leakage rejection), 100-row `/v1/audit-manifest`, `/v1/log-action` (`ActionCode` validation & `422` rejection) + `action_taken` queue filtering, `/v1/scorecards` (with `seller_state`) + `/v1/simulate-policy`, `/v1/demo/reset-seed` + legacy SQLite `init_db()` migration, and OWASP headers, `website` honeypot `422`, telemetry funnel, & HTTP `429` rate limiting.
- **`tests/test_ui_smoke.py` (7 tests):** Verifies Streamlit formatting helpers, distinct intervention badge helpers, API error handling, `AppTest` Command Center states, and all 3 Streamlit subpages.
- **`frontend/src/App.test.tsx` (4 Vitest tests):** Verifies `formatInr` grouping, end-to-end 4-screen navigation + slide-over SHAP inspector drawer + `Business View`/`Technical View` toggle, `OfflineBanner` fallback, and Privacy/Terms/Cookie Consent gating + Custom `404` routing.

### GitHub Actions CI/CD
- **CI ([`.github/workflows/ci.yml`](.github/workflows/ci.yml)):** Runs parallel `backend-quality-gate` (Python 3.11 + `libgomp1`, `ruff check`, `scripts.ci_seed_smoke_artifacts`, `pytest -v`, `docker compose config`) and `frontend-quality-gate` (Node 22, `tsc -b && vite build`, `vitest run`).
- **CD ([`.github/workflows/cd.yml`](.github/workflows/cd.yml)):** On `v*` git tags or manual `workflow_dispatch`, builds and pushes both `api` and `ui` Docker images to `ghcr.io` using `GITHUB_TOKEN`.

---

## 12. Limitations & Future Roadmap

### Observed Regime-Shift Limitation (June–August 2018 Holdout)
During the final `14,471`-order holdout window, Olist tightened promised delivery SLAs from an average of `24.6` days down to `18.5` days, causing short-haul corridors to experience unmodeled delays (`PR-AUC` dropped from `0.1789` on Validation to `0.0834` on Holdout). While Platt calibration protected operations from costly false positives (`-₹1,287.50` cost-optimal net vs. `-₹2,13,892.50` for uncalibrated `LogisticRegression`), a static model cannot adapt autonomously to carrier SLA policy changes.

### Production Roadmap (Indian D2C Fulfillment)
1. **Shopify / Shiprocket Webhook Ingestion:** Add HMAC-SHA256 verified order-created webhooks feeding `POST /v1/score-order` in real time.
2. **COD & RTO-Specific Signals:** Incorporate payment mode (`COD` vs `Prepaid`), buyer historical RTO rate, and 6-digit PIN-code serviceability tiers.
3. **Managed PostgreSQL & Slack/WhatsApp Alerts:** Point `DATABASE_URL` to PostgreSQL and wire `ALERT_WEBHOOK_URL` to warehouse Slack channels and automated customer WhatsApp ETA alerts.
4. **Automated Rolling Retraining & Drift Detection:** Trigger `scripts/run_training_pipeline.py` weekly when rolling 14-day Brier score or Recall@10% breaches SLA guardrails.
