"""Step 1 unit tests for config loading, raw validation, leakage blocking, and ingestion."""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from src.data.build_dataset import build_master_dataset, haversine_km
from src.data.validator import assert_no_leakage, load_config, validate_raw_files
from src.features.pipeline import OrderRiskFeaturePipeline


def test_load_config_has_expected_sections() -> None:
    cfg = load_config("configs/config.yaml")
    assert cfg["paths"]["raw_dir"] == "data/raw"
    assert "order_approved_at" in cfg["data"]["forbidden_leakage_columns"]
    assert cfg["business_inr"]["express_courier_upgrade_cost"] == 120.0


def test_validate_raw_files_raises_on_missing_csv(tmp_path: Path) -> None:
    (tmp_path / "olist_orders_dataset.csv").write_text("order_id\n", encoding="utf-8")
    with pytest.raises(FileNotFoundError, match="olist_sellers_dataset.csv"):
        validate_raw_files(
            tmp_path,
            ["olist_orders_dataset.csv", "olist_sellers_dataset.csv"],
        )


def test_assert_no_leakage_raises_value_error() -> None:
    assert_no_leakage(
        ["order_id", "total_price"], ["order_approved_at", "review_score"]
    )
    with pytest.raises(ValueError, match="order_approved_at"):
        assert_no_leakage(
            ["order_id", "order_approved_at", "review_score"],
            ["order_approved_at", "review_score"],
        )


def test_haversine_km_accuracy_and_nan_preservation() -> None:
    dist = haversine_km(-23.5505, -46.6333, -22.9068, -43.1729)
    assert 345.0 <= float(dist) <= 370.0

    with_nan = haversine_km(
        np.array([-23.55, np.nan]),
        np.array([-46.63, -46.63]),
        np.array([-23.55, -22.90]),
        np.array([-46.63, -43.17]),
    )
    assert np.isclose(with_nan[0], 0.0, atol=1e-6)
    assert np.isnan(with_nan[1])


