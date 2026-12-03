"""Operations triage queue and mitigation action logging endpoints."""

from __future__ import annotations

import json
from datetime import UTC, datetime
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from api.schemas import (
    LogActionRequest,
    LogActionResponse,
    ReasonItem,
    TriageQueueItem,
    TriageQueueResponse,
)
from src.core.database import OpsAction, ScoredOrder, get_db

router = APIRouter(prefix="/v1", tags=["operations"])


@router.get("/triage-queue", response_model=TriageQueueResponse)
def get_triage_queue(
    db: Annotated[Session, Depends(get_db)],
    risk_tier: str = Query(default="ALL", description="HIGH, MEDIUM, LOW, or ALL"),
    order_status: str | None = Query(
        default=None,
        alias="status",
        description="Optional filter: PENDING_REVIEW, ACTIONED, AUTO_APPROVED",
    ),
    action_taken: str | None = Query(
        default=None,
        description="Optional filter: ALL, PENDING_REVIEW, or exact intervention code",
    ),
) -> TriageQueueResponse:
    """Return scored orders sorted by descending risk score (limit 200)."""
    stmt = select(ScoredOrder)
    if risk_tier.upper() != "ALL":
        stmt = stmt.where(ScoredOrder.risk_tier == risk_tier.upper())
    if order_status and order_status.upper() != "ALL":
        stmt = stmt.where(ScoredOrder.status == order_status.upper())
    if action_taken:
        norm_action = action_taken.strip().upper()
        if norm_action == "PENDING_REVIEW":
            stmt = stmt.where(ScoredOrder.status == "PENDING_REVIEW")
        elif norm_action != "ALL":
            stmt = stmt.where(ScoredOrder.last_action_taken == norm_action)

    stmt = stmt.order_by(ScoredOrder.risk_score.desc(), ScoredOrder.scored_at.desc()).limit(200)
    rows = list(db.scalars(stmt))

    items: list[TriageQueueItem] = []
    for row in rows:
        try:
            reasons_raw = json.loads(row.reasons_json)
        except json.JSONDecodeError:
            reasons_raw = []
        items.append(
            TriageQueueItem(
                order_id=row.order_id,
                scored_at=row.scored_at,
                seller_id=row.seller_id,
                seller_state=row.seller_state,
                customer_state=row.customer_state,
                primary_category=row.primary_category,
                distance_km=row.distance_km,
                promised_sla_days=row.promised_sla_days,
                order_value_inr=row.order_value_inr,
                risk_score=row.risk_score,
                risk_tier=row.risk_tier,
                action_code=row.action_code,
                action_label=row.action_label,
                expected_loss_inr=row.expected_loss_inr,
                expected_net_savings_inr=row.expected_net_savings_inr,
                reasons=[ReasonItem(**r) for r in reasons_raw],
                status=row.status,
                last_action_taken=row.last_action_taken,
                last_action_by=row.last_action_by,
                last_action_notes=row.last_action_notes,
                last_action_at=row.last_action_at,
            )
        )

    return TriageQueueResponse(total_items=len(items), items=items)


@router.post("/log-action", response_model=LogActionResponse)
def log_ops_action(
    payload: LogActionRequest,
    db: Annotated[Session, Depends(get_db)],
) -> LogActionResponse:
    """Record an operations intervention in both OpsAction audit history and ScoredOrder."""
    scored_order = db.scalar(select(ScoredOrder).where(ScoredOrder.order_id == payload.order_id))
    if scored_order is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Scored order '{payload.order_id}' not found.",
        )

    now_utc = datetime.now(UTC)
    action = OpsAction(
        order_id=payload.order_id,
        action_taken=payload.action_taken,
        operator_name=payload.operator_name,
        notes=payload.notes,
        created_at=now_utc,
    )
    scored_order.status = "ACTIONED"
    scored_order.last_action_taken = payload.action_taken
    scored_order.last_action_by = payload.operator_name
    scored_order.last_action_notes = payload.notes
    scored_order.last_action_at = now_utc

    db.add(action)
    db.commit()
    db.refresh(action)

    return LogActionResponse(
        action_id=action.id,
        order_id=action.order_id,
        action_taken=action.action_taken,
        operator_name=action.operator_name,
        notes=action.notes,
        order_status=scored_order.status,
        created_at=action.created_at,
    )
