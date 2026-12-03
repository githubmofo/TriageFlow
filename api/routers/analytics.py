"""Analytics endpoints for dashboard KPIs, seller/route scorecards, and policy simulation."""

from __future__ import annotations

import json
from typing import Annotated, Any

import pandas as pd
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from api.schemas import (
    DashboardSummaryResponse,
    PolicySimulationRequest,
    PolicySimulationResponse,
)
from src.core.config_loader import get_settings
from src.core.database import ScoredOrder, get_db

router = APIRouter(prefix="/v1", tags=["analytics"])


@router.get("/dashboard-summary", response_model=DashboardSummaryResponse)
def get_dashboard_summary(
    db: Annotated[Session, Depends(get_db)],
) -> DashboardSummaryResponse:
    """Aggregate live DB triage telemetry alongside trained model_card.json metadata."""
    settings = get_settings()

    total_scored = int(db.scalar(select(func.count(ScoredOrder.id))) or 0)
    high_cnt = int(
        db.scalar(select(func.count(ScoredOrder.id)).where(ScoredOrder.risk_tier == "HIGH")) or 0
    )
    med_cnt = int(
        db.scalar(select(func.count(ScoredOrder.id)).where(ScoredOrder.risk_tier == "MEDIUM")) or 0
    )
    low_cnt = int(
        db.scalar(select(func.count(ScoredOrder.id)).where(ScoredOrder.risk_tier == "LOW")) or 0
    )
    pending_cnt = int(
        db.scalar(select(func.count(ScoredOrder.id)).where(ScoredOrder.status == "PENDING_REVIEW"))
        or 0
    )
    actioned_cnt = int(
        db.scalar(select(func.count(ScoredOrder.id)).where(ScoredOrder.status == "ACTIONED")) or 0
    )
    total_loss = float(
        db.scalar(select(func.coalesce(func.sum(ScoredOrder.expected_loss_inr), 0.0))) or 0.0
    )
    total_savings = float(
        db.scalar(select(func.coalesce(func.sum(ScoredOrder.expected_net_savings_inr), 0.0))) or 0.0
    )

    reviewable = pending_cnt + actioned_cnt
    completion_rate = round((actioned_cnt / reviewable) if reviewable > 0 else 0.0, 4)

    model_card: dict[str, Any] = {}
    if settings.model_card_path.is_file():
        with settings.model_card_path.open("r", encoding="utf-8") as fh:
            model_card = json.load(fh)

    return DashboardSummaryResponse(
        total_scored_orders=total_scored,
        high_risk_count=high_cnt,
        medium_risk_count=med_cnt,
        low_risk_count=low_cnt,
        pending_review_count=pending_cnt,
        actioned_count=actioned_cnt,
        action_completion_rate=completion_rate,
        total_expected_loss_inr=round(total_loss, 2),
        total_expected_net_savings_inr=round(total_savings, 2),
        model_card=model_card,
    )


@router.get("/scorecards")
def get_scorecards() -> dict[str, Any]:
    """Compute Top 15 riskiest sellers (>=25 orders) and corridors (>=50 orders)."""
    settings = get_settings()
    dataset_path = settings.processed_dataset_path
    if not dataset_path.is_file():
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=f"Processed dataset not found at {dataset_path}.",
        )

    avg_loss = float(settings.business_inr.get("avg_return_cancellation_loss", 450.0))
    df = pd.read_parquet(
        dataset_path,
        columns=["order_id", "seller_id", "seller_state", "customer_state", "is_late"],
    )

    sellers_df = (
        df.groupby("seller_id", as_index=False)
        .agg(
            seller_state=("seller_state", lambda s: str(s.mode().iat[0]) if not s.empty else "UNK"),
            orders=("order_id", "count"),
            late_orders=("is_late", "sum"),
            late_rate=("is_late", "mean"),
        )
        .query("orders >= 25")
        .assign(
            late_rate=lambda x: x["late_rate"].round(4),
            estimated_loss_inr=lambda x: (x["late_orders"] * avg_loss).round(2),
        )
        .sort_values(["late_rate", "orders"], ascending=[False, False])
        .head(15)
    )

    corridors_df = (
        df.assign(
            corridor=df["seller_state"].fillna("UNK") + " -> " + df["customer_state"].fillna("UNK")
        )
        .groupby("corridor", as_index=False)
        .agg(
            orders=("order_id", "count"),
            late_orders=("is_late", "sum"),
            late_rate=("is_late", "mean"),
        )
        .query("orders >= 50")
        .assign(
            late_rate=lambda x: x["late_rate"].round(4),
            estimated_loss_inr=lambda x: (x["late_orders"] * avg_loss).round(2),
        )
        .sort_values(["late_rate", "orders"], ascending=[False, False])
        .head(15)
    )

    return {
        "global_late_rate": round(float(df["is_late"].mean()), 4),
        "top_risky_sellers": sellers_df.to_dict(orient="records"),
        "top_risky_corridors": corridors_df.to_dict(orient="records"),
    }


@router.post("/simulate-policy", response_model=PolicySimulationResponse)
def simulate_policy(payload: PolicySimulationRequest) -> PolicySimulationResponse:
    """Simulate distance/weight courier upgrade policy on the Holdout Test slice."""
    settings = get_settings()
    dataset_path = settings.processed_dataset_path
    if not dataset_path.is_file():
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=f"Processed dataset not found at {dataset_path}.",
        )

    df = pd.read_parquet(
        dataset_path,
        columns=["distance_km", "total_weight_g", "is_late"],
    )
    split = settings.split_config
    val_end = int(
        len(df) * (float(split.get("train_ratio", 0.70)) + float(split.get("val_ratio", 0.15)))
    )
    holdout = df.iloc[val_end:]

    flagged = (holdout["distance_km"].fillna(0.0) >= payload.distance_cutoff_km) | (
        holdout["total_weight_g"].fillna(0.0) >= payload.weight_cutoff_g
    )
    orders_impacted = int(flagged.sum())
    true_late_captured = int(((holdout["is_late"] == 1) & flagged).sum())
    total_holdout_late = int((holdout["is_late"] == 1).sum())

    mitigation_rate = 0.65
    late_prevented = round(float(true_late_captured * mitigation_rate), 1)
    gross_prevented = round(late_prevented * payload.avg_late_loss_inr, 2)
    added_spend = round(orders_impacted * payload.express_upgrade_cost_inr, 2)
    net_savings = round(gross_prevented - added_spend, 2)
    baseline_loss = round(total_holdout_late * payload.avg_late_loss_inr, 2)

    return PolicySimulationResponse(
        holdout_orders=len(holdout),
        holdout_late_orders=total_holdout_late,
        baseline_holdout_loss_inr=baseline_loss,
        orders_impacted=orders_impacted,
        true_late_captured=true_late_captured,
        late_deliveries_prevented=late_prevented,
        added_freight_spend_inr=added_spend,
        gross_loss_prevented_inr=gross_prevented,
        net_inr_savings=net_savings,
    )
