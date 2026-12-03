"""FastAPI integration tests using an isolated temporary SQLite database."""

from __future__ import annotations

import time
from collections.abc import Generator
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import inspect, text
from sqlalchemy.orm import Session, sessionmaker

from api.main import app
from api.scheduler import scan_unreviewed_high_risk_orders
from src.core import database as db_module
from src.core.database import build_engine, get_db, init_db


@pytest.fixture()
def api_client(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> Generator[tuple[TestClient, sessionmaker[Session]], None, None]:
    """Wire FastAPI TestClient to an isolated temp SQLite database."""
    test_db_url = f"sqlite:///{(tmp_path / 'test_ops_logs.db').as_posix()}"
    test_engine = build_engine(test_db_url)
    testing_session_local = sessionmaker(
        bind=test_engine, autoflush=False, autocommit=False, expire_on_commit=False
    )

    monkeypatch.setattr(db_module, "engine", test_engine)
    monkeypatch.setattr(db_module, "SessionLocal", testing_session_local)

    def _override_get_db() -> Generator[Session, None, None]:
        session = testing_session_local()
        try:
            yield session
        finally:
            session.close()

    app.dependency_overrides[get_db] = _override_get_db
    with TestClient(app) as client:
        yield client, testing_session_local

    app.dependency_overrides.clear()
    test_engine.dispose()


def test_health_endpoint(
    api_client: tuple[TestClient, sessionmaker[Session]],
) -> None:
    client, _ = api_client
    resp = client.get("/health")
    assert resp.status_code == 200
    assert resp.json() == {"status": "healthy"}


def test_score_order_latency_persistence_and_leakage_rejection(
    api_client: tuple[TestClient, sessionmaker[Session]],
) -> None:
    client, _ = api_client
    payload = {
        "order_id": "api_ord_001",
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
    }

    t0 = time.perf_counter()
    resp = client.post("/v1/score-order", json=payload)
    elapsed_ms = (time.perf_counter() - t0) * 1000.0

    assert resp.status_code == 200
    assert elapsed_ms < 500.0
    body = resp.json()
    assert body["order_id"] == "api_ord_001"
    assert body["persisted"] is True
    assert 0.0 <= body["risk_score"] <= 1.0
    assert body["risk_tier"] in {"HIGH", "MEDIUM", "LOW"}

    leaked = dict(payload)
    leaked["order_delivered_customer_date"] = "2026-11-26T10:00:00"
    bad_resp = client.post("/v1/score-order", json=leaked)
    assert bad_resp.status_code == 422


def test_audit_manifest_100_rows_sorted_descending(
    api_client: tuple[TestClient, sessionmaker[Session]],
) -> None:
    client, session_factory = api_client
    manifest_path = Path("data/samples/sample_manifest_100.csv")
    csv_bytes = manifest_path.read_bytes()

    resp = client.post(
        "/v1/audit-manifest",
        files={"file": ("sample_manifest_100.csv", csv_bytes, "text/csv")},
    )
    assert resp.status_code == 200
    body = resp.json()
    assert body["total_orders"] == 100
    assert len(body["orders"]) == 100

    scores = [item["risk_score"] for item in body["orders"]]
    assert scores == sorted(scores, reverse=True)

    # Verify scheduler detects pending HIGH-risk orders in the isolated test DB
    alert_summary = scan_unreviewed_high_risk_orders(session_factory=session_factory)
    assert alert_summary["pending_high_risk_count"] == body["high_risk_count"]


def test_log_action_triage_queue_and_dashboard_summary(
    api_client: tuple[TestClient, sessionmaker[Session]],
) -> None:
    client, _ = api_client
    manifest_bytes = Path("data/samples/sample_manifest_100.csv").read_bytes()
    audit_resp = client.post(
        "/v1/audit-manifest",
        files={"file": ("sample_manifest_100.csv", manifest_bytes, "text/csv")},
    )
    assert audit_resp.status_code == 200
    top_order_id = audit_resp.json()["orders"][0]["order_id"]

    queue_resp = client.get("/v1/triage-queue", params={"risk_tier": "ALL"})
    assert queue_resp.status_code == 200
    assert queue_resp.json()["total_items"] == 100

    bad_action = client.post(
        "/v1/log-action",
        json={
            "order_id": top_order_id,
            "action_taken": "UNKNOWN_ACTION",
            "operator_name": "Ops_Lead",
        },
    )
    assert bad_action.status_code == 422

    action_resp = client.post(
        "/v1/log-action",
        json={
            "order_id": top_order_id,
            "action_taken": "COURIER_UPGRADED",
            "operator_name": "Ops_Lead",
            "notes": "Upgraded to air lane in integration test",
        },
    )
    assert action_resp.status_code == 200
    assert action_resp.json()["order_status"] == "ACTIONED"

    filtered_queue = client.get(
        "/v1/triage-queue",
        params={"risk_tier": "ALL", "action_taken": "COURIER_UPGRADED"},
    )
    assert filtered_queue.status_code == 200
    matched = filtered_queue.json()["items"]
    assert any(
        item["order_id"] == top_order_id
        and item["last_action_taken"] == "COURIER_UPGRADED"
        and item["last_action_by"] == "Ops_Lead"
        and item["last_action_notes"] == "Upgraded to air lane in integration test"
        and item["last_action_at"] is not None
        for item in matched
    )

    summary_resp = client.get("/v1/dashboard-summary")
    assert summary_resp.status_code == 200
    summary = summary_resp.json()
    assert summary["total_scored_orders"] == 100
    assert summary["actioned_count"] == 1
    assert summary["action_completion_rate"] > 0.0
    assert "validation_metrics" in summary["model_card"]


def test_scorecards_and_simulate_policy(
    api_client: tuple[TestClient, sessionmaker[Session]],
) -> None:
    client, _ = api_client
    sc_resp = client.get("/v1/scorecards")
    assert sc_resp.status_code == 200
    sc = sc_resp.json()
    assert len(sc["top_risky_sellers"]) == 15
    assert len(sc["top_risky_corridors"]) == 15

    sim_resp = client.post(
        "/v1/simulate-policy",
        json={
            "distance_cutoff_km": 800.0,
            "weight_cutoff_g": 5000.0,
            "express_upgrade_cost_inr": 120.0,
            "avg_late_loss_inr": 450.0,
        },
    )
    assert sim_resp.status_code == 200
    sim = sim_resp.json()
    assert sim["holdout_orders"] > 0
    assert sim["orders_impacted"] >= 0
    assert "net_inr_savings" in sim


def test_demo_reset_seed_and_legacy_sqlite_migration(
    api_client: tuple[TestClient, sessionmaker[Session]],
    tmp_path: Path,
) -> None:
    client, _ = api_client
    first_seed = client.post("/v1/demo/reset-seed")
    assert first_seed.status_code == 200
    seed_body = first_seed.json()
    assert seed_body["status"] == "reset_complete"
    assert seed_body["seeded_count"] == 100

    top_id = client.get("/v1/triage-queue", params={"risk_tier": "ALL"}).json()["items"][0][
        "order_id"
    ]
    assert (
        client.post(
            "/v1/log-action",
            json={
                "order_id": top_id,
                "action_taken": "PRIORITY_PACKED",
                "operator_name": "Shift_Lead",
            },
        ).status_code
        == 200
    )

    reset_again = client.post("/v1/demo/reset-seed")
    assert reset_again.status_code == 200
    assert reset_again.json()["seeded_count"] == 100
    refreshed = client.get(
        "/v1/triage-queue", params={"risk_tier": "ALL", "action_taken": "PRIORITY_PACKED"}
    ).json()
    assert refreshed["total_items"] == 0

    # Verify init_db adds new columns cleanly onto a legacy DB missing them
    legacy_url = f"sqlite:///{(tmp_path / 'legacy_ops.db').as_posix()}"
    legacy_engine = build_engine(legacy_url)
    with legacy_engine.begin() as conn:
        conn.execute(
            text(
                "CREATE TABLE scored_orders ("
                "id INTEGER PRIMARY KEY AUTOINCREMENT, "
                "order_id VARCHAR(64) NOT NULL UNIQUE, "
                "scored_at DATETIME NOT NULL, "
                "seller_id VARCHAR(64) NOT NULL, "
                "seller_state VARCHAR(8) NOT NULL, "
                "customer_state VARCHAR(8) NOT NULL, "
                "primary_category VARCHAR(128), "
                "distance_km FLOAT, "
                "promised_sla_days FLOAT, "
                "order_value_inr FLOAT NOT NULL, "
                "risk_score FLOAT NOT NULL, "
                "risk_tier VARCHAR(16) NOT NULL, "
                "action_code VARCHAR(64) NOT NULL, "
                "action_label VARCHAR(255) NOT NULL, "
                "expected_loss_inr FLOAT NOT NULL, "
                "expected_net_savings_inr FLOAT NOT NULL, "
                "reasons_json TEXT NOT NULL, "
                "status VARCHAR(32) NOT NULL)"
            )
        )
    init_db(legacy_engine)
    cols = {col["name"] for col in inspect(legacy_engine).get_columns("scored_orders")}
    assert {
        "last_action_taken",
        "last_action_by",
        "last_action_notes",
        "last_action_at",
    }.issubset(cols)
    legacy_engine.dispose()


def test_security_headers_honeypot_rate_limit_and_telemetry(
    api_client: tuple[TestClient, sessionmaker[Session]],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from api.security import reset_rate_limiter

    reset_rate_limiter()
    client, _ = api_client

    health = client.get("/health")
    assert health.status_code == 200
    assert health.headers["x-content-type-options"] == "nosniff"
    assert health.headers["x-frame-options"] == "DENY"
    assert "referrer-policy" in health.headers

    # Honeypot rejection (422)
    spam = client.post(
        "/v1/score-order",
        json={
            "order_id": "spam_001",
            "order_purchase_timestamp": "2026-11-18T14:30:00",
            "order_estimated_delivery_date": "2026-11-23T14:30:00",
            "item_count": 1,
            "total_price": 500.0,
            "total_freight": 40.0,
            "seller_id": "seller_a",
            "customer_state": "RJ",
            "seller_state": "SP",
            "website": "https://spam-bot.invalid",
        },
    )
    assert spam.status_code == 422

    # Telemetry page view + conversion funnel aggregation
    ev1 = client.post(
        "/v1/telemetry/event",
        json={"event_name": "page_view", "page_path": "/", "session_id": "sess_abc_1"},
    )
    ev2 = client.post(
        "/v1/telemetry/event",
        json={"event_name": "order_scored", "page_path": "/triage", "session_id": "sess_abc_1"},
    )
    assert ev1.status_code == 200 and ev2.status_code == 200
    funnel = client.get("/v1/telemetry/funnel")
    assert funnel.status_code == 200
    fdata = funnel.json()
    assert fdata["total_events"] == 2
    assert fdata["unique_sessions"] == 1
    assert fdata["conversion_rate_pct"] == 100.0

    # Rate limit triggers HTTP 429 cleanly
    monkeypatch.setenv("RATE_LIMIT_MAX_POSTS", "2")
    reset_rate_limiter()
    payload = {
        "order_id": "rl_1",
        "order_purchase_timestamp": "2026-11-18T14:30:00",
        "order_estimated_delivery_date": "2026-11-23T14:30:00",
        "item_count": 1,
        "total_price": 500.0,
        "total_freight": 40.0,
        "seller_id": "seller_a",
        "customer_state": "RJ",
        "seller_state": "SP",
    }
    assert client.post("/v1/score-order", json=payload).status_code == 200
    assert client.post("/v1/score-order", json={**payload, "order_id": "rl_2"}).status_code == 200
    limited = client.post("/v1/score-order", json={**payload, "order_id": "rl_3"})
    assert limited.status_code == 429
    assert "retry-after" in limited.headers
    reset_rate_limiter()