def test_build_master_dataset_order_grain_and_no_leakage(tmp_path: Path) -> None:
    pd.DataFrame(
        [
            {
                "order_id": "o1",
                "customer_id": "c1",
                "order_status": "delivered",
                "order_purchase_timestamp": "2026-01-02 10:00:00",
                "order_approved_at": "2026-01-02 10:30:00",
                "order_delivered_carrier_date": "2026-01-03 10:00:00",
                "order_delivered_customer_date": "2026-01-12 10:00:00",
                "order_estimated_delivery_date": "2026-01-10 00:00:00",
            },
            {
                "order_id": "o2",
                "customer_id": "c2",
                "order_status": "canceled",
                "order_purchase_timestamp": "2026-01-01 10:00:00",
                "order_approved_at": "2026-01-01 10:30:00",
                "order_delivered_carrier_date": None,
                "order_delivered_customer_date": None,
                "order_estimated_delivery_date": "2026-01-09 00:00:00",
            },
        ]
    ).to_csv(tmp_path / "olist_orders_dataset.csv", index=False)

    # Multi-item order o1 must collapse to 1 row
    pd.DataFrame(
        [
            {
                "order_id": "o1",
                "order_item_id": 1,
                "product_id": "p1",
                "seller_id": "s1",
                "price": 100.0,
                "freight_value": 20.0,
            },
            {
                "order_id": "o1",
                "order_item_id": 2,
                "product_id": "p2",
                "seller_id": "s1",
                "price": 50.0,
                "freight_value": 10.0,
            },
        ]
    ).to_csv(tmp_path / "olist_order_items_dataset.csv", index=False)

    pd.DataFrame(
        [
            {
                "product_id": "p1",
                "product_category_name": "electronics",
                "product_weight_g": 300.0,
                "product_length_cm": 10.0,
                "product_height_cm": 5.0,
                "product_width_cm": 4.0,
            },
            {
                "product_id": "p2",
                "product_category_name": "books",
                "product_weight_g": 200.0,
                "product_length_cm": 10.0,
                "product_height_cm": 2.0,
                "product_width_cm": 5.0,
            },
        ]
    ).to_csv(tmp_path / "olist_products_dataset.csv", index=False)

    pd.DataFrame(
        [
            {
                "customer_id": "c1",
                "customer_zip_code_prefix": "20040",
                "customer_city": "rio",
                "customer_state": "RJ",
            }
        ]
    ).to_csv(tmp_path / "olist_customers_dataset.csv", index=False)

    pd.DataFrame(
        [
            {
                "seller_id": "s1",
                "seller_zip_code_prefix": "01037",
                "seller_city": "sp",
                "seller_state": "SP",
            }
        ]
    ).to_csv(tmp_path / "olist_sellers_dataset.csv", index=False)

    pd.DataFrame(
        [
            {
                "geolocation_zip_code_prefix": "01037",
                "geolocation_lat": -23.5505,
                "geolocation_lng": -46.6333,
            },
            {
                "geolocation_zip_code_prefix": "20040",
                "geolocation_lat": -22.9068,
                "geolocation_lng": -43.1729,
            },
        ]
    ).to_csv(tmp_path / "olist_geolocation_dataset.csv", index=False)

    cfg = {
        "paths": {"raw_dir": str(tmp_path)},
        "data": {
            "required_raw_files": [
                "olist_orders_dataset.csv",
                "olist_order_items_dataset.csv",
                "olist_customers_dataset.csv",
                "olist_sellers_dataset.csv",
                "olist_products_dataset.csv",
                "olist_geolocation_dataset.csv",
            ],
            "forbidden_leakage_columns": [
                "order_approved_at",
                "order_delivered_carrier_date",
                "order_delivered_customer_date",
                "review_score",
                "review_comment_message",
            ],
        },
    }

    df = build_master_dataset(cfg)
    assert len(df) == 1
    assert df.loc[0, "order_id"] == "o1"
    assert df.loc[0, "is_late"] == 1
    assert df.loc[0, "item_count"] == 2
    assert np.isclose(df.loc[0, "total_price"], 150.0)
    assert np.isclose(df.loc[0, "total_freight"], 30.0)
    assert np.isclose(df.loc[0, "total_volume_cm3"], 300.0)
    assert df.loc[0, "is_interstate"] == 1
    assert np.isclose(df.loc[0, "freight_to_price_ratio"], 0.2)
    assert "order_approved_at" not in df.columns


def _sample_orders_frame() -> tuple[pd.DataFrame, np.ndarray]:
    df = pd.DataFrame(
        [
            {
                "order_id": "ord_1",
                "seller_id": "seller_a",
                "seller_state": "SP",
                "customer_state": "RJ",
                "primary_category": "electronics",
                "order_purchase_timestamp": "2026-01-01 10:00:00",
                "order_estimated_delivery_date": "2026-01-08 00:00:00",
                "seller_lat": -23.5505,
                "seller_lng": -46.6333,
                "cust_lat": -22.9068,
                "cust_lng": -43.1729,
                "item_count": 2,
                "total_price": 200.0,
                "total_freight": 40.0,
                "total_weight_g": 1200.0,
                "total_volume_cm3": 10000.0,
            },
            {
                "order_id": "ord_2",
                "seller_id": "seller_a",
                "seller_state": "SP",
                "customer_state": "RJ",
                "primary_category": "electronics",
                "order_purchase_timestamp": "2026-01-03 14:00:00",
                "order_estimated_delivery_date": "2026-01-10 00:00:00",
                "seller_lat": -23.5505,
                "seller_lng": -46.6333,
                "cust_lat": -22.9068,
                "cust_lng": -43.1729,
                "item_count": 1,
                "total_price": 150.0,
                "total_freight": 25.0,
                "total_weight_g": 800.0,
                "total_volume_cm3": 4000.0,
            },
            {
                "order_id": "ord_3",
                "seller_id": "seller_b",
                "seller_state": "MG",
                "customer_state": "MG",
                "primary_category": "books",
                "order_purchase_timestamp": "2026-01-05 18:00:00",
                "order_estimated_delivery_date": "2026-01-12 00:00:00",
                "seller_lat": -19.9167,
                "seller_lng": -43.9345,
                "cust_lat": -19.9167,
                "cust_lng": -43.9345,
                "item_count": 1,
                "total_price": 80.0,
                "total_freight": 12.0,
                "total_weight_g": 400.0,
                "total_volume_cm3": 2000.0,
            },
        ]
    )
    y = np.array([0, 1, 0])
    return df, y


