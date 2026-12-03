"""Scoring endpoints for single-order pre-dispatch scoring and batch CSV audits."""

from __future__ import annotations

import io
import json
from datetime import UTC, datetime
from typing import Annotated, Any

import pandas as pd
from fastapi import APIRouter, Depends, File, HTTPException, UploadFile, status
from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from api.dependencies import get_explainer
from api.schemas import (
    BatchAuditResponse,
    DemoResetSeedResponse,
    OrderScoreRequest,
    OrderScoreResponse,
    ReasonItem,
)
from src.core.config_loader import get_settings
from src.core.database import OpsAction, ScoredOrder, get_db
from src.data.validator import assert_no_leakage
from src.explain.business_mapper import OrderRiskExplainer

router = APIRouter(prefix="/v1", tags=["scoring"])

REQUIRED_CSV_COLUMNS: tuple[str, ...] = (
    "order_id",
    "order_purchase_timestamp",
    "order_estimated_delivery_date",
    "total_price",
    "total_freight",
    "seller_id",
    "customer_state",
    "seller_state",
)


def _persist_and_format_decisions(
    raw_df: pd.DataFrame,
    explainer: OrderRiskExplainer,
    db: Session,
) -> list[OrderScoreResponse]:
    """Score raw pre-dispatch rows, upsert into scored_orders, and build responses."""
    decisions = explainer.explain_batch(raw_df, top_k=3)
    X_feat = explainer.feature_pipeline.transform(raw_df)

    order_ids = [d["order_id"] for d in decisions]
    existing_map = {
        rec.order_id: rec
        for rec in db.scalars(select(ScoredOrder).where(ScoredOrder.order_id.in_(order_ids)))
    }

    now_utc = datetime.now(UTC)
    responses: list[OrderScoreResponse] = []

    for idx, dec in enumerate(decisions):
        raw_row = raw_df.iloc[idx]
        feat_row = X_feat.iloc[idx]
        order_id = dec["order_id"]

        raw_val = raw_row.get("total_price", 0.0)
        order_value = float(raw_val) if pd.notna(raw_val) else 0.0
        raw_cat = raw_row.get("primary_category")
        primary_cat = str(raw_cat) if pd.notna(raw_cat) else None

        default_status = "AUTO_APPROVED" if dec["risk_tier"] == "LOW" else "PENDING_REVIEW"
        reasons_json = json.dumps(dec["reasons"])

        existing = existing_map.get(order_id)
        if existing is None:
            record = ScoredOrder(
                order_id=order_id,
                scored_at=now_utc,
                seller_id=str(raw_row["seller_id"]),
                seller_state=str(raw_row["seller_state"]).upper(),
                customer_state=str(raw_row["customer_state"]).upper(),
                primary_category=primary_cat,
                distance_km=round(float(feat_row["distance_km"]), 2),
                promised_sla_days=round(float(feat_row["promised_sla_days"]), 2),
                order_value_inr=order_value,
                risk_score=dec["risk_score"],
                risk_tier=dec["risk_tier"],
                action_code=dec["action_code"],
                action_label=dec["action_label"],
                expected_loss_inr=dec["expected_loss_inr"],
                expected_net_savings_inr=dec["expected_net_savings_inr"],
                reasons_json=reasons_json,
                status=default_status,
            )
            db.add(record)
            existing_map[order_id] = record
        else:
            existing.scored_at = now_utc
            existing.seller_id = str(raw_row["seller_id"])
            existing.seller_state = str(raw_row["seller_state"]).upper()
            existing.customer_state = str(raw_row["customer_state"]).upper()
            existing.primary_category = primary_cat
            existing.distance_km = round(float(feat_row["distance_km"]), 2)
            existing.promised_sla_days = round(float(feat_row["promised_sla_days"]), 2)
            existing.order_value_inr = order_value
            existing.risk_score = dec["risk_score"]
            existing.risk_tier = dec["risk_tier"]
            existing.action_code = dec["action_code"]
            existing.action_label = dec["action_label"]
            existing.expected_loss_inr = dec["expected_loss_inr"]
            existing.expected_net_savings_inr = dec["expected_net_savings_inr"]
            existing.reasons_json = reasons_json
            if existing.status != "ACTIONED":
                existing.status = default_status

        responses.append(
            OrderScoreResponse(
                order_id=order_id,
                risk_score=dec["risk_score"],
                risk_pct=dec["risk_pct"],
                risk_tier=dec["risk_tier"],
                action_code=dec["action_code"],
                action_label=dec["action_label"],
                expected_loss_inr=dec["expected_loss_inr"],
                expected_net_savings_inr=dec["expected_net_savings_inr"],
                reasons=[ReasonItem(**r) for r in dec["reasons"]],
                persisted=True,
            )
        )

    db.commit()
    return responses


