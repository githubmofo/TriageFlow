# REST API Contract (`TriageFlow` v1.0.0)

Base URL (Local): `http://127.0.0.1:8000`  
Base URL (Docker Compose UI network): `http://api:8000`  
Interactive OpenAPI / Swagger UI: `GET /docs`

---

## Endpoint Summary

| Method | Path | Summary | Error Codes |
| :--- | :--- | :--- | :--- |
| `GET` | `/health` | Service liveness probe | — |
| `POST` | `/v1/score-order` | Score single pre-dispatch order JSON | `422` (validation / leakage field) |
| `POST` | `/v1/audit-manifest` | Batch-score uploaded CSV manifest | `422` (empty / malformed / missing cols / leakage) |
| `POST` | `/v1/demo/reset-seed` | Clear & re-seed 100 clean `sample_manifest_100.csv` orders | `404` (sample CSV missing) |
| `GET` | `/v1/triage-queue` | Query prioritized orders (`risk_tier`, `status`, `action_taken`) | `422` |
| `POST` | `/v1/log-action` | Record validated `ActionCode` & update order status/`last_action_*` | `404` (`order_id` not found), `422` |
| `GET` | `/v1/dashboard-summary` | Aggregate live DB KPIs + `model_card.json` | — |
| `GET` | `/v1/scorecards` | Top 15 delay sellers (with modal `seller_state`) & Top 15 corridors | `503` (missing `orders_master.parquet`) |
| `POST` | `/v1/simulate-policy` | Simulate holdout courier upgrade ROI rules | `422`, `503` (missing `orders_master.parquet`) |

---

## 1. `GET /health`

Liveness check used by Docker `HEALTHCHECK` and Streamlit sidebar status.

**Response (`200 OK`):**
```json
{
  "status": "healthy"
}
```

---

## 2. `POST /v1/score-order`

Scores one pre-dispatch order, extracts up to `3` positive SHAP reasons, selects an INR-rational operational action, and persists the record to `scored_orders` (idempotent upsert by `order_id`; preserves existing `ACTIONED` status).

### Request Schema (`OrderScoreRequest`)
| Field | Type | Required | Constraints / Notes |
| :--- | :--- | :---: | :--- |
| `order_id` | `string` | Yes | `1..64` chars |
| `order_purchase_timestamp` | `datetime` (ISO 8601) | Yes | Order creation timestamp |
| `order_estimated_delivery_date` | `datetime` (ISO 8601) | Yes | Promised customer delivery ETA |
| `item_count` | `integer` | No | Default `1`, `>= 1` |
| `total_price` | `float` | Yes | `> 0` |
| `total_freight` | `float` | Yes | `>= 0` |
| `total_weight_g` | `float \| null` | No | `>= 0` |
| `total_volume_cm3` | `float \| null` | No | `>= 0` |
| `seller_id` | `string` | Yes | `1..64` chars |
| `primary_category` | `string \| null` | No | Max `128` chars |
| `customer_state` / `seller_state` | `string` | Yes | `2..8` chars (e.g., `"SP"`, `"AM"`) |
| `cust_lat`, `cust_lng`, `seller_lat`, `seller_lng` | `float \| null` | No | Coordinates for Haversine distance |
| `distance_km` | `float \| null` | No | `>= 0` optional precomputed distance |

> **Anti-Leakage Rule (`422`):** Extra non-forbidden OMS metadata is allowed (`extra="allow"`), while `order_approved_at`, `order_delivered_carrier_date`, `order_delivered_customer_date`, `review_score`, `review_comment_message`, `order_status`, and `is_late` trigger HTTP `422 Unprocessable Entity`.

### Example `curl` & Python `httpx`
```bash
curl -X POST http://127.0.0.1:8000/v1/score-order \
  -H "Content-Type: application/json" \
  -d '{
    "order_id": "ord_live_001",
    "order_purchase_timestamp": "2026-11-18T14:30:00",
    "order_estimated_delivery_date": "2026-11-23T14:30:00",
    "item_count": 2,
    "total_price": 2800.0,
    "total_freight": 85.0,
    "total_weight_g": 4500.0,
    "total_volume_cm3": 18000.0,
    "seller_id": "unseen_seller_api",
    "primary_category": "electronics",
    "customer_state": "AM",
    "seller_state": "SP",
    "cust_lat": -3.1190,
    "cust_lng": -60.0217,
    "seller_lat": -23.5505,
    "seller_lng": -46.6333
  }'
```