def test_forbidden_columns_raise_value_error() -> None:
    df, y = _sample_orders_frame()
    pipe = OrderRiskFeaturePipeline()

    for bad_col in ("order_delivered_customer_date", "review_score"):
        leaked = df.copy()
        leaked[bad_col] = "2026-01-15"
        with pytest.raises(ValueError, match=bad_col):
            pipe.fit(leaked, y)
        with pytest.raises(ValueError, match=bad_col):
            pipe.fit_transform(leaked, y)

    pipe.fit(df, y)
    leaked_infer = df.copy()
    leaked_infer["review_score"] = 5
    with pytest.raises(ValueError, match="review_score"):
        pipe.transform(leaked_infer)


def test_point_in_time_fit_transform_prevents_future_leakage() -> None:
    df, _ = _sample_orders_frame()
    # Seller A's 1st order is 0, 2nd order is 1 -> 1st order must still see only global_late_rate_
    y = np.array([0, 1, 1])
    pipe = OrderRiskFeaturePipeline(smoothing_m=10.0)
    feats = pipe.fit_transform(df, y)

    assert np.isclose(feats.loc[0, "seller_order_count"], 0.0)
    assert np.isclose(
        feats.loc[0, "seller_hist_late_rate"], pipe.global_late_rate_, atol=1e-9
    )

    # Order 2 for seller_a sees only Order 1 (sum=0, count=1)
    expected_second = (0.0 + 10.0 * pipe.global_late_rate_) / (1.0 + 10.0)
    assert np.isclose(feats.loc[1, "seller_order_count"], 1.0)
    assert np.isclose(feats.loc[1, "seller_hist_late_rate"], expected_second, atol=1e-9)


def test_cold_start_single_order_inference() -> None:
    df, y = _sample_orders_frame()
    pipe = OrderRiskFeaturePipeline(smoothing_m=10.0)
    pipe.fit(df, y)

    unseen_order = pd.DataFrame(
        [
            {
                "order_id": "ord_cold_999",
                "seller_id": "brand_new_seller_xyz",
                "seller_state": "BA",
                "customer_state": "AM",
                "primary_category": "unseen_category",
                "order_purchase_timestamp": "2026-02-01 09:30:00",
                "order_estimated_delivery_date": "2026-02-11 09:30:00",
                "item_count": 1,
                "total_price": 300.0,
                "total_freight": 60.0,
                "total_weight_g": np.nan,
                "total_volume_cm3": 6000.0,
            }
        ]
    )
    out = pipe.transform(unseen_order)
    assert out.shape == (1, len(pipe.FEATURE_COLUMNS))
    assert not out.isna().any().any()
    assert out.loc[0, "seller_order_count"] == 0.0
    assert np.isclose(
        out.loc[0, "seller_hist_late_rate"], pipe.global_late_rate_, atol=1e-9
    )


def test_train_val_column_parity() -> None:
    df, y = _sample_orders_frame()
    pipe = OrderRiskFeaturePipeline()
    X_train = pipe.fit_transform(df.iloc[:2], y[:2])
    X_val = pipe.transform(df.iloc[2:])

    assert list(X_train.columns) == list(X_val.columns)
    assert list(X_train.columns) == list(pipe.get_feature_names_out())
