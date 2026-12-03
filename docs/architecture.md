# System Architecture & Technical Blueprint

## 1. End-to-End System Topology

```
+---------------------------------------------------------------------------------+
| 1. OFFLINE DATA, FEATURE & TRAINING PIPELINE                                    |
|                                                                                 |
|  data/raw/*.csv (6 relational Olist tables)                                     |
|    └──► src/data/validator.py         (required CSV check, anti-leakage gate)   |
|    └──► src/data/build_dataset.py     (order-grain join, median ZIP centroids,  |
|                                        Haversine km, is_late target)            |
|           └──► data/processed/orders_master.parquet (96,470 delivered orders)   |
|                  └──► chronological split: Train 67,529 | Val 14,470 | Test 14,471
|                         └──► src/features/pipeline.py (23 pre-dispatch features)|
|                                └──► src/models/train.py                         |
|                                      ├── balanced LGBMClassifier (raw_model)    |
|                                      ├── Validation Platt LogisticRegression    |
|                                      ├── INR threshold sweep (evaluate.py)      |
|                                      └──► models/artifacts/order_risk_v1.joblib |
|                                      └──► models/model_card.json                |
+---------------------------------------------------------------------------------+
                                         │
                                         ▼
+---------------------------------------------------------------------------------+
| 2. ONLINE MICROSERVICE LAYER (api/main.py · Port 8000)                          |
|                                                                                 |
|  Lifespan Startup:                                                              |
|    ├── init_db() ──► SQLAlchemy 2.0 tables (scored_orders, ops_actions)         |
|    ├── get_explainer() ──► Singleton OrderRiskExplainer                         |
|    │     (caches/loads TreeExplainer at models/artifacts/shap_explainer.joblib) |
|    └── create_scheduler() ──► BackgroundScheduler (60m interval alert scan)     |
|                                                                                 |
|  Request Boundary:                                                              |
|    ├── OrderScoreRequest validator blocks forbidden_leakage_columns (HTTP 422)  |
|    ├── /v1/score-order, /v1/audit-manifest & /v1/demo/reset-seed                |
|    ├── /v1/triage-queue & /v1/log-action    ──► queue filters & exact action log|
|    └── /v1/dashboard-summary, /v1/scorecards, /v1/simulate-policy               |
+---------------------------------------------------------------------------------+
                                         ▲
                                         │ HTTP / JSON + CSV (Nginx / httpx)
                                         ▼
+---------------------------------------------------------------------------------+
| 3. DUAL-PARITY OPS COCKPITS (Port 8501)                                         |
|                                                                                 |
|  frontend/ (React 19 + Vite + Tailwind CSS v4, served via Nginx in Docker)      |
|  ui/       (Streamlit Ops Dashboard via ui/api_client.py · `make ui-streamlit`) |
|    ├── Command Center        (Business/Tech toggle, Reset & Seed, Capacity Plan)|
|    ├── Live Order Triage     (Exact Action Badges, Drawer/Buttons, CSV Scanner) |
|    ├── Seller/Route Scorecard(KPI Strip, Map, Needs SLA Review >=25% Badges)    |
|    └── What-If Simulator     (Strategy Presets, AI Comparison & INR Waterfall)  |
+---------------------------------------------------------------------------------+
```

---

## 2. Offline Training & Calibration Flow

1. **Relational Ingestion (`src/data/build_dataset.py`):**
   - Filters `olist_orders_dataset.csv` to delivered orders (`order_status == "delivered"`) with valid purchase, estimated delivery, and delivered timestamps (`96,470` rows, `8.11%` late rate).
   - Collapses multi-item orders (`olist_order_items_dataset.csv`) to **one row per `order_id`**, summing price, freight, item weight, and volume while selecting the primary seller and product category.
   - Joins median geolocation coordinates per 5-digit ZIP prefix (`olist_geolocation_dataset.csv`) bounded to Brazil's latitude/longitude box (`[-35, 6] x [-75, -32]`) to resist corrupted GPS coordinates, then computes `distance_km` via `haversine_km()`.
   - Sorts ascending by `order_purchase_timestamp` and verifies `assert_no_leakage()` before saving `data/processed/orders_master.parquet`.