```python
import httpx

resp = httpx.post(
    "http://127.0.0.1:8000/v1/score-order",
    json={
        "order_id": "ord_live_001",
        "order_purchase_timestamp": "2026-11-18T14:30:00",
        "order_estimated_delivery_date": "2026-11-23T14:30:00",
        "item_count": 2,
        "total_price": 2800.0,
        "total_freight": 85.0,
        "total_weight_g": 4500.0,
        "total_volume_cm3": 18000.0,
        "seller_id": "unseen_seller_api",
        "primary_category": "electronics",
        "customer_state": "AM",
        "seller_state": "SP",
        "cust_lat": -3.1190,
        "cust_lng": -60.0217,
        "seller_lat": -23.5505,
        "seller_lng": -46.6333,
    },
    timeout=15.0,
)
resp.raise_for_status()
print(resp.json())
```

**Response (`200 OK` — `OrderScoreResponse`):**
```json
{
  "order_id": "ord_live_001",
  "risk_score": 0.4421,
  "risk_pct": "44.2%",
  "risk_tier": "HIGH",
  "action_code": "UPGRADE_COURIER",
  "action_label": "Upgrade to Express Courier & Priority Dispatch",
  "expected_loss_inr": 309.47,
  "expected_net_savings_inr": 81.16,
  "reasons": [
    {
      "feature": "km_per_sla_day",
      "label": "High required transit speed per SLA day",
      "shap_impact": 0.4821,
      "feature_value": 537.94
    }
  ],
  "persisted": true
}
```

---

## 3. `POST /v1/audit-manifest`

Accepts a `multipart/form-data` CSV upload (`file`), validates required columns (`order_id`, `order_purchase_timestamp`, `order_estimated_delivery_date`, `total_price`, `total_freight`, `seller_id`, `customer_state`, `seller_state`) and rejects leakage columns (`422`), batch-scores all rows, persists them via bulk-prefetched upsert, and returns orders sorted by descending `risk_score`.

```bash
curl -X POST http://127.0.0.1:8000/v1/audit-manifest \
  -F "file=@data/samples/sample_manifest_100.csv"
```

**Response (`200 OK` — `BatchAuditResponse`):**
```json
{
  "total_orders": 100,
  "high_risk_count": 14,
  "medium_risk_count": 21,
  "low_risk_count": 65,
  "total_expected_savings_inr": 1842.6,
  "orders": [ ... ]
}
```

---

## 4. `GET /v1/triage-queue`

Returns up to `200` persisted orders sorted by descending `risk_score`, `scored_at`.

- Query params:
  - `risk_tier`: `"HIGH"`, `"MEDIUM"`, `"LOW"`, or `"ALL"` (default `"ALL"`)
  - `status`: optional (`"PENDING_REVIEW"`, `"ACTIONED"`, `"AUTO_APPROVED"`)
  - `action_taken`: optional (`"ALL"`, `"PENDING_REVIEW"`, or exact intervention code: `"PRIORITY_PACKED"`, `"COURIER_UPGRADED"`, `"CUSTOMER_NOTIFIED"`, `"NO_INTERVENTION_NEEDED"`)

```bash
curl "http://127.0.0.1:8000/v1/triage-queue?risk_tier=HIGH&status=PENDING_REVIEW"
```

**Response (`200 OK` — `TriageQueueResponse`):**
```json
{
  "total_items": 1,
  "items": [
    {
      "order_id": "ord_live_001",
      "scored_at": "2026-12-02T17:45:00Z",
      "seller_id": "unseen_seller_api",
      "seller_state": "SP",
      "customer_state": "AM",
      "primary_category": "electronics",
      "distance_km": 2689.7,
      "promised_sla_days": 5.0,
      "order_value_inr": 2800.0,
      "risk_score": 0.4421,
      "risk_tier": "HIGH",
      "action_code": "UPGRADE_COURIER",
      "action_label": "Upgrade to Express Courier & Priority Dispatch",
      "expected_loss_inr": 309.47,
      "expected_net_savings_inr": 81.16,
      "reasons": [],
      "status": "PENDING_REVIEW",
      "last_action_taken": null,
      "last_action_by": null,
      "last_action_notes": null,
      "last_action_at": null
    }
  ]
}
```

---

## 5. `POST /v1/log-action`

