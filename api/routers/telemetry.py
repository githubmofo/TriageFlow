"""Day-1 privacy-first traffic & conversion funnel telemetry endpoints."""

from __future__ import annotations

import json
from datetime import UTC, datetime
from typing import Annotated

from fastapi import APIRouter, Depends
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from api.schemas import (
    TelemetryEventRequest,
    TelemetryEventResponse,
    TelemetryFunnelResponse,
)
from src.core.database import AnalyticsEvent, get_db

router = APIRouter(prefix="/v1/telemetry", tags=["telemetry"])

_CONVERSION_EVENTS = ("order_scored", "manifest_audited", "action_logged")


@router.post("/event", response_model=TelemetryEventResponse)
def record_telemetry_event(
    payload: TelemetryEventRequest,
    db: Annotated[Session, Depends(get_db)],
) -> TelemetryEventResponse:
    """Persist one consented anonymous analytics event without PII."""
    now_utc = datetime.now(UTC)
    clean_meta = {str(k)[:32]: str(v)[:128] for k, v in list(payload.metadata.items())[:8]}
    row = AnalyticsEvent(
        event_name=payload.event_name,
        page_path=payload.page_path[:128],
        session_id=payload.session_id[:64],
        metadata_json=json.dumps(clean_meta),
        created_at=now_utc,
    )
    db.add(row)
    db.commit()
    return TelemetryEventResponse(recorded=True, event_name=payload.event_name, created_at=now_utc)


@router.get("/funnel", response_model=TelemetryFunnelResponse)
def get_telemetry_funnel(
    db: Annotated[Session, Depends(get_db)],
) -> TelemetryFunnelResponse:
    """Summarize live traffic views and high-intent operational conversions."""
    total_events = int(db.scalar(select(func.count(AnalyticsEvent.id))) or 0)
    unique_sessions = int(
        db.scalar(select(func.count(func.distinct(AnalyticsEvent.session_id)))) or 0
    )

    event_rows = db.execute(
        select(AnalyticsEvent.event_name, func.count(AnalyticsEvent.id))
        .group_by(AnalyticsEvent.event_name)
    ).all()
    counts_by_event = {str(name): int(cnt) for name, cnt in event_rows}

    page_rows = db.execute(
        select(AnalyticsEvent.page_path, func.count(AnalyticsEvent.id))
        .where(AnalyticsEvent.event_name == "page_view")
        .group_by(AnalyticsEvent.page_path)
        .order_by(func.count(AnalyticsEvent.id).desc())
        .limit(8)
    ).all()
    top_pages = [{"path": str(path), "views": int(cnt)} for path, cnt in page_rows]

    converting_sessions = int(
        db.scalar(
            select(func.count(func.distinct(AnalyticsEvent.session_id))).where(
                AnalyticsEvent.event_name.in_(_CONVERSION_EVENTS)
            )
        )
        or 0
    )
    conversion_rate_pct = (
        round((converting_sessions / unique_sessions) * 100.0, 2) if unique_sessions > 0 else 0.0
    )

    return TelemetryFunnelResponse(
        total_events=total_events,
        unique_sessions=unique_sessions,
        counts_by_event=counts_by_event,
        top_pages=top_pages,
        conversion_rate_pct=conversion_rate_pct,
    )
