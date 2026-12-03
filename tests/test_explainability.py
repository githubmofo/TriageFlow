"""Unit tests for SHAP business reason mapping and INR operational decisions."""

from __future__ import annotations

from pathlib import Path

import pandas as pd

from src.data.validator import load_config
from src.explain.business_mapper import OrderRiskExplainer


def test_explainer_initializes_and_caches_artifact() -> None:
    cfg = load_config("configs/config.yaml")
    explainer_path = Path(cfg["paths"]["explainer_artifact"])

    explainer = OrderRiskExplainer(
        bundle_path=cfg["paths"]["model_artifact"],
        explainer_path=str(explainer_path),
    )
    assert explainer_path.is_file()
    assert len(explainer.feature_names) == 23


def test_explain_single_outputs_deduplicated_reasons_and_valid_bounds() -> None:
    cfg = load_config("configs/config.yaml")
    explainer = OrderRiskExplainer(
        bundle_path=cfg["paths"]["model_artifact"],
        explainer_path=cfg["paths"]["explainer_artifact"],
    )

    sample_order = {
        "order_id": "ord_explain_001",
        "seller_id": "unseen_seller",
        "seller_state": "SP",
        "customer_state": "AM",
        "primary_category": "electronics",
        "order_purchase_timestamp": "2026-11-20 15:00:00",
        "order_estimated_delivery_date": "2026-11-24 15:00:00",
        "seller_lat": -23.5505,
        "seller_lng": -46.6333,
        "cust_lat": -3.1190,
        "cust_lng": -60.0217,
        "item_count": 2,
        "total_price": 3500.0,
        "total_freight": 95.0,
        "total_weight_g": 12000.0,
        "total_volume_cm3": 60000.0,
    }
    res = explainer.explain_single(sample_order, top_k=3)

    expected_keys = {
        "order_id",
        "risk_score",
        "risk_pct",
        "risk_tier",
        "action_code",
        "action_label",
        "expected_loss_inr",
        "expected_net_savings_inr",
        "reasons",
    }
    assert expected_keys.issubset(res.keys())
    assert 0.0 <= res["risk_score"] <= 1.0
    assert res["risk_tier"] in {"HIGH", "MEDIUM", "LOW"}
    assert len(res["reasons"]) <= 3

    labels = [r["label"] for r in res["reasons"]]
    assert len(labels) == len(set(labels)), f"Duplicate business labels found: {labels}"


def test_economically_rational_action_selection() -> None:
    cfg = load_config("configs/config.yaml")
    explainer = OrderRiskExplainer(
        bundle_path=cfg["paths"]["model_artifact"],
        explainer_path=cfg["paths"]["explainer_artifact"],
    )

    manifest_df = pd.read_csv("data/samples/sample_manifest_100.csv")
    assert len(manifest_df) == 100
    assert "is_late" not in manifest_df.columns

    batch_decisions = explainer.explain_batch(manifest_df)
    highest_idx = max(
        range(len(batch_decisions)),
        key=lambda i: batch_decisions[i]["risk_score"],
    )
    high_risk_order = manifest_df.iloc[highest_idx].to_dict()
    high_risk_order["total_price"] = 4000.0

    high_res = explainer.explain_single(high_risk_order)
    assert high_res["risk_tier"] == "HIGH"
    assert high_res["action_code"] == "UPGRADE_COURIER"
    assert high_res["expected_net_savings_inr"] > 0.0

    low_risk_order = {
        "order_id": "ord_low_safe",
        "seller_id": "unseen_safe_seller",
        "seller_state": "SP",
        "customer_state": "SP",
        "primary_category": "health_beauty",
        "order_purchase_timestamp": "2026-05-12 10:00:00",
        "order_estimated_delivery_date": "2026-06-05 10:00:00",
        "seller_lat": -23.5505,
        "seller_lng": -46.6333,
        "cust_lat": -23.5505,
        "cust_lng": -46.6333,
        "item_count": 1,
        "total_price": 120.0,
        "total_freight": 12.0,
        "total_weight_g": 300.0,
        "total_volume_cm3": 1000.0,
    }
    low_res = explainer.explain_single(low_risk_order)
    assert low_res["risk_tier"] == "LOW"
    assert low_res["action_code"] == "AUTO_DISPATCH"
    assert low_res["expected_net_savings_inr"] >= 0.0
