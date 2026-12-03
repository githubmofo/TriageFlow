"""SQLAlchemy 2.0 ORM models, engine setup, and FastAPI DB session dependency."""

from __future__ import annotations

from collections.abc import Generator
from datetime import UTC, datetime
from typing import Any

from sqlalchemy import (
    DateTime,
    Float,
    ForeignKey,
    Integer,
    String,
    Text,
    create_engine,
    inspect,
    text,
)
from sqlalchemy.engine import Engine
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import DeclarativeBase, Mapped, Session, mapped_column, sessionmaker

from src.core.config_loader import get_settings


def _utcnow() -> datetime:
    return datetime.now(UTC)


class Base(DeclarativeBase):
    """Base declarative class for operational logging tables."""


class ScoredOrder(Base):
    """Persisted pre-dispatch order prediction and recommended triage action."""

    __tablename__ = "scored_orders"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    order_id: Mapped[str] = mapped_column(String(64), unique=True, index=True, nullable=False)
    scored_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=_utcnow, nullable=False
    )
    seller_id: Mapped[str] = mapped_column(String(64), index=True, nullable=False)
    seller_state: Mapped[str] = mapped_column(String(8), nullable=False)
    customer_state: Mapped[str] = mapped_column(String(8), nullable=False)
    primary_category: Mapped[str | None] = mapped_column(String(128), nullable=True)
    distance_km: Mapped[float | None] = mapped_column(Float, nullable=True)
    promised_sla_days: Mapped[float | None] = mapped_column(Float, nullable=True)
    order_value_inr: Mapped[float] = mapped_column(Float, nullable=False)
    risk_score: Mapped[float] = mapped_column(Float, index=True, nullable=False)
    risk_tier: Mapped[str] = mapped_column(String(16), index=True, nullable=False)
    action_code: Mapped[str] = mapped_column(String(64), nullable=False)
    action_label: Mapped[str] = mapped_column(String(255), nullable=False)
    expected_loss_inr: Mapped[float] = mapped_column(Float, nullable=False)
    expected_net_savings_inr: Mapped[float] = mapped_column(Float, nullable=False)
    reasons_json: Mapped[str] = mapped_column(Text, nullable=False, default="[]")
    status: Mapped[str] = mapped_column(
        String(32), index=True, nullable=False, default="PENDING_REVIEW"
    )
    last_action_taken: Mapped[str | None] = mapped_column(String(64), index=True, nullable=True)
    last_action_by: Mapped[str | None] = mapped_column(String(64), nullable=True)
    last_action_notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    last_action_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class OpsAction(Base):
    """Audit trail of warehouse/operations interventions taken on scored orders."""

    __tablename__ = "ops_actions"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    order_id: Mapped[str] = mapped_column(
        String(64), ForeignKey("scored_orders.order_id"), index=True, nullable=False
    )
    action_taken: Mapped[str] = mapped_column(String(64), nullable=False)
    operator_name: Mapped[str] = mapped_column(String(64), nullable=False)
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=_utcnow, nullable=False
    )


class AnalyticsEvent(Base):
    """Privacy-safe Day-1 traffic and conversion funnel events (no raw IP or PII)."""

    __tablename__ = "analytics_events"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    event_name: Mapped[str] = mapped_column(String(64), index=True, nullable=False)
    page_path: Mapped[str] = mapped_column(String(128), index=True, nullable=False)
    session_id: Mapped[str] = mapped_column(String(64), index=True, nullable=False)
    metadata_json: Mapped[str] = mapped_column(Text, nullable=False, default="{}")
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=_utcnow, nullable=False
    )


def build_engine(database_url: str | None = None) -> Engine:
    """Create a SQLAlchemy engine with SQLite concurrency args when needed."""
    url = database_url or get_settings().effective_database_url
    connect_args: dict[str, Any] = {"check_same_thread": False} if url.startswith("sqlite") else {}
    return create_engine(url, future=True, pool_pre_ping=True, connect_args=connect_args)


engine: Engine = build_engine()
SessionLocal: sessionmaker[Session] = sessionmaker(
    bind=engine, autoflush=False, autocommit=False, expire_on_commit=False
)


_SCORED_ORDER_MIGRATIONS: tuple[tuple[str, str], ...] = (
    ("last_action_taken", "VARCHAR(64)"),
    ("last_action_by", "VARCHAR(64)"),
    ("last_action_notes", "TEXT"),
    ("last_action_at", "DATETIME"),
)


def init_db(bind_engine: Engine | None = None) -> None:
    """Create tables if missing and apply lightweight SQLite-safe column migrations."""
    target = bind_engine or engine
    Base.metadata.create_all(bind=target)

    existing_cols = {col["name"] for col in inspect(target).get_columns("scored_orders")}
    for col_name, col_ddl in _SCORED_ORDER_MIGRATIONS:
        if col_name in existing_cols:
            continue
        try:
            with target.begin() as conn:
                conn.execute(text(f"ALTER TABLE scored_orders ADD COLUMN {col_name} {col_ddl}"))
        except SQLAlchemyError:
            pass


def get_db() -> Generator[Session, None, None]:
    """Yield a scoped SQLAlchemy Session per FastAPI request."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
