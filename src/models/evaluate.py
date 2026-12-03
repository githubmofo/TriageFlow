"""Classification metrics, capacity ranking, and INR cost-threshold optimization."""

from __future__ import annotations

from typing import Any

import numpy as np
from sklearn.metrics import average_precision_score, brier_score_loss, roc_auc_score


def compute_classification_metrics(
    y_true: np.ndarray,
    y_prob: np.ndarray,
) -> dict[str, float]:
    """Compute ranking and calibration metrics for binary late-delivery probabilities."""
    y_arr = np.asarray(y_true, dtype=int)
    p_arr = np.clip(np.asarray(y_prob, dtype=float), 0.0, 1.0)
    has_both = len(np.unique(y_arr)) > 1
    return {
        "pr_auc": float(average_precision_score(y_arr, p_arr)) if has_both else 0.0,
        "roc_auc": float(roc_auc_score(y_arr, p_arr)) if has_both else 0.5,
        "brier_score": float(brier_score_loss(y_arr, p_arr)) if len(y_arr) else 0.0,
        "base_late_rate": float(np.mean(y_arr)) if len(y_arr) else 0.0,
    }


def evaluate_top_k_capacity(
    y_true: np.ndarray,
    y_prob: np.ndarray,
    capacity_pct: float = 10.0,
) -> dict[str, float]:
    """Evaluate precision, recall, and lift within the top capacity_pct% highest-risk slice."""
    y_arr = np.asarray(y_true, dtype=int)
    p_arr = np.asarray(y_prob, dtype=float)
    n_total = len(y_arr)
    if n_total == 0:
        return {
            "capacity_pct": float(capacity_pct),
            "threshold": 1.0,
            "orders_flagged": 0,
            "precision_at_k": 0.0,
            "recall_at_k": 0.0,
            "lift_at_k": 0.0,
        }

    top_k = max(1, min(n_total, int(np.ceil(n_total * (capacity_pct / 100.0)))))
    ranked_idx = np.argsort(p_arr, kind="mergesort")[::-1][:top_k]

    threshold = float(p_arr[ranked_idx[-1]])
    tp_at_k = int(y_arr[ranked_idx].sum())
    total_pos = int(y_arr.sum())
    base_rate = float(np.mean(y_arr))

    precision_at_k = float(tp_at_k / top_k)
    recall_at_k = float(tp_at_k / total_pos) if total_pos > 0 else 0.0
    lift_at_k = float(precision_at_k / base_rate) if base_rate > 0.0 else 0.0

    return {
        "capacity_pct": float(capacity_pct),
        "threshold": threshold,
        "orders_flagged": int(top_k),
        "precision_at_k": precision_at_k,
        "recall_at_k": recall_at_k,
        "lift_at_k": lift_at_k,
    }


def compute_inr_business_impact(
    y_true: np.ndarray,
    y_prob: np.ndarray,
    high_risk_threshold: float,
    medium_risk_threshold: float,
    business_cfg: dict[str, Any],
    express_mitigation_rate: float = 0.65,
    nudge_mitigation_rate: float = 0.20,
) -> dict[str, float]:
    """Compute INR losses prevented, intervention spend, net savings, and ROI multiple."""
    y_arr = np.asarray(y_true, dtype=int)
    p_arr = np.asarray(y_prob, dtype=float)

    avg_loss = float(business_cfg["avg_return_cancellation_loss"])
    express_cost = float(business_cfg["express_courier_upgrade_cost"])
    nudge_cost = float(business_cfg["proactive_nudge_cost"])

    high_mask = p_arr >= high_risk_threshold
    med_mask = (p_arr >= medium_risk_threshold) & (~high_mask)

    high_orders = int(high_mask.sum())
    med_orders = int(med_mask.sum())
    high_tp = int(((y_arr == 1) & high_mask).sum())
    med_tp = int(((y_arr == 1) & med_mask).sum())

    gross_prevented = (
        high_tp * express_mitigation_rate + med_tp * nudge_mitigation_rate
    ) * avg_loss
    total_cost = high_orders * express_cost + med_orders * nudge_cost
    net_savings = gross_prevented - total_cost
    roi_multiple = float(gross_prevented / total_cost) if total_cost > 0.0 else 0.0

    return {
        "high_risk_orders": high_orders,
        "medium_risk_orders": med_orders,
        "gross_loss_prevented_inr": round(float(gross_prevented), 2),
        "total_intervention_cost_inr": round(float(total_cost), 2),
        "net_savings_inr": round(float(net_savings), 2),
        "roi_multiple": round(roi_multiple, 3),
    }


def find_operational_thresholds(
    y_val: np.ndarray,
    y_prob_val: np.ndarray,
    business_cfg: dict[str, Any],
) -> dict[str, float]:
    """Derive capacity-based risk tiers and net-INR-maximizing threshold on Validation."""
    y_arr = np.asarray(y_val, dtype=int)
    p_arr = np.asarray(y_prob_val, dtype=float)
    capacity_pct = float(business_cfg.get("default_daily_review_capacity_pct", 10.0))

    high_risk_threshold = float(np.percentile(p_arr, 100.0 - capacity_pct))
    medium_risk_threshold = float(np.percentile(p_arr, 75.0))
    if medium_risk_threshold >= high_risk_threshold:
        medium_risk_threshold = max(0.0, high_risk_threshold - 1e-4)

    best_threshold = high_risk_threshold
    best_net_savings = -float("inf")
    for candidate in np.round(np.arange(0.05, 0.801, 0.01), 2):
        impact = compute_inr_business_impact(
            y_true=y_arr,
            y_prob=p_arr,
            high_risk_threshold=float(candidate),
            medium_risk_threshold=min(float(candidate), medium_risk_threshold),
            business_cfg=business_cfg,
        )
        if impact["net_savings_inr"] > best_net_savings:
            best_net_savings = impact["net_savings_inr"]
            best_threshold = float(candidate)

    return {
        "high_risk_threshold": round(high_risk_threshold, 6),
        "medium_risk_threshold": round(medium_risk_threshold, 6),
        "cost_optimal_threshold": round(best_threshold, 4),
    }