2. **Point-in-Time Feature Engineering (`src/features/pipeline.py`):**
   - `OrderRiskFeaturePipeline` derives `23` clean `float64` features with zero `NaN`s:
     - **Route & SLA (`4`):** `distance_km`, `is_interstate`, `promised_sla_days`, `km_per_sla_day`
     - **Order & Freight Economics (`9`):** `item_count`, `total_price`, `total_freight`, `freight_to_price_ratio`, `total_weight_g`, `total_volume_cm3`, `weight_per_item_g`, `volumetric_weight_g` (`L*W*H / 5000`), `chargeable_weight_g` (`max(actual, volumetric)`)
     - **Purchase Temporal Signals (`5`):** `purchase_hour`, `purchase_dayofweek`, `is_weekend`, `purchase_month`, `is_q4_peak`
     - **Bayesian-Smoothed Historical Risk (`5`):** `seller_hist_late_rate`, `seller_order_count`, `route_hist_late_rate`, `route_order_count`, `category_hist_late_rate`, smoothed via `(late_sum + m * global_rate) / (count + m)` with `m = 10.0` fitted strictly on the Train split (`67,529` orders).

3. **Training, Calibration & Artifact Packaging (`src/models/train.py`):**
   - Fits a balanced `LGBMClassifier` (`n_estimators=300`, `learning_rate=0.05`, `num_leaves=31`, `colsample_bytree=0.8`, `subsample=0.8`) with validation early stopping alongside a `StandardScaler + LogisticRegression` baseline.
   - Fits Platt calibration (`LogisticRegression`) on raw Validation probabilities, reducing validation Brier score from `0.1187` to `0.0473`.
   - Saves a single portable dictionary at `models/artifacts/order_risk_v1.joblib` containing `"feature_pipeline"`, `"raw_model"`, `"calibrator"`, `"feature_names"`, `"thresholds"`, and `"business_inr"`, and writes benchmark telemetry to `models/model_card.json`.

---

## 3. Online Scoring, Batch Audit & Explainability Flows

### Single-Order Scoring (`POST /v1/score-order`)
1. FastAPI validates JSON via `OrderScoreRequest`, rejecting any post-purchase field (`forbidden_leakage_columns`, `order_status`, `is_late`) with HTTP `422`.
2. Injected singleton `OrderRiskExplainer` transforms the 1-row DataFrame using the bundled `OrderRiskFeaturePipeline`.
3. `shap.TreeExplainer` computes feature contributions on `raw_model`; `_extract_positive_shap_reasons()` selects up to `3` strictly positive contributors deduplicated by plain-English business label (`FEATURE_TO_BUSINESS_REASON`).
4. Platt `calibrator` produces calibrated `risk_score`, and `_recommend_action()` picks the highest INR-justified intervention.
5. `_persist_and_format_decisions()` upserts the result into `scored_orders` (preserving `ACTIONED` status on re-scores).

### Batch Manifest Audit (`POST /v1/audit-manifest`)
1. Reads uploaded CSV bytes, rejects empty/unparseable payloads (`422`), verifies all `8` required pre-dispatch columns (`order_id`, `order_purchase_timestamp`, `order_estimated_delivery_date`, `total_price`, `total_freight`, `seller_id`, `customer_state`, `seller_state`), and blocks leakage columns (`422`).
2. Vectorizes `explain_batch()` across all rows, prefetches existing `order_id`s in one SQL `IN` query to upsert cleanly, and returns results sorted descending by `risk_score`.

---

## 4. Operational Database Schema (`src/core/database.py`)

Managed by SQLAlchemy 2.0 (`init_db()` runs automatically in `api/main.py` lifespan, creating missing tables and applying idempotent `ALTER TABLE` upgrades from `_SCORED_ORDER_MIGRATIONS` on existing SQLite DBs) with `sqlite:///data/processed/ops_logs.db` by default (drop-in compatible with PostgreSQL via `DATABASE_URL`):

