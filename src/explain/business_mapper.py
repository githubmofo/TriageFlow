"""Translate calibrated risk scores and SHAP attributions into warehouse ops decisions."""

from __future__ import annotations

import logging
import warnings
from pathlib import Path
from typing import Any

import joblib
import numpy as np
import pandas as pd
import shap

from src.data.validator import load_config

logger = logging.getLogger(__name__)

FEATURE_TO_BUSINESS_REASON: dict[str, str] = {
    "distance_km": "Long-haul transit distance",
    "is_interstate": "Cross-state linehaul corridor",
    "promised_sla_days": "Aggressive / tight promised delivery SLA",
    "km_per_sla_day": "High required transit speed per SLA day",
    "seller_hist_late_rate": "Seller has elevated historical dispatch delays",
    "seller_order_count": "Low-volume / newer seller fulfillment profile",
    "route_hist_late_rate": "High-congestion state-to-state shipping lane",
    "route_order_count": "Low-frequency shipping corridor",
    "category_hist_late_rate": "Product category prone to handling delays",
    "total_weight_g": "Heavy or bulky parcel handling risk",
    "chargeable_weight_g": "Heavy or bulky parcel handling risk",
    "volumetric_weight_g": "Heavy or bulky parcel handling risk",
    "total_volume_cm3": "Heavy or bulky parcel handling risk",
    "weight_per_item_g": "Heavy or bulky parcel handling risk",
    "freight_to_price_ratio": "Economy surface freight profile",
    "total_freight": "Economy surface freight profile",
    "total_price": "High-value shipment sensitivity",
    "item_count": "Multi-item consolidation required before dispatch",
    "is_q4_peak": "Peak seasonal carrier congestion window",
    "purchase_month": "Peak seasonal carrier congestion window",
    "is_weekend": "Off-peak / weekend order dispatch lag",
    "purchase_dayofweek": "Off-peak / weekend order dispatch lag",
    "purchase_hour": "Off-peak / weekend order dispatch lag",
}


