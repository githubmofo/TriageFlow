"""Single CLI entrypoint: ensure master dataset exists, then train and save artifacts."""

from __future__ import annotations

from pathlib import Path

from src.data.build_dataset import build_master_dataset
from src.data.validator import load_config
from src.models.train import train_and_save


def main(config_path: str = "configs/config.yaml") -> None:
    """Build dataset if missing, then run model training, calibration, and export."""
    cfg = load_config(config_path)
    dataset_path = Path(cfg["paths"]["processed_dataset"])
    if not dataset_path.is_file():
        print(f"Processed dataset missing at {dataset_path}; building from raw CSVs...")
        master_df = build_master_dataset(cfg)
        dataset_path.parent.mkdir(parents=True, exist_ok=True)
        master_df.to_parquet(dataset_path, index=False)

    train_and_save(config_path=config_path)


if __name__ == "__main__":
    main()
