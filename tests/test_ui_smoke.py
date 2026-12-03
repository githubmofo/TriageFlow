"""Unit and Streamlit AppTest smoke tests for the 4-screen Order Risk UI."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import httpx
import pytest
from streamlit.testing.v1 import AppTest

from ui.api_client import APIClientError, OrderRiskAPIClient
from ui.components.kpi_cards import format_inr
from ui.components.risk_badges import (
    format_reason_pills,
    humanize_action_code,
    render_action_badge,
    render_risk_badge,
)

PROJECT_ROOT = Path(__file__).resolve().parents[1]


def test_format_inr_indian_grouping() -> None:
    """format_inr applies Indian numbering system grouping cleanly."""
    assert format_inr(0) == "₹0"
    assert format_inr(450) == "₹450"
    assert format_inr(12500) == "₹12,500"
    assert format_inr(124500) == "₹1,24,500"
    assert format_inr(1234567) == "₹12,34,567"
    assert format_inr(-450) == "-₹450"


def test_risk_badges_and_reason_pills() -> None:
    """Traffic-light badges and SHAP pills support Business View labels & Technical View numbers."""
    badge = render_risk_badge("HIGH", "62.5%")
    assert "HIGH RISK" in badge
    assert "62.5%" in badge

    low_badge = render_risk_badge("LOW")
    assert "LOW RISK" in low_badge

    empty_pills = format_reason_pills([])
    assert "favor on-time delivery" in empty_pills

    sample_reasons = [
        {"feature": "distance_km", "label": "Long-distance route <script>", "shap_impact": 0.72},
        {"feature": "promised_sla_days", "label": "Tight SLA", "shap_impact": 0.35},
    ]
    biz_pills = format_reason_pills(sample_reasons, technical_view=False)
    assert "&lt;script&gt;" in biz_pills
    assert "Major Factor" in biz_pills
    assert "Contributing Factor" in biz_pills
    assert "+0.72" not in biz_pills

    tech_pills = format_reason_pills(sample_reasons, technical_view=True)
    assert "(+0.72)" in tech_pills
    assert "(+0.35)" in tech_pills

    assert "⚡ PRIORITY PACKED" in render_action_badge("ACTIONED", "PRIORITY_PACKED")
    assert "🚀 COURIER UPGRADED" in render_action_badge("ACTIONED", "COURIER_UPGRADED")
    assert "💬 CUSTOMER NOTIFIED" in render_action_badge("ACTIONED", "CUSTOMER_NOTIFIED")
    assert "➖ NO INTERVENTION NEEDED" in render_action_badge("ACTIONED", "NO_INTERVENTION_NEEDED")
    assert humanize_action_code("PRIORITY_PACKED") == "Priority Packed"


def test_api_client_error_handling(monkeypatch: pytest.MonkeyPatch) -> None:
    """OrderRiskAPIClient wraps httpx transport errors and HTTP errors in APIClientError."""

    def _raise_connect_error(*args: Any, **kwargs: Any) -> Any:
        raise httpx.ConnectError("connection refused")

    monkeypatch.setattr(httpx.Client, "request", _raise_connect_error)
    client = OrderRiskAPIClient(base_url="http://127.0.0.1:8999")
    with pytest.raises(APIClientError, match="FastAPI backend offline"):
        client.health_check()


def _sample_summary(total_scored: int = 10) -> dict[str, Any]:
    return {
        "total_scored_orders": total_scored,
        "high_risk_count": 2 if total_scored else 0,
        "medium_risk_count": 3 if total_scored else 0,
        "low_risk_count": max(total_scored - 5, 0) if total_scored else 0,
        "pending_review_count": 4 if total_scored else 0,
        "actioned_count": 1 if total_scored else 0,
        "action_completion_rate": 0.2 if total_scored else 0.0,
        "total_expected_loss_inr": 2250.0 if total_scored else 0.0,
        "total_expected_net_savings_inr": 480.0 if total_scored else 0.0,
        "model_card": {
            "validation_metrics": {
                "calibrated_lightgbm": {
                    "pr_auc": 0.1789,
                    "brier_score": 0.0473,
                    "base_late_rate": 0.0534,
                    "recall_at_k": 0.3687,
                    "lift_at_k": 3.69,
                    "inr_impact_cost_optimal": {"net_savings_inr": 24750.0},
                },
                "logistic_baseline": {
                    "inr_impact_cost_optimal": {"net_savings_inr": -105250.0},
                },
            },
            "test_metrics": {"calibrated_lightgbm": {"recall_at_k": 0.1411}},
            "business_inr": {"avg_return_cancellation_loss": 450.0, "proactive_nudge_cost": 5.0},
        },
    }


def _patch_happy_api(monkeypatch: pytest.MonkeyPatch, total_scored: int = 10) -> None:
    monkeypatch.setattr(OrderRiskAPIClient, "health_check", lambda self: {"status": "ok"})
    monkeypatch.setattr(
        OrderRiskAPIClient,
        "get_dashboard_summary",
        lambda self: _sample_summary(total_scored=total_scored),
    )
    monkeypatch.setattr(
        OrderRiskAPIClient,
        "get_triage_queue",
        lambda self, risk_tier="ALL", status=None, action_taken=None: {
            "total_items": 2,
            "items": [
                {
                    "order_id": "ORD-TEST-001",
                    "scored_at": "2026-12-01T10:00:00",
                    "seller_id": "SELL-123456",
                    "seller_state": "SP",
                    "customer_state": "RJ",
                    "primary_category": "bed_bath_table",
                    "distance_km": 420.0,
                    "promised_sla_days": 8.0,
                    "order_value_inr": 650.0,
                    "risk_score": 0.62,
                    "risk_tier": "HIGH",
                    "action_code": "UPGRADE_COURIER",
                    "action_label": "Upgrade to Express Courier",
                    "expected_loss_inr": 279.0,
                    "expected_net_savings_inr": 61.35,
                    "reasons": [
                        {
                            "feature": "distance_km",
                            "label": "Long haul corridor",
                            "shap_impact": 0.75,
                        }
                    ],
                    "status": "PENDING_REVIEW",
                    "last_action_taken": None,
                    "last_action_by": None,
                    "last_action_notes": None,
                    "last_action_at": None,
                },
                {
                    "order_id": "ORD-TEST-002",
                    "scored_at": "2026-12-01T10:05:00",
                    "seller_id": "SELL-123456",
                    "seller_state": "SP",
                    "customer_state": "AM",
                    "primary_category": "electronics",
                    "distance_km": 2650.0,
                    "promised_sla_days": 5.0,
                    "order_value_inr": 2400.0,
                    "risk_score": 0.71,
                    "risk_tier": "HIGH",
                    "action_code": "UPGRADE_COURIER",
                    "action_label": "Upgrade to Express Courier",
                    "expected_loss_inr": 426.0,
                    "expected_net_savings_inr": 156.9,
                    "reasons": [
                        {
                            "feature": "distance_km",
                            "label": "Long haul corridor",
                            "shap_impact": 0.85,
                        }
                    ],
                    "status": "ACTIONED",
                    "last_action_taken": "PRIORITY_PACKED",
                    "last_action_by": "Ops_Lead",
                    "last_action_notes": "Packed early",
                    "last_action_at": "2026-12-01T11:00:00",
                },
            ],
        },
    )
    monkeypatch.setattr(
        OrderRiskAPIClient,
        "get_scorecards",
        lambda self: {
            "global_late_rate": 0.081,
            "top_risky_sellers": [
                {
                    "seller_id": "ede0c0123456",
                    "seller_state": "SP",
                    "orders": 43,
                    "late_orders": 12,
                    "late_rate": 0.279,
                    "estimated_loss_inr": 5400.0,
                }
            ],
            "top_risky_corridors": [
                {
                    "corridor": "SP -> RJ",
                    "orders": 120,
                    "late_orders": 24,
                    "late_rate": 0.20,
                    "estimated_loss_inr": 10800.0,
                }
            ],
        },
    )
    monkeypatch.setattr(
        OrderRiskAPIClient,
        "simulate_policy",
        lambda self, payload: {
            "holdout_orders": 1000,
            "holdout_late_orders": 80,
            "baseline_holdout_loss_inr": 36000.0,
            "orders_impacted": 120,
            "true_late_captured": 30,
            "late_deliveries_prevented": 19.5,
            "added_freight_spend_inr": 14400.0,
            "gross_loss_prevented_inr": 8775.0,
            "net_inr_savings": -5625.0,
        },
    )


def test_screen1_command_center_states(monkeypatch: pytest.MonkeyPatch) -> None:
    """Screen 1 renders cleanly in Business View, Technical View, empty DB, and offline API."""
    _patch_happy_api(monkeypatch, total_scored=10)
    at_populated = AppTest.from_file(str(PROJECT_ROOT / "ui" / "app.py"), default_timeout=15).run()
    assert not at_populated.exception

    # Toggle to Technical View via sidebar radio
    at_tech = at_populated.radio[0].set_value("Technical View").run()
    assert not at_tech.exception

    _patch_happy_api(monkeypatch, total_scored=0)
    at_empty = AppTest.from_file(str(PROJECT_ROOT / "ui" / "app.py"), default_timeout=15).run()
    assert not at_empty.exception

    def _offline(self: OrderRiskAPIClient) -> dict[str, Any]:
        raise APIClientError("Backend offline")

    monkeypatch.setattr(OrderRiskAPIClient, "health_check", _offline)
    at_offline = AppTest.from_file(str(PROJECT_ROOT / "ui" / "app.py"), default_timeout=15).run()
    assert not at_offline.exception
    assert len(at_offline.error) >= 1


@pytest.mark.parametrize(
    "rel_path",
    [
        "ui/pages/1_Live_Order_Triage.py",
        "ui/pages/2_Seller_Route_Scorecard.py",
        "ui/pages/3_What_If_Simulator.py",
    ],
)
def test_subpages_smoke(monkeypatch: pytest.MonkeyPatch, rel_path: str) -> None:
    """Screens 2, 3, and 4 execute cleanly under Streamlit AppTest with zero exceptions."""
    _patch_happy_api(monkeypatch, total_scored=10)
    at = AppTest.from_file(str(PROJECT_ROOT / rel_path), default_timeout=15).run()
    assert not at.exception
