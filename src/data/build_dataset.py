"""Build the cleaned pre-dispatch orders master dataset from raw Olist CSVs."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

from src.data.validator import assert_no_leakage, load_config, validate_raw_files


def haversine_km(
    lat1: np.ndarray | pd.Series | float,
    lon1: np.ndarray | pd.Series | float,
    lat2: np.ndarray | pd.Series | float,
    lon2: np.ndarray | pd.Series | float,
) -> np.ndarray:
    """Compute vectorized great-circle distance in kilometers; preserves NaNs."""
    earth_radius_km = 6371.0
    lat1_rad = np.radians(np.asarray(lat1, dtype=float))
    lon1_rad = np.radians(np.asarray(lon1, dtype=float))
    lat2_rad = np.radians(np.asarray(lat2, dtype=float))
    lon2_rad = np.radians(np.asarray(lon2, dtype=float))

    dlat = lat2_rad - lat1_rad
    dlon = lon2_rad - lon1_rad
    a = (
        np.sin(dlat / 2.0) ** 2
        + np.cos(lat1_rad) * np.cos(lat2_rad) * np.sin(dlon / 2.0) ** 2
    )
    # Clamp inside [0, 1] so floating-point overshoot near antipodes never yields NaN.
    c = 2.0 * np.arcsin(np.sqrt(np.clip(a, 0.0, 1.0)))
    return earth_radius_km * c


def _deduplicate_geolocation(raw_dir: Path) -> pd.DataFrame:
    """Deduplicate GPS points per 5-digit zip prefix using median to resist outliers."""
    geo = pd.read_csv(
        raw_dir / "olist_geolocation_dataset.csv",
        usecols=["geolocation_zip_code_prefix", "geolocation_lat", "geolocation_lng"],
        dtype={"geolocation_zip_code_prefix": str},
    )
    geo["zip_prefix"] = (
        geo["geolocation_zip_code_prefix"].astype(str).str.zfill(5).str[:5]
    )

    # Drop corrupted GPS coordinates outside Brazil's bounding box before median aggregation.
    in_bounds = geo["geolocation_lat"].between(-35.0, 6.0) & geo[
        "geolocation_lng"
    ].between(-75.0, -32.0)
    return (
        geo.loc[in_bounds]
        .groupby("zip_prefix", as_index=False)
        .agg(lat=("geolocation_lat", "median"), lng=("geolocation_lng", "median"))
    )


def build_master_dataset(config: dict[str, Any]) -> pd.DataFrame:
    """Assemble a leakage-free, order-grain pre-dispatch dataset from raw Olist CSVs."""
    raw_dir = Path(config["paths"]["raw_dir"])
    validate_raw_files(raw_dir, config["data"]["required_raw_files"])

    orders = pd.read_csv(
        raw_dir / "olist_orders_dataset.csv",
        usecols=[
            "order_id",
            "customer_id",
            "order_status",
            "order_purchase_timestamp",
            "order_delivered_customer_date",
            "order_estimated_delivery_date",
        ],
        parse_dates=[
            "order_purchase_timestamp",
            "order_delivered_customer_date",
            "order_estimated_delivery_date",
        ],
    )
    orders = orders.loc[orders["order_status"] == "delivered"].dropna(
        subset=[
            "order_purchase_timestamp",
            "order_delivered_customer_date",
            "order_estimated_delivery_date",
        ]
    )
    orders["is_late"] = (
        orders["order_delivered_customer_date"]
        > orders["order_estimated_delivery_date"]
    ).astype(int)
    orders = orders[
        [
            "order_id",
            "customer_id",
            "order_purchase_timestamp",
            "order_estimated_delivery_date",
            "is_late",
        ]
    ]

    items = pd.read_csv(
        raw_dir / "olist_order_items_dataset.csv",
        usecols=[
            "order_id",
            "order_item_id",
            "product_id",
            "seller_id",
            "price",
            "freight_value",
        ],
    )
    products = pd.read_csv(
        raw_dir / "olist_products_dataset.csv",
        usecols=[
            "product_id",
            "product_category_name",
            "product_weight_g",
            "product_length_cm",
            "product_height_cm",
            "product_width_cm",
        ],
    )
    products["item_volume_cm3"] = (
        products["product_length_cm"]
        * products["product_height_cm"]
        * products["product_width_cm"]
    )

    items_enriched = items.merge(
        products[
            [
                "product_id",
                "product_category_name",
                "product_weight_g",
                "item_volume_cm3",
            ]
        ],
        on="product_id",
        how="left",
    ).sort_values(["order_id", "order_item_id"])

    items_agg = items_enriched.groupby("order_id", as_index=False).agg(
        item_count=("order_item_id", "count"),
        total_price=("price", "sum"),
        total_freight=("freight_value", "sum"),
        total_weight_g=("product_weight_g", "sum"),
        total_volume_cm3=("item_volume_cm3", "sum"),
        seller_id=("seller_id", "first"),
        primary_category=("product_category_name", "first"),
    )

    customers = pd.read_csv(
        raw_dir / "olist_customers_dataset.csv",
        usecols=[
            "customer_id",
            "customer_zip_code_prefix",
            "customer_city",
            "customer_state",
        ],
        dtype={"customer_zip_code_prefix": str},
    )
    customers["customer_zip_prefix"] = (
        customers["customer_zip_code_prefix"].astype(str).str.zfill(5).str[:5]
    )

    sellers = pd.read_csv(
        raw_dir / "olist_sellers_dataset.csv",
        usecols=["seller_id", "seller_zip_code_prefix", "seller_city", "seller_state"],
        dtype={"seller_zip_code_prefix": str},
    )
    sellers["seller_zip_prefix"] = (
        sellers["seller_zip_code_prefix"].astype(str).str.zfill(5).str[:5]
    )

    geo_dedup = _deduplicate_geolocation(raw_dir)
    customer_geo = geo_dedup.rename(
        columns={
            "zip_prefix": "customer_zip_prefix",
            "lat": "customer_lat",
            "lng": "customer_lng",
        }
    )
    seller_geo = geo_dedup.rename(
        columns={
            "zip_prefix": "seller_zip_prefix",
            "lat": "seller_lat",
            "lng": "seller_lng",
        }
    )

    master = (
        orders.merge(items_agg, on="order_id", how="inner")
        .merge(
            customers[
                [
                    "customer_id",
                    "customer_zip_prefix",
                    "customer_city",
                    "customer_state",
                ]
            ],
            on="customer_id",
            how="left",
        )
        .merge(
            sellers[["seller_id", "seller_zip_prefix", "seller_city", "seller_state"]],
            on="seller_id",
            how="left",
        )
        .merge(customer_geo, on="customer_zip_prefix", how="left")
        .merge(seller_geo, on="seller_zip_prefix", how="left")
    )

    master["distance_km"] = haversine_km(
        master["seller_lat"],
        master["seller_lng"],
        master["customer_lat"],
        master["customer_lng"],
    )
    master["is_interstate"] = (
        master["seller_state"] != master["customer_state"]
    ).astype(int)
    master["promised_sla_days"] = (
        master["order_estimated_delivery_date"] - master["order_purchase_timestamp"]
    ).dt.total_seconds() / 86400.0
    master["freight_to_price_ratio"] = master["total_freight"] / master[
        "total_price"
    ].replace(0.0, np.nan)

    master = master.sort_values("order_purchase_timestamp", ascending=True).reset_index(
        drop=True
    )
    assert_no_leakage(master.columns, config["data"]["forbidden_leakage_columns"])
    return master


def main() -> None:
    """Run relational ingestion, save master parquet, and print summary metrics."""
    config = load_config()
    master = build_master_dataset(config)

    output_path = Path(config["paths"]["processed_dataset"])
    output_path.parent.mkdir(parents=True, exist_ok=True)
    master.to_parquet(output_path, index=False)

    total_orders = len(master)
    late_count = int(master["is_late"].sum())
    late_pct = (late_count / total_orders * 100.0) if total_orders else 0.0
    missing_dist_count = int(master["distance_km"].isna().sum())
    missing_dist_pct = (
        (missing_dist_count / total_orders * 100.0) if total_orders else 0.0
    )

    print("=== Olist Master Dataset Summary ===")
    print(f"Saved to            : {output_path}")
    print(f"Total clean orders  : {total_orders:,}")
    print(f"Columns             : {master.shape[1]}")
    print(
        f"Purchase date range : {master['order_purchase_timestamp'].min()} -> "
        f"{master['order_purchase_timestamp'].max()}"
    )
    print(f"Late deliveries     : {late_count:,} ({late_pct:.2f}%)")
    print(f"Missing distance_km : {missing_dist_count:,} ({missing_dist_pct:.2f}%)")


if __name__ == "__main__":
    main()
