"""Generate a 100-row pre-dispatch holdout sample CSV for FastAPI & Streamlit demos."""

from __future__ import annotations

from pathlib import Path

import pandas as pd

from src.data.validator import load_config


def generate_manifest(
    config_path: str = "configs/config.yaml",
    output_path: str = "data/samples/sample_manifest_100.csv",
    n_rows: int = 100,
    random_state: int = 42,
) -> Path:
    """Sample n_rows pre-dispatch orders from the holdout test split without is_late."""
    cfg = load_config(config_path)
    df = pd.read_parquet(cfg["paths"]["processed_dataset"])

    val_end = int(
        len(df)
        * (float(cfg["split"]["train_ratio"]) + float(cfg["split"]["val_ratio"]))
    )
    holdout_df = df.iloc[val_end:].drop(columns=["is_late"])

    sample_n = min(n_rows, len(holdout_df))
    manifest_df = (
        holdout_df.sample(n=sample_n, random_state=random_state)
        .sort_values("order_purchase_timestamp")
        .reset_index(drop=True)
    )

    out_file = Path(output_path)
    out_file.parent.mkdir(parents=True, exist_ok=True)
    manifest_df.to_csv(out_file, index=False)
    print(f"Saved {len(manifest_df)}-row pre-dispatch sample manifest to {out_file}")
    return out_file


if __name__ == "__main__":
    generate_manifest()
