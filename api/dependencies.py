"""FastAPI dependency providers for singleton ML inference artifacts."""

from __future__ import annotations

from functools import lru_cache

from src.core.config_loader import get_settings
from src.explain.business_mapper import OrderRiskExplainer


@lru_cache(maxsize=1)
def get_explainer() -> OrderRiskExplainer:
    """Load and cache OrderRiskExplainer once per worker process."""
    settings = get_settings()
    return OrderRiskExplainer(
        bundle_path=str(settings.effective_model_artifact),
        explainer_path=str(settings.effective_explainer_artifact),
    )
