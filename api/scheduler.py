"""Hourly APScheduler job scanning unreviewed High-Risk orders and posting alerts."""

from __future__ import annotations

import logging
from typing import Any

import httpx
from apscheduler.schedulers.background import BackgroundScheduler
from sqlalchemy import select
from sqlalchemy.orm import Session, sessionmaker

from src.core import database as db_module
from src.core.config_loader import get_settings
from src.core.database import ScoredOrder

logger = logging.getLogger(__name__)


def scan_unreviewed_high_risk_orders(
    session_factory: sessionmaker[Session] | None = None,
    webhook_url: str | None = None,
) -> dict[str, Any]:
    """Alert on HIGH-risk orders still in PENDING_REVIEW status."""
    factory = session_factory or db_module.SessionLocal
    target_webhook = (
        webhook_url if webhook_url is not None else get_settings().ALERT_WEBHOOK_URL
    ).strip()

    with factory() as session:
        pending = list(
            session.scalars(
                select(ScoredOrder)
                .where(
                    ScoredOrder.risk_tier == "HIGH",
                    ScoredOrder.status == "PENDING_REVIEW",
                )
                .order_by(ScoredOrder.risk_score.desc())
            )
        )

    total_exposure = round(sum(float(item.expected_loss_inr) for item in pending), 2)
    payload: dict[str, Any] = {
        "event": "unreviewed_high_risk_orders",
        "pending_high_risk_count": len(pending),
        "total_expected_loss_inr": total_exposure,
        "top_order_ids": [item.order_id for item in pending[:10]],
    }

    if pending:
        logger.warning(
            "OPS ALERT: %d HIGH-risk orders awaiting review | exposure=Rs %.2f",
            len(pending),
            total_exposure,
        )
        if target_webhook:
            try:
                httpx.post(target_webhook, json=payload, timeout=5.0)
            except httpx.HTTPError as exc:
                logger.warning("Failed posting alert webhook: %s", exc)
    else:
        logger.info("Scheduled scan complete: 0 unreviewed HIGH-risk orders pending.")

    return payload


def create_scheduler(
    session_factory: sessionmaker[Session] | None = None,
) -> BackgroundScheduler:
    """Configure the 60-minute interval APScheduler job."""
    scheduler = BackgroundScheduler(timezone="UTC")
    scheduler.add_job(
        func=scan_unreviewed_high_risk_orders,
        trigger="interval",
        minutes=60,
        kwargs={"session_factory": session_factory},
        id="scan_unreviewed_high_risk_orders",
        replace_existing=True,
    )
    return scheduler