class OrderRiskExplainer:
    """Combines calibrated LightGBM scoring, SHAP attribution, and INR action rules."""

    def __init__(
        self,
        bundle_path: str = "models/artifacts/order_risk_v1.joblib",
        explainer_path: str = "models/artifacts/shap_explainer.joblib",
    ) -> None:
        self.bundle_path = Path(bundle_path)
        self.explainer_path = Path(explainer_path)

        bundle = joblib.load(self.bundle_path)
        self.feature_pipeline = bundle["feature_pipeline"]
        self.raw_model = bundle["raw_model"]
        self.calibrator = bundle["calibrator"]
        self.feature_names: list[str] = list(bundle["feature_names"])
        self.thresholds: dict[str, float] = dict(bundle["thresholds"])
        self.business_inr: dict[str, Any] = dict(bundle["business_inr"])

        self.explainer = self._load_or_build_explainer()

    def _load_or_build_explainer(self) -> shap.TreeExplainer:
        """Load cached TreeExplainer if fresh relative to model bundle, else rebuild."""
        cache_is_fresh = (
            self.explainer_path.is_file()
            and self.explainer_path.stat().st_mtime >= self.bundle_path.stat().st_mtime
        )
        if cache_is_fresh:
            try:
                return joblib.load(self.explainer_path)
            except (OSError, ValueError, EOFError) as exc:
                logger.warning("Rebuilding stale/corrupt SHAP explainer (%s)", exc)

        explainer = shap.TreeExplainer(self.raw_model)
        self.explainer_path.parent.mkdir(parents=True, exist_ok=True)
        joblib.dump(explainer, self.explainer_path)
        return explainer

    @staticmethod
    def _normalize_shap_matrix(raw_shap: Any) -> np.ndarray:
        """Normalize SHAP binary classifier outputs into a 2D (n_samples, n_features) array."""
        if isinstance(raw_shap, list):
            arr = np.asarray(raw_shap[-1], dtype=float)
        else:
            arr = np.asarray(raw_shap, dtype=float)
            if arr.ndim == 3:
                arr = arr[:, :, -1]
        if arr.ndim == 1:
            arr = arr.reshape(1, -1)
        return arr

    def _extract_positive_shap_reasons(
        self,
        shap_row: np.ndarray,
        feature_row: pd.Series,
        top_k: int = 3,
    ) -> list[dict[str, Any]]:
        """Extract top_k risk-increasing drivers with deduplicated plain-English labels."""
        pos_indices = [i for i, val in enumerate(shap_row) if float(val) > 0.0]
        pos_indices.sort(key=lambda idx: float(shap_row[idx]), reverse=True)

        reasons: list[dict[str, Any]] = []
        seen_labels: set[str] = set()

        for idx in pos_indices:
            fname = self.feature_names[idx]
            label = FEATURE_TO_BUSINESS_REASON.get(
                fname, fname.replace("_", " ").title()
            )
            if label in seen_labels:
                continue
            seen_labels.add(label)
            reasons.append(
                {
                    "feature": fname,
                    "label": label,
                    "shap_impact": round(float(shap_row[idx]), 4),
                    "feature_value": round(float(feature_row[fname]), 4),
                }
            )
            if len(reasons) >= top_k:
                break
        return reasons

    def _recommend_action(
        self, risk_score: float, order_value: float
    ) -> dict[str, Any]:
        """Select INR-rational operational tier and mitigation action for an order."""
        avg_loss = float(self.business_inr["avg_return_cancellation_loss"])
        express_cost = float(self.business_inr["express_courier_upgrade_cost"])
        nudge_cost = float(self.business_inr["proactive_nudge_cost"])

        high_thresh = float(self.thresholds["high_risk_threshold"])
        med_thresh = float(self.thresholds["medium_risk_threshold"])

        expected_loss_inr = risk_score * max(avg_loss, max(order_value, 0.0) * 0.25)
        express_net_savings = expected_loss_inr * 0.65 - express_cost
        nudge_net_savings = expected_loss_inr * 0.20 - nudge_cost

        if risk_score >= high_thresh and express_net_savings > 0.0:
            risk_tier = "HIGH"
            action_code = "UPGRADE_COURIER"
            action_label = "Upgrade to Express Courier & Priority Dispatch"
            net_savings = express_net_savings
        elif risk_score >= high_thresh:
            risk_tier = "HIGH"
            action_code = "PRIORITY_DISPATCH_AND_NUDGE"
            action_label = "Prioritize Warehouse Packing + Send Proactive ETA Alert"
            net_savings = nudge_net_savings
        elif risk_score >= med_thresh and nudge_net_savings > 0.0:
            risk_tier = "MEDIUM"
            action_code = "PROACTIVE_ETA_NUDGE"
            action_label = "Send Proactive Customer ETA Update"
            net_savings = nudge_net_savings
        else:
            risk_tier = "LOW"
            action_code = "AUTO_DISPATCH"
            action_label = "Standard Automated Dispatch"
            net_savings = 0.0

        return {
            "risk_tier": risk_tier,
            "action_code": action_code,
            "action_label": action_label,
            "expected_loss_inr": round(float(expected_loss_inr), 2),
            "expected_net_savings_inr": round(float(net_savings), 2),
        }

    def explain_batch(
        self,
        raw_orders_df: pd.DataFrame,
        top_k: int = 3,
    ) -> list[dict[str, Any]]:
        """Score, attribute via SHAP, and recommend actions for a batch of pre-dispatch orders."""
        if raw_orders_df.empty:
            return []

        X_feat = self.feature_pipeline.transform(raw_orders_df)
        raw_probs = self.raw_model.predict_proba(X_feat)[:, 1]
        cal_probs = np.clip(
            self.calibrator.predict_proba(raw_probs.reshape(-1, 1))[:, 1], 0.0, 1.0
        )

        with warnings.catch_warnings():
            warnings.filterwarnings("ignore", category=UserWarning, module="shap")
            raw_shap = self.explainer.shap_values(X_feat)
        shap_matrix = self._normalize_shap_matrix(raw_shap)

        decisions: list[dict[str, Any]] = []
        for idx in range(len(raw_orders_df)):
            raw_row = raw_orders_df.iloc[idx]
            feat_row = X_feat.iloc[idx]
            risk_score = float(cal_probs[idx])

            raw_val = raw_row.get("total_price", raw_row.get("order_value", 0.0))
            order_value = float(raw_val) if pd.notna(raw_val) else 0.0
            order_id = str(raw_row.get("order_id", f"order_{idx}"))

            action = self._recommend_action(
                risk_score=risk_score, order_value=order_value
            )
            reasons = self._extract_positive_shap_reasons(
                shap_row=shap_matrix[idx],
                feature_row=feat_row,
                top_k=top_k,
            )
            decisions.append(
                {
                    "order_id": order_id,
                    "risk_score": round(risk_score, 4),
                    "risk_pct": f"{risk_score * 100:.1f}%",
                    **action,
                    "reasons": reasons,
                }
            )
        return decisions

    def explain_single(
        self, order_dict: dict[str, Any], top_k: int = 3
    ) -> dict[str, Any]:
        """Score and explain a single pre-dispatch order dictionary."""
        return self.explain_batch(pd.DataFrame([order_dict]), top_k=top_k)[0]


