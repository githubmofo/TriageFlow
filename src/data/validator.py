"""Configuration loading, raw-file checks, and anti-leakage guards."""

from __future__ import annotations

from collections.abc import Iterable
from pathlib import Path
from typing import Any

import yaml


def load_config(config_path: str = "configs/config.yaml") -> dict[str, Any]:
    """Load and validate the YAML configuration mapping."""
    path = Path(config_path)
    if not path.is_file():
        raise FileNotFoundError(f"Configuration file not found: {path}")

    with path.open("r", encoding="utf-8") as fh:
        config = yaml.safe_load(fh)

    if not isinstance(config, dict):
        raise TypeError(f"Expected YAML mapping in {path}, got {type(config).__name__}")
    return config


def validate_raw_files(raw_dir: Path, required_files: Iterable[str]) -> None:
    """Verify all required Olist CSV files exist inside raw_dir."""
    base_dir = Path(raw_dir)
    if not base_dir.is_dir():
        raise FileNotFoundError(f"Raw data directory not found: {base_dir}")

    missing = sorted(name for name in required_files if not (base_dir / name).is_file())
    if missing:
        raise FileNotFoundError(
            f"Missing required raw CSV files in {base_dir}: {', '.join(missing)}"
        )


def assert_no_leakage(columns: Iterable[str], forbidden_columns: Iterable[str]) -> None:
    """Raise ValueError if any post-purchase or post-dispatch column is present."""
    present = sorted(set(columns).intersection(forbidden_columns))
    if present:
        raise ValueError(
            f"Forbidden leakage columns detected: {', '.join(present)}. "
            "Remove post-purchase columns before saving or modeling."
        )