### `scored_orders`
| Column | Type | Constraints / Notes |
| :--- | :--- | :--- |
| `id` | `Integer` | Primary key, auto-increment |
| `order_id` | `String(64)` | `UNIQUE`, indexed, `NOT NULL` |
| `scored_at` | `DateTime(tz=True)` | UTC timestamp of latest scoring |
| `seller_id` | `String(64)` | Indexed, `NOT NULL` |
| `seller_state` / `customer_state` | `String(8)` | Normalized uppercase state codes |
| `primary_category` | `String(128)` | Nullable product category |
| `distance_km` / `promised_sla_days` | `Float` | Computed route distance & SLA days |
| `order_value_inr` | `Float` | Order total value (`total_price`) |
| `risk_score` | `Float` | Indexed calibrated `P(late)` in `[0.0, 1.0]` |
| `risk_tier` | `String(16)` | Indexed: `HIGH`, `MEDIUM`, or `LOW` |
| `action_code` / `action_label` | `String(64)` / `String(255)` | Recommended operational action |
| `expected_loss_inr` / `expected_net_savings_inr` | `Float` | Economic exposure & expected savings |
| `reasons_json` | `Text` | JSON array of top SHAP `ReasonItem` dicts |
| `status` | `String(32)` | Indexed: `PENDING_REVIEW`, `ACTIONED`, or `AUTO_APPROVED` |
| `last_action_taken` | `String(64)` | Nullable indexed latest intervention code (`ActionCode`) |
| `last_action_by` | `String(64)` | Nullable operator name for latest action |
| `last_action_notes` | `Text` | Nullable audit notes for latest action |
| `last_action_at` | `DateTime(tz=True)` | Nullable UTC timestamp of latest intervention |

### `ops_actions`
| Column | Type | Constraints / Notes |
| :--- | :--- | :--- |
| `id` | `Integer` | Primary key, auto-increment |
| `order_id` | `String(64)` | Foreign key -> `scored_orders.order_id`, indexed |
| `action_taken` | `String(64)` | Operator mitigation recorded (`COURIER_UPGRADED`, etc.) |
| `operator_name` | `String(64)` | Acting warehouse/ops user (`default="Ops_Manager"`) |
| `notes` | `Text` | Optional operator audit remarks |
| `created_at` | `DateTime(tz=True)` | UTC action timestamp |

---

## 5. Background Alert Scheduler (`api/scheduler.py`)

During FastAPI lifespan startup, `create_scheduler()` registers a `BackgroundScheduler` (`UTC`) executing `scan_unreviewed_high_risk_orders()` every `60` minutes:
1. Queries `scored_orders` where `risk_tier == "HIGH"` and `status == "PENDING_REVIEW"`, sorted by descending `risk_score`.
2. Sums `expected_loss_inr` across pending orders and builds a digest containing `pending_high_risk_count`, `total_expected_loss_inr`, and `top_order_ids[:10]`.
3. Logs a structured warning (`OPS ALERT`) and, when `ALERT_WEBHOOK_URL` is configured, posts the JSON digest via `httpx.post(..., timeout=5.0)` with resilient HTTP error handling.

---

## 6. Anti-Leakage Guardrails (4-Layer Defense)

| Boundary | Enforcement Mechanism | Behavior on Violation |
| :--- | :--- | :--- |
| **1. Raw Ingestion** | `assert_no_leakage()` in `src/data/validator.py` | Raises `ValueError` if `order_approved_at`, delivery timestamps, or review columns survive ingestion |
| **2. Feature Transform** | `OrderRiskFeaturePipeline.transform()` in `src/features/pipeline.py` | Raises `ValueError` if any forbidden column is passed in DataFrame inputs |
| **3. Single-Order API** | `OrderScoreRequest.block_forbidden_leakage_fields` (`api/schemas.py`) | Rejects request with HTTP `422 Unprocessable Entity` |
| **4. Batch CSV API** | `audit_manifest_csv()` in `api/routers/scoring.py` | Rejects uploaded CSV containing forbidden columns with HTTP `422` |

---

## 7. Indian D2C COD/RTO Migration Notes

To deploy this blueprint against Indian D2C logistics telemetry (e.g., Shiprocket / Delhivery / Bluedart):
- Swap Brazil 5-digit ZIP centroids and bounding box in `src/data/build_dataset.py` for 6-digit Indian PIN code coordinates (`[6, 37] x [68, 98]`) and metro/non-metro zone flags.
- Add `payment_mode` (`COD` vs `PREPAID`), `buyer_rto_rate`, and `ndr_count` to `OrderRiskFeaturePipeline`, differentiating RTO reverse-freight losses on COD orders (`~₹450+`) from prepaid SLA breach concessions.
- Point `DATABASE_URL` in `.env` to managed PostgreSQL and retrain weekly via `make train` to absorb carrier SLA policy shifts.