def main() -> None:
    """Demonstrate plain-English SHAP explanations across 5 diverse holdout orders."""
    cfg = load_config("configs/config.yaml")
    df = pd.read_parquet(cfg["paths"]["processed_dataset"])
    val_end = int(
        len(df)
        * (float(cfg["split"]["train_ratio"]) + float(cfg["split"]["val_ratio"]))
    )
    holdout_df = (
        df.iloc[val_end:].drop(columns=["is_late"]).head(400).reset_index(drop=True)
    )

    explainer = OrderRiskExplainer(
        bundle_path=cfg["paths"]["model_artifact"],
        explainer_path=cfg["paths"]["explainer_artifact"],
    )
    decisions = explainer.explain_batch(holdout_df, top_k=3)

    by_tier: dict[str, list[dict[str, Any]]] = {"LOW": [], "MEDIUM": [], "HIGH": []}
    for dec in decisions:
        by_tier.setdefault(dec["risk_tier"], []).append(dec)

    picked: list[dict[str, Any]] = []
    if by_tier["LOW"]:
        picked.append(by_tier["LOW"][0])
    picked.extend(sorted(by_tier["MEDIUM"], key=lambda x: x["risk_score"])[:2])
    picked.extend(
        sorted(by_tier["HIGH"], key=lambda x: x["risk_score"], reverse=True)[:2]
    )
    if len(picked) < 5:
        seen_ids = {p["order_id"] for p in picked}
        for item in decisions:
            if item["order_id"] not in seen_ids:
                picked.append(item)
                if len(picked) >= 5:
                    break

    print("=== OrderRiskExplainer Sample Decisions (5 Diverse Holdout Orders) ===")
    for d in picked[:5]:
        print(
            f"\nOrder {d['order_id']} | Risk: {d['risk_pct']} [{d['risk_tier']}] | "
            f"Action: {d['action_code']} ({d['action_label']})"
        )
        print(
            f"  Expected Loss: Rs {d['expected_loss_inr']:,.2f} | "
            f"Expected Net Savings: Rs {d['expected_net_savings_inr']:,.2f}"
        )
        if d["reasons"]:
            for r in d["reasons"]:
                print(
                    f"  - {r['label']} [{r['feature']}={r['feature_value']:.2f}, "
                    f"+SHAP={r['shap_impact']:.4f}]"
                )
        else:
            print(
                "  - No positive risk-increasing drivers (all features favor on-time delivery)"
            )


if __name__ == "__main__":
    main()