Validates `action_taken` against `ActionCode` (`"PRIORITY_PACKED"`, `"COURIER_UPGRADED"`, `"CUSTOMER_NOTIFIED"`, or `"NO_INTERVENTION_NEEDED"`, rejecting unknown codes with `422`), inserts an intervention audit record into `ops_actions`, and updates `scored_orders` (`status = "ACTIONED"`, `last_action_taken`, `last_action_by`, `last_action_notes`, `last_action_at`). Returns `404 Not Found` if `order_id` does not exist in `scored_orders`.

```bash
curl -X POST http://127.0.0.1:8000/v1/log-action \
  -H "Content-Type: application/json" \
  -d '{
    "order_id": "ord_live_001",
    "action_taken": "COURIER_UPGRADED",
    "operator_name": "Ops_Lead",
    "notes": "Upgraded to air lane before evening pickup"
  }'
```

**Response (`200 OK` — `LogActionResponse`):**
```json
{
  "action_id": 1,
  "order_id": "ord_live_001",
  "action_taken": "COURIER_UPGRADED",
  "operator_name": "Ops_Lead",
  "notes": "Upgraded to air lane before evening pickup",
  "order_status": "ACTIONED",
  "created_at": "2026-12-02T17:48:12Z"
}
```

---

## 6. `GET /v1/dashboard-summary`

Returns aggregate live DB counts, action completion rate (`actioned / (pending_review + actioned)`), INR exposure/savings totals, and full `models/model_card.json` payload.

```bash
curl http://127.0.0.1:8000/v1/dashboard-summary
```

---

## 7. `GET /v1/scorecards`

Aggregates `data/processed/orders_master.parquet` to return network baseline late rate, Top 15 high-delay sellers (`orders >= 25`), and Top 15 bottleneck state-to-state corridors (`orders >= 50`). Returns `503` if the processed dataset is missing.

```bash
curl http://127.0.0.1:8000/v1/scorecards
```

**Response (`200 OK`):**
```json
{
  "global_late_rate": 0.0811,
  "top_risky_sellers": [
    {
      "seller_id": "...",
      "seller_state": "SP",
      "orders": 42,
      "late_orders": 19,
      "late_rate": 0.4524,
      "estimated_loss_inr": 8550.0
    }
  ],
  "top_risky_corridors": [
    {
      "corridor": "SP -> AL",
      "orders": 325,
      "late_orders": 78,
      "late_rate": 0.24,
      "estimated_loss_inr": 35100.0
    }
  ]
}
```

---

## 8. `POST /v1/simulate-policy`

Replays an operational dispatch rule (`distance_km >= distance_cutoff_km` OR `total_weight_g >= weight_cutoff_g`) over the chronological holdout slice (`test_orders`), assuming `65%` express-upgrade mitigation effectiveness.

```bash
curl -X POST http://127.0.0.1:8000/v1/simulate-policy \
  -H "Content-Type: application/json" \
  -d '{
    "distance_cutoff_km": 800.0,
    "weight_cutoff_g": 5000.0,
    "express_upgrade_cost_inr": 120.0,
    "avg_late_loss_inr": 450.0
  }'
```

**Response (`200 OK` — `PolicySimulationResponse`):**
```json
{
  "holdout_orders": 14471,
  "holdout_late_orders": 957,
  "baseline_holdout_loss_inr": 430650.0,
  "orders_impacted": 3912,
  "true_late_captured": 250,
  "late_deliveries_prevented": 162.5,
  "added_freight_spend_inr": 469440.0,
  "gross_loss_prevented_inr": 73125.0,
  "net_inr_savings": -396315.0
}
```
*(Numeric example illustrates schema shape; exact simulation output depends on the threshold inputs and `orders_master.parquet` holdout slice.)*

---

## 9. `POST /v1/demo/reset-seed`

Deletes any existing `ops_actions` and `scored_orders` records matching `order_id`s in `data/samples/sample_manifest_100.csv`, resets intervention fields cleanly, and batch-scores and persists all `100` rows in `PENDING_REVIEW` / `AUTO_APPROVED` state. Returns `404` if `sample_manifest_100.csv` is not found.

```bash
curl -X POST http://127.0.0.1:8000/v1/demo/reset-seed
```

**Response (`200 OK` — `DemoResetSeedResponse`):**
```json
{
  "status": "reset_complete",
  "seeded_count": 100,
  "high_risk_count": 15,
  "medium_risk_count": 20
}
```
