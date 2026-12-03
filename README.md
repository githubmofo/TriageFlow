# TriageFlow — Pre-Dispatch Order Risk & Courier Triage Engine

> Predict late deliveries before dispatch, explain risk drivers in plain English (`SHAP`), and trigger cost-justified courier upgrades in INR (`₹`).

[![Python](https://img.shields.io/badge/Python-3.11%2B-blue)](https://www.python.org/downloads/)
[![FastAPI](https://img.shields.io/badge/FastAPI-0.110%2B-009688)](https://fastapi.tiangolo.com/)
[![LightGBM](https://img.shields.io/badge/LightGBM-4.3%2B-2e7d32)](https://lightgbm.readthedocs.io/)
[![React](https://img.shields.io/badge/React-19%20%2B%20Vite-149eca)](https://react.dev/)
[![Docker](https://img.shields.io/badge/Docker-Compose-2496ed)](docker/docker-compose.yml)
[![CI](https://github.com/githubmofo/TriageFlow/actions/workflows/ci.yml/badge.svg)](.github/workflows/ci.yml)

---

## 1. What It Solves & Benchmark Proof

**TriageFlow** scores e-commerce shipments **strictly at order creation (pre-dispatch)** so warehouse teams can intervene only when expected loss avoided exceeds spend (`₹450` late/RTO loss vs `₹120` express upgrade at `65%` mitigation, or `₹5` proactive customer ETA alert at `20%` mitigation).

| Metric | Validation (`Apr–Jun 2018`, `5.34%` Late) | Holdout Test (`Jun–Aug 2018`, `6.61%` Late) |
| :--- | :---: | :---: |
| **Calibrated LightGBM PR-AUC** | **`0.1789`** (`3.35x` lift) | `0.0834` (`1.26x` lift) |
| **Logistic Baseline PR-AUC** | `0.1642` | `0.1030` |
| **Brier Score (Platt Calibration)** | **`0.0473`** (from `0.1187` raw) | **`0.0665`** (vs `0.3366` Logistic) |
| **Recall @ Top 10% Capacity** | **`36.87%`** (`3.69x` inspection lift) | `14.11%` |
| **Cost-Optimal Net (LGBM vs Logistic)** | **`+₹24,750.00`** (`2.368x` ROI) vs `-₹1,05,250.00` | **`-₹1,287.50`** vs `-₹2,13,892.50` |

---

## 2. How It Works

```text
Olist Raw CSVs (96,470 orders, 70/15/15 chronological split)
  └──► OrderRiskFeaturePipeline (23 pre-dispatch features, train-only m=10.0 smoothing)
        └──► Balanced LightGBM + Validation Platt Calibrator ──► order_risk_v1.joblib
                                                                        │
FastAPI Microservice (:8000 · 11 endpoints · SQLAlchemy + APScheduler) ◄┘
  ├── Guardrails: HTTP 422 leakage/honeypot block, HTTP 429 rate limit, OWASP headers
  ├── Day-1 Funnel: Opt-in zero-PII events (POST /v1/telemetry/event & GET /funnel)
  └── Dual Ops UIs (:8501): React 19 Cockpit (Vite/Nginx) + Streamlit (`make ui-streamlit`)
```

- **ML & XAI Engine (`src/`):** Joins 6 Olist tables at order grain (`haversine_km`, SLA velocity, volumetric/chargeable weight `5000.0`), calibrates probabilities via Platt scaling, and emits top-3 plain-English `shap.TreeExplainer` reason tags.
- **FastAPI Backend (`api/`):** Exposes `11` endpoints with automatic SQLite/PostgreSQL migrations (`scored_orders`, `ops_actions`, `analytics_events`), hourly `APScheduler` alerts (`ALERT_WEBHOOK_URL`), honeypot spam rejection, and per-IP `POST` rate limiting.
- **Launch-Ready Web Edge (`frontend/`):** History API URLs (`/`, `/triage`, `/scorecards`, `/simulator`, `/privacy`, `/terms`, `* -> 404`), `sitemap.xml`, `robots.txt`, SVG favicon, compressed WebP social card (`31 KB`), proxy HTTPS redirect, `gzip`, `React.lazy` splitting (`252.95 kB` main chunk), WCAG AA OKLCH contrast, mobile controls, and Cookie Consent banner.

Full technical specs: [`docs/architecture.md`](docs/architecture.md) · [`docs/api_contract.md`](docs/api_contract.md) · [`docs/case_study.md`](docs/case_study.md)

---

## 3. Quick Start

### Option A: Docker Compose (Recommended)
Ensure Docker Desktop is running and local artifacts exist (`data/processed/orders_master.parquet` & `models/artifacts/order_risk_v1.joblib`, or run `make train`):

```bash
docker compose -f docker/docker-compose.yml up --build -d
docker compose -f docker/docker-compose.yml ps
```

- **Ops Cockpit:** `http://127.0.0.1:8501` (`triageflow-ui` Nginx + `/api` proxy)
- **FastAPI Docs:** `http://127.0.0.1:8000/docs` (`triageflow-api` healthchecked backend)

<details>
<summary><strong>Option B: Local Python / Node Setup, Env Vars & Makefile Shortcuts</strong></summary>

```bash
git clone https://github.com/githubmofo/TriageFlow.git && cd TriageFlow
python -m venv .venv && .venv\Scripts\Activate.ps1   # Linux/macOS: source .venv/bin/activate
pip install -r requirements.txt && npm --prefix frontend install
cp .env.example .env

# Run ML pipeline + services locally
python -m src.data.build_dataset
python -m scripts.run_training_pipeline
uvicorn api.main:app --reload --port 8000            # Terminal 1
npm --prefix frontend run dev                        # Terminal 2 (or `make ui-streamlit`)
```

- **Key `.env` vars:** `API_BASE_URL`, `DATABASE_URL`, `MODEL_ARTIFACT_PATH`, `EXPLAINER_ARTIFACT_PATH`, `ALERT_WEBHOOK_URL`, `RATE_LIMIT_MAX_POSTS=60`, `LOG_LEVEL`.
- **`Makefile` targets:** `setup`, `data`, `train`, `explain`, `api`, `ui` (React `:8501`), `ui-streamlit`, `lint`, `test`, `docker-up`, `docker-down`.
- **Required raw CSVs (`data/raw/`):** `olist_orders_dataset.csv`, `olist_order_items_dataset.csv`, `olist_customers_dataset.csv`, `olist_sellers_dataset.csv`, `olist_products_dataset.csv`, `olist_geolocation_dataset.csv`.

</details>

---

## 4. Screens & 60-Second Demo

| Screen | Route · Modules | Core Workflow |
| :--- | :--- | :--- |
| **Command Center** | `/` · `CommandCenterPage.tsx` · `ui/app.py` | **Business / Technical** view toggle, INR exposure tickers, **Reset & Seed 100 Demo Orders**, `5–25%` Capacity Planner, Drift Proof |
| **Live Order Triage** | `/triage` · `LiveTriagePage.tsx` · `1_Live_Order_Triage.py` | 4-card KPI strip, outcome pills, plain-English drivers (`Major` / `Contributing Factor`), 1-click parcel interventions, CSV audit & **Test Single Order** |
| **Seller & Route Report** | `/scorecards` · `ScorecardsPage.tsx` · `2_Seller_Route_Scorecard.py` | 4-card KPI strip (**Total Delay Exposure**), `CorridorTrajectoryMap`, Top 15 sellers (`Needs SLA Review >=25%` / `Monitor`) |
| **Policy Simulator** | `/simulator` · `PolicySimulatorPage.tsx` · `3_What_If_Simulator.py` | Strategy presets (`Balanced Guard`, `Long-Haul Only`, `High-Value Protection`), **AI Smart ROI** comparison & INR Waterfall |
| **Legal, 404 & Consent** | `/privacy`, `/terms`, `*` · `CookieConsentBanner.tsx` | Offline-capable Privacy Policy & Terms pages, custom `404` recovery, and opt-in telemetry consent |

**Demo Flow:** Open `http://127.0.0.1:8501` → click **🔄 Reset & Seed 100 Demo Orders** → adjust **Daily Ops Capacity Planner** (`5%–25%`) → open **Live Order Triage**, inspect plain-English reasons, and click a 1-click intervention (`⚡ Priority Packed`, `🚀 Courier Upgraded`, `💬 Customer Notified`, `➖ No Intervention Needed`) → compare manual cutoffs vs AI ROI in **Policy Simulator**.

---

## 5. Project Layout & API Reference

<details>
<summary><strong>Repository Structure (<code>api/</code>, <code>src/</code>, <code>frontend/</code>, <code>ui/</code>, <code>docker/</code>, <code>tests/</code>)</strong></summary>

```text
TriageFlow/
├── .github/workflows/       # ci.yml (Ruff, pytest, Vite build, Vitest, compose check) & cd.yml (GHCR)
├── api/                     # FastAPI app, routers (scoring, operations, analytics, telemetry), security.py, schemas.py
├── configs/                 # config.yaml (paths, leakage cols, split, LightGBM/INR params) & logging.yaml
├── data/                    # raw/ (git-ignored), processed/ (Parquet + ops_logs.db), samples/sample_manifest_100.csv
├── docker/                  # Dockerfile.api, Dockerfile.ui (Node build + Nginx), docker-compose.yml
├── docs/                    # api_contract.md, architecture.md, case_study.md
├── frontend/                # React 19 + TypeScript + Vite + Tailwind v4 + Nginx + SEO public/ assets
├── models/                  # artifacts/*.joblib (git-ignored) & model_card.json
├── notebooks/               # 01_eda_and_leakage_audit.ipynb, 02_error_and_shap_analysis.ipynb
├── scripts/                 # ci_seed_smoke_artifacts.py, generate_sample_manifest.py, run_training_pipeline.py
├── src/                     # core/ (settings, SQLAlchemy ORM), data/, features/ (23-col pipeline), models/, explain/
├── tests/                   # 29 Python tests (leakage, model, SHAP, API/security/telemetry, UI smoke)
└── ui/                      # Streamlit 4-screen dashboard (Business/Technical parity)
```

</details>

<details>
<summary><strong>REST API Summary (<code>11</code> Endpoints at <code>http://127.0.0.1:8000/docs</code>)</strong></summary>

| Endpoint | Method | Purpose |
| :--- | :--- | :--- |
| `/health` | `GET` | Liveness probe (`{"status": "healthy"}`) |
| `/v1/score-order` | `POST` | Score 1 order, block leakage/honeypot (`422`), return SHAP reasons + INR action |
| `/v1/audit-manifest` | `POST` | Batch-score uploaded CSV manifest, upsert `scored_orders`, return sorted queue |
| `/v1/demo/reset-seed` | `POST` | Clear `sample_manifest_100.csv` rows & re-seed 100 clean scored orders |
| `/v1/triage-queue` | `GET` | Filter queue (`risk_tier`, `status`, `action_taken`) + `last_action_*` fields |
| `/v1/log-action` | `POST` | Validate `ActionCode` (`PRIORITY_PACKED`, `COURIER_UPGRADED`, `CUSTOMER_NOTIFIED`, `NO_INTERVENTION_NEEDED`) & log audit |
| `/v1/dashboard-summary` | `GET` | Aggregate SQLite KPIs + `models/model_card.json` metrics |
| `/v1/scorecards` | `GET` | Top 15 high-delay sellers (`>=25` orders, modal `seller_state`) & corridors (`>=50`) |
| `/v1/simulate-policy` | `POST` | Replay distance/weight express rules over holdout test slice |
| `/v1/telemetry/event` | `POST` | Record opt-in, zero-PII traffic & conversion events |
| `/v1/telemetry/funnel` | `GET` | Live Day-1 unique sessions, top pages, event counts & conversion rate (`%`) |

</details>

---

## 6. Verification, Key Design & Roadmap

```bash
ruff check src api ui tests scripts   # Python lint
pytest -v                             # 29 Python tests (leakage, model, SHAP, API, telemetry, UI)
npm --prefix frontend run build       # TypeScript + Vite code-split build
npm --prefix frontend test            # 4 Vitest UI/routing/consent/404 integration tests
```

- **Why It Holds Up:** Chronological `70/15/15` splitting + 4-layer anti-leakage guardrails prevent future data leaks; shared serialized `OrderRiskFeaturePipeline` eliminates train-serve skew; validation Platt calibration cut Brier from `0.1187` to `0.0473` and stopped `-₹2.12L` in drift-induced express spend during June–August 2018 SLA tightening.
- **CI/CD ([`.github/workflows/ci.yml`](.github/workflows/ci.yml) & [`cd.yml`](.github/workflows/cd.yml)):** Parallel backend + frontend quality gates on push, plus tag-triggered GHCR container builds.
- **Next Steps (Indian D2C Production):** Add HMAC-verified Shopify/Shiprocket webhooks feeding `/v1/score-order`, `COD` vs `Prepaid` & 6-digit PIN serviceability features, managed PostgreSQL + Slack/WhatsApp alerts, and weekly rolling drift retraining.
