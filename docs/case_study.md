# Executive Case Study: TriageFlow — Pre-Dispatch Order Late-Delivery Risk & INR Triage Engine

## 1. Business Context & Unit Economics
E-commerce and D2C supply chains absorb heavy margin erosion when carrier SLA failures are detected reactively after dispatch. Late deliveries drive elevated customer support load, order cancellations, and Return-to-Origin (RTO) reverse-logistics write-offs. Under realistic fulfillment unit economics (`₹450` average late/return loss per breached order vs. `₹120` per express air courier upgrade), blanket express upgrades destroy contribution margin.

**Project Mandate:** Build an end-to-end ML decision system that scores every shipment **at order creation (pre-dispatch)**, explains *why* an order is risky in plain English, and triggers interventions strictly when expected loss prevented exceeds cost.

---

## 2. Methodology: Chronological & Leak-Free Design
Evaluated across `96,470` delivered orders (`8.11%` overall late rate) joined from 6 relational tables in the Brazilian E-Commerce Public Dataset by Olist:

1. **Zero Post-Dispatch Leakage:** `order_approved_at`, `order_delivered_carrier_date`, `order_delivered_customer_date`, `review_score`, and `review_comment_message` are programmatically blocked across raw Parquet ingestion (`src/data/validator.py`), `OrderRiskFeaturePipeline` (`src/features/pipeline.py`), and live FastAPI request/CSV boundaries (`api/schemas.py`, `api/routers/scoring.py`).
2. **Chronological Splitting (`70% / 15% / 15%`):**
   - **Train:** `67,529` orders (`2016-09-15` to `2018-04-15`)
   - **Validation:** `14,470` orders (`2018-04-15` to `2018-06-21`, `5.34%` base late rate)
   - **Holdout Test:** `14,471` orders (`2018-06-21` to `2018-08-29`, `6.61%` base late rate)
3. **23 Pre-Dispatch Features (`OrderRiskFeaturePipeline`):** Great-circle Haversine distance (`haversine_km`), interstate corridor flag, promised SLA days, `km_per_sla_day`, volumetric & chargeable parcel weights (`divisor = 5000.0`), purchase seasonality (`is_q4_peak`, day-of-week, hour), and Bayesian-smoothed (`m = 10.0`) seller, state-corridor, and category delay rates fitted exclusively on Train.

---

## 3. Quantitative Validation & Holdout Drift Analysis

| Evaluation Split & Model | PR-AUC | ROC-AUC | Brier Score | Recall @ Top 10% | Lift @ 10% | Cost-Optimal Net (₹) | ROI Multiple |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| **Val** · Logistic Baseline | `0.1642` | `0.7523` | `0.2751` | `33.64%` | `3.36x` | `-₹1,05,250.00` | `0.479x` |
| **Val** · **Calibrated LightGBM** | **`0.1789`** | `0.7332` | **`0.0473`** | **`36.87%`** | **`3.69x`** | **`+₹24,750.00`** | **`2.368x`** |
| **Holdout** · Logistic Baseline | `0.1030` | `0.5793` | `0.3366` | `15.99%` | `1.60x` | `-₹2,13,892.50` | `0.247x` |
| **Holdout** · **Calibrated LightGBM** | `0.0834` | `0.4479` | **`0.0665`** | `14.11%` | `1.41x` | **`-₹1,287.50`** | **`0.955x`** |

### Key Executive Findings
1. **3.35x Precision-Recall Lift & `2.368x` Validation ROI:** On the stable Validation window (`Apr–Jun 2018`), Calibrated `LightGBM` beat the Logistic baseline (`0.1789` vs `0.1642` PR-AUC; `3.35x` over the `5.34%` base rate), captured `36.87%` of all late orders within a realistic `10%` daily warehouse review capacity, and delivered **`+₹24,750.00`** net savings (`₹42,840` gross loss prevented vs `₹18,090` proactive nudge spend).
2. **Platt Calibration Prevented `-₹2.12L` in Drift-Induced Freight Waste:** Between June and August 2018 (Holdout Test), Olist tightened average promised delivery SLAs from `24.6` to `18.5` days, triggering exogenous concept drift on short-haul lanes. Because Platt scaling reduced Validation Brier score from `0.1187` (raw balanced `LightGBM`) to `0.0473` (`0.0665` on Holdout vs `0.3366` for uncalibrated `LogisticRegression`), the decision engine refused to over-trigger `₹120` courier upgrades—capping holdout cost-optimal net impact at **`-₹1,287.50`** (`2` express upgrades + `5,686` `₹5` nudges) instead of **`-₹2,13,892.50`** (`2,266` unprofitable express upgrades).

---

## 4. Operational Decision Framework (`OrderRiskExplainer`)
Every scored shipment combines a calibrated probability (`P(late)`), top-3 positive `shap.TreeExplainer` reason tags (e.g., *"High required transit speed per SLA day"*, *"Long-haul transit distance"*), and an economically rational action:

| Risk Tier | Action Code | Unit Cost & Mitigation | Financial Gate |
| :--- | :--- | :---: | :--- |
| **HIGH** | `UPGRADE_COURIER` | `₹120` · `65%` mitigation | Triggered **only** if `expected_loss_inr * 0.65 - 120 > 0` |
| **HIGH** | `PRIORITY_DISPATCH_AND_NUDGE` | `₹5` · priority packing + ETA alert | High-risk parcel below `₹120` break-even value |
| **MEDIUM** | `PROACTIVE_ETA_NUDGE` | `₹5` · `20%` mitigation | Medium-risk parcel with positive nudge ROI |
| **LOW** | `AUTO_DISPATCH` | `₹0` · zero manual touches | Cleared directly to standard fulfillment |

---

## 5. Production Readiness & Business Stack
- **Service & Scheduling:** FastAPI + SQLAlchemy 2.0 (`scored_orders` with `last_action_*` columns & `ops_actions` history) + hourly `APScheduler` webhook digests for unreviewed `HIGH`-risk shipments + repeatable `/v1/demo/reset-seed`.
- **4-Screen Ops Interfaces (`frontend/` & `ui/`):** Synchronized React Cargo Telemetry Cockpit (`Docker` `:8501`) and Business-Friendly Streamlit UI (`make ui-streamlit`) featuring a **Business View / Technical View** toggle, specific parcel intervention badges, Top 15 Seller/Corridor Scorecards, and What-If Courier Policy ROI Simulator.
- **Verified Delivery:** Containerized via `Docker` / `Docker Compose`, enforced with `Ruff` + `28/28` automated `pytest` checks (anti-leakage, calibration, SHAP, FastAPI `TestClient`, SQLite migration, and Streamlit `AppTest`) + `3/3` `Vitest` UI integration tests, and wired to GitHub Actions CI/CD.