@router.post("/score-order", response_model=OrderScoreResponse)
def score_single_order(
    payload: OrderScoreRequest,
    explainer: Annotated[OrderRiskExplainer, Depends(get_explainer)],
    db: Annotated[Session, Depends(get_db)],
) -> OrderScoreResponse:
    """Score a single pre-dispatch order, explain drivers, and persist to SQLite."""
    row_dict: dict[str, Any] = payload.model_dump()
    raw_df = pd.DataFrame([row_dict])
    try:
        assert_no_leakage(raw_df.columns, get_settings().forbidden_leakage_columns)
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail=str(exc),
        ) from exc

    return _persist_and_format_decisions(raw_df=raw_df, explainer=explainer, db=db)[0]


@router.post("/audit-manifest", response_model=BatchAuditResponse)
async def audit_manifest_csv(
    file: Annotated[UploadFile, File(...)],
    explainer: Annotated[OrderRiskExplainer, Depends(get_explainer)],
    db: Annotated[Session, Depends(get_db)],
) -> BatchAuditResponse:
    """Validate, batch-score, explain, and persist an uploaded pre-dispatch CSV manifest."""
    content = await file.read()
    if not content:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="Uploaded CSV file is empty.",
        )

    try:
        raw_df = pd.read_csv(io.BytesIO(content))
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail=f"Failed to parse uploaded CSV: {exc}",
        ) from exc

    if raw_df.empty:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="Uploaded CSV contains zero order rows.",
        )

    missing_cols = [col for col in REQUIRED_CSV_COLUMNS if col not in raw_df.columns]
    if missing_cols:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail=f"Missing required pre-dispatch CSV columns: {missing_cols}",
        )

    try:
        assert_no_leakage(raw_df.columns, get_settings().forbidden_leakage_columns)
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail=str(exc),
        ) from exc

    scored = _persist_and_format_decisions(raw_df=raw_df, explainer=explainer, db=db)
    scored_sorted = sorted(scored, key=lambda item: item.risk_score, reverse=True)

    high_cnt = sum(1 for item in scored_sorted if item.risk_tier == "HIGH")
    med_cnt = sum(1 for item in scored_sorted if item.risk_tier == "MEDIUM")
    low_cnt = sum(1 for item in scored_sorted if item.risk_tier == "LOW")
    total_savings = round(sum(item.expected_net_savings_inr for item in scored_sorted), 2)

    return BatchAuditResponse(
        total_orders=len(scored_sorted),
        high_risk_count=high_cnt,
        medium_risk_count=med_cnt,
        low_risk_count=low_cnt,
        total_expected_savings_inr=total_savings,
        orders=scored_sorted,
    )


@router.post("/demo/reset-seed", response_model=DemoResetSeedResponse)
def reset_and_seed_demo_orders(
    explainer: Annotated[OrderRiskExplainer, Depends(get_explainer)],
    db: Annotated[Session, Depends(get_db)],
) -> DemoResetSeedResponse:
    """Clear sample manifest rows and re-seed 100 clean PENDING_REVIEW/AUTO_APPROVED orders."""
    sample_path = get_settings().resolve_path("data/samples/sample_manifest_100.csv")
    if not sample_path.is_file():
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Sample manifest not found at {sample_path}.",
        )

    raw_df = pd.read_csv(sample_path)
    sample_ids = raw_df["order_id"].astype(str).tolist()
    if sample_ids:
        db.execute(delete(OpsAction).where(OpsAction.order_id.in_(sample_ids)))
        db.execute(delete(ScoredOrder).where(ScoredOrder.order_id.in_(sample_ids)))
        db.flush()

    scored = _persist_and_format_decisions(raw_df=raw_df, explainer=explainer, db=db)
    high_cnt = sum(1 for item in scored if item.risk_tier == "HIGH")
    med_cnt = sum(1 for item in scored if item.risk_tier == "MEDIUM")

    return DemoResetSeedResponse(
        status="reset_complete",
        seeded_count=len(scored),
        high_risk_count=high_cnt,
        medium_risk_count=med_cnt,
    )
