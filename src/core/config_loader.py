"""Pydantic v2 application settings merging YAML config and .env overrides."""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path
from typing import Any

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict

from src.data.validator import load_config

PROJECT_ROOT = Path(__file__).resolve().parents[2]


class Settings(BaseSettings):
    """Runtime settings backed by configs/config.yaml with optional .env overrides."""

    model_config = SettingsConfigDict(
        env_file=str(PROJECT_ROOT / ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    DATABASE_URL: str | None = None
    MODEL_ARTIFACT_PATH: str | None = None
    EXPLAINER_ARTIFACT_PATH: str | None = None
    ALERT_WEBHOOK_URL: str = ""
    LOG_LEVEL: str = "INFO"
    CONFIG_PATH: str = "configs/config.yaml"
    yaml_config: dict[str, Any] = Field(default_factory=dict)

    def resolve_path(self, raw_path: str | Path) -> Path:
        path = Path(raw_path)
        return path if path.is_absolute() else (PROJECT_ROOT / path).resolve()

    @property
    def effective_database_url(self) -> str:
        raw_url = self.DATABASE_URL or self.yaml_config["paths"]["database_url"]
        if raw_url.startswith("sqlite:///") and not raw_url.startswith("sqlite:////"):
            rel_part = raw_url.removeprefix("sqlite:///")
            if rel_part != ":memory:":
                abs_path = self.resolve_path(rel_part)
                abs_path.parent.mkdir(parents=True, exist_ok=True)
                return f"sqlite:///{abs_path.as_posix()}"
        return raw_url

    @property
    def effective_model_artifact(self) -> Path:
        return self.resolve_path(
            self.MODEL_ARTIFACT_PATH or self.yaml_config["paths"]["model_artifact"]
        )

    @property
    def effective_explainer_artifact(self) -> Path:
        return self.resolve_path(
            self.EXPLAINER_ARTIFACT_PATH
            or self.yaml_config["paths"]["explainer_artifact"]
        )

    @property
    def processed_dataset_path(self) -> Path:
        return self.resolve_path(self.yaml_config["paths"]["processed_dataset"])

    @property
    def model_card_path(self) -> Path:
        return self.resolve_path(self.yaml_config["paths"]["model_card"])

    @property
    def forbidden_leakage_columns(self) -> list[str]:
        return list(
            self.yaml_config.get("data", {}).get("forbidden_leakage_columns", [])
        )

    @property
    def split_config(self) -> dict[str, float]:
        return dict(self.yaml_config.get("split", {}))

    @property
    def business_inr(self) -> dict[str, Any]:
        return dict(self.yaml_config.get("business_inr", {}))


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """Return cached Settings instance combining environment vars and YAML config."""
    base = Settings()
    cfg_path = base.resolve_path(base.CONFIG_PATH)
    yaml_data = load_config(str(cfg_path)) if cfg_path.is_file() else {}
    return base.model_copy(update={"yaml_config": yaml_data})
