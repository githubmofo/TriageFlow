"""Bootstrap minimal synthetic smoke artifacts when git-ignored binaries are absent in CI."""

from __future__ import annotations

from datetime import datetime, timedelta
from pathlib import Path

import numpy as np
import pandas as pd

from src.data.build_dataset import haversine_km
from src.data.validator import load_config
from src.explain.business_mapper import OrderRiskExplainer
from src.models.train import train_and_save

CORRIDORS: list[tuple[str, str, float, float, float, float]] = [
    ("SP", "AM", -23.55, -46.63, -3.12, -60.02),
    ("SP", "PA", -23.55, -46.63, -1.45, -48.50),
    ("SP", "CE", -23.55, -46.63, -3.73, -38.52),
    ("SP", "BA", -23.55, -46.63, -12.97, -38.50),
    ("SP", "RJ", -23.55, -46.63, -22.91, -43.17),
    ("SP", "MG", -23.55, -46.63, -19.92, -43.94),
    ("SP", "PR", -23.55, -46.63, -25.43, -49.27),
    ("SP", "SC", -23.55, -46.63, -27.59, -48.55),
    ("RJ", "SP", -22.91, -43.17, -23.55, -46.63),
    ("MG", "RJ", -19.92, -43.94, -22.91, -43.17),
    ("MG", "SP", -19.92, -43.94, -23.55, -46.63),
    ("PR", "SP", -25.43, -49.27, -23.55, -46.63),
    ("SC", "SP", -27.59, -48.55, -23.55, -46.63),
    ("RJ", "MG", -22.91, -43.17, -19.92, -43.94),
    ("PR", "SC", -25.43, -49.27, -27.59, -48.55),
    ("SP", "SP", -23.55, -46.63, -23.55, -46.63),
]


def build_synthetic_orders(n_rows: int = 1600, seed: int = 42) -> pd.DataFrame:
    """Create a deterministic chronological order table with realistic corridor/SLA signal."""
    rng = np.random.default_rng(seed)
    base_ts = datetime(2025, 1, 1, 8, 0, 0)
    rows: list[dict[str, object]] = []

    for i in range(n_rows):
        corridor_idx = i % len(CORRIDORS)
        s_state, c_state, s_lat, s_lng, c_lat, c_lng = CORRIDORS[corridor_idx]
        c_lat_j = float(c_lat + rng.uniform(-1.5, 1.5))
        c_lng_j = float(c_lng + rng.uniform(-1.5, 1.5))
        seller_id = f"ci_seller_{corridor_idx:02d}"
        purchase_ts = base_ts + timedelta(hours=4 * i)
        sla_days = float(rng.integers(6, 30))
        est_ts = purchase_ts + timedelta(days=sla_days)

        dist_km = float(haversine_km(s_lat, s_lng, c_lat_j, c_lng_j))
        weight_g = float(rng.uniform(150.0, 14000.0))
        price = float(rng.uniform(40.0, 3500.0))
        freight = float(12.0 + dist_km * 0.04 + weight_g * 0.002)

        logit = -3.4 + 0.0018 * dist_km - 0.12 * sla_days + 0.00015 * weight_g
        prob = 1.0 / (1.0 + np.exp(-logit))
        is_late = int(rng.random() < prob)

        rows.append(
            {
                "order_id": f"ci_ord_{i:05d}",
                "customer_id": f"ci_cust_{i:05d}",
                "order_purchase_timestamp": purchase_ts,
                "order_estimated_delivery_date": est_ts,
                "item_count": int(rng.integers(1, 4)),
                "total_price": round(price, 2),
                "total_freight": round(freight, 2),
                "total_weight_g": round(weight_g, 1),
                "total_volume_cm3": round(weight_g * 3.5, 1),
                "seller_id": seller_id,
                "primary_category": "electronics" if corridor_idx % 2 == 0 else "health_beauty",
                "customer_zip_prefix": "69000",
                "customer_city": "city",
                "customer_state": c_state,
                "seller_zip_prefix": "01000",
                "seller_city": "sao paulo",
                "seller_state": s_state,
                "customer_lat": c_lat_j,
                "customer_lng": c_lng_j,
                "seller_lat": s_lat,
                "seller_lng": s_lng,
                "distance_km": round(dist_km, 2),
                "is_interstate": int(s_state != c_state),
                "promised_sla_days": sla_days,
                "freight_to_price_ratio": round(freight / price, 4),
                "is_late": is_late,
            }
        )

    return pd.DataFrame(rows)


def main() -> None:
    """Seed missing CI smoke artifacts without overwriting local trained artifacts."""
    cfg = load_config("configs/config.yaml")
    dataset_path = Path(cfg["paths"]["processed_dataset"])
    model_path = Path(cfg["paths"]["model_artifact"])
    explainer_path = Path(cfg["paths"]["explainer_artifact"])
    model_card_path = Path(cfg["paths"]["model_card"])

    if not dataset_path.is_file():
        dataset_path.parent.mkdir(parents=True, exist_ok=True)
        build_synthetic_orders().to_parquet(dataset_path, index=False)
        print(f"Seeded synthetic CI parquet at {dataset_path}")

    if not model_path.is_file():
        preserved_card = (
            model_card_path.read_text(encoding="utf-8") if model_card_path.is_file() else None
        )
        train_and_save("configs/config.yaml")
        if preserved_card is not None:
            model_card_path.write_text(preserved_card, encoding="utf-8")
        print(f"Seeded synthetic CI model bundle at {model_path}")

    if not explainer_path.is_file():
        OrderRiskExplainer(bundle_path=str(model_path), explainer_path=str(explainer_path))
        print(f"Seeded CI SHAP explainer at {explainer_path}")


if __name__ == "__main__":
    main()
