"""Artifact, probability bounds, and benchmark sanity tests for Step 4 outputs."""

from __future__ import annotations

import json
from pathlib import Path

import joblib
import numpy as np
import pandas as pd

from src.data.validator import load_config


def test_model_artifacts_exist() -> None:
    cfg = load_config("configs/config.yaml")
    assert Path(cfg["paths"]["model_artifact"]).is_file()
    assert Path(cfg["paths"]["model_card"]).is_file()


def test_saved_bundle_scores_two_orders_within_bounds() -> None:
    cfg = load_config("configs/config.yaml")
    bundle = joblib.load(cfg["paths"]["model_artifact"])

    sample_orders = pd.DataFrame(
        [
            {
                "order_id": "test_ord_high",
                "seller_id": "unseen_seller_1",
                "seller_state": "SP",
                "customer_state": "AM",
                "primary_category": "electronics",
                "order_purchase_timestamp": "2026-11-18 14:00:00",
                "order_estimated_delivery_date": "2026-11-23 14:00:00",
                "seller_lat": -23.5505,
                "seller_lng": -46.6333,
                "cust_lat": -3.1190,
                "cust_lng": -60.0217,
                "item_count": 2,
                "total_price": 450.0,
                "total_freight": 75.0,
                "total_weight_g": 3200.0,
                "total_volume_cm3": 15000.0,
            },
            {
                "order_id": "test_ord_low",
                "seller_id": "unseen_seller_2",
                "seller_state": "SP",
                "customer_state": "SP",
                "primary_category": "health_beauty",
                "order_purchase_timestamp": "2026-05-10 10:00:00",
                "order_estimated_delivery_date": "2026-05-28 10:00:00",
                "seller_lat": -23.5505,
                "seller_lng": -46.6333,
                "cust_lat": -23.5505,
                "cust_lng": -46.6333,
                "item_count": 1,
                "total_price": 120.0,
                "total_freight": 15.0,
                "total_weight_g": 350.0,
                "total_volume_cm3": 1200.0,
            },
        ]
    )

    X_feat = bundle["feature_pipeline"].transform(sample_orders)
    assert list(X_feat.columns) == bundle["feature_names"]
    assert not X_feat.isna().any().any()

    raw_probs = bundle["raw_model"].predict_proba(X_feat)[:, 1]
    cal_probs = bundle["calibrator"].predict_proba(raw_probs.reshape(-1, 1))[:, 1]

    assert len(cal_probs) == 2
    assert np.all(np.isfinite(cal_probs))
    assert np.all((cal_probs >= 0.0) & (cal_probs <= 1.0))

    thresholds = bundle["thresholds"]
    assert thresholds["high_risk_threshold"] > thresholds["medium_risk_threshold"]


def test_model_card_pr_auc_exceeds_baselines() -> None:
    cfg = load_config("configs/config.yaml")
    with Path(cfg["paths"]["model_card"]).open("r", encoding="utf-8") as fh:
        card = json.load(fh)

    val_lr = card["validation_metrics"]["logistic_baseline"]
    val_lgb = card["validation_metrics"]["calibrated_lightgbm"]
    test_lgb = card["test_metrics"]["calibrated_lightgbm"]

    assert val_lgb["pr_auc"] > val_lgb["base_late_rate"]
    assert val_lgb["pr_auc"] > val_lr["pr_auc"]
    assert test_lgb["pr_auc"] > test_lgb["base_late_rate"]
