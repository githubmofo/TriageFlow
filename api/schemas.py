"""Pydantic v2 request and response contracts for the Order Risk FastAPI service."""

from __future__ import annotations

from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

from src.core.config_loader import get_settings

ActionCode = Literal[
    "PRIORITY_PACKED",
    "COURIER_UPGRADED",
    "CUSTOMER_NOTIFIED",
    "NO_INTERVENTION_NEEDED",
]

TelemetryEventName = Literal[
    "page_view",
    "demo_seeded",
    "order_scored",
    "manifest_audited",
    "action_logged",
    "simulation_run",
    "not_found_hit",
]


class OrderScoreRequest(BaseModel):
    """Pre-dispatch order payload accepted by POST /v1/score-order."""

    model_config = ConfigDict(extra="allow")

    order_id: str = Field(..., min_length=1, max_length=64)
    order_purchase_timestamp: datetime
    order_estimated_delivery_date: datetime
    item_count: int = Field(default=1, ge=1)
    total_price: float = Field(..., gt=0)
    total_freight: float = Field(..., ge=0)
    total_weight_g: float | None = Field(default=None, ge=0)
    total_volume_cm3: float | None = Field(default=None, ge=0)
    seller_id: str = Field(..., min_length=1, max_length=64)
    primary_category: str | None = Field(default=None, max_length=128)
    customer_state: str = Field(..., min_length=2, max_length=8)
    seller_state: str = Field(..., min_length=2, max_length=8)
    cust_lat: float | None = None
    cust_lng: float | None = None
    seller_lat: float | None = None
    seller_lng: float | None = None
    distance_km: float | None = Field(default=None, ge=0)

    @model_validator(mode="after")
    def block_forbidden_leakage_fields(self) -> OrderScoreRequest:
        """Reject post-purchase leakage fields and populated bot honeypots."""
        extras = self.model_extra or {}
        honeypot = extras.get("website")
        if isinstance(honeypot, str) and honeypot.strip():
            raise ValueError("Automated spam submission rejected.")

        forbidden = set(get_settings().forbidden_leakage_columns) | {
            "order_status",
            "is_late",
        }
        leaked = sorted(set(extras.keys()).intersection(forbidden))
        if leaked:
            raise ValueError(
                f"Forbidden post-purchase fields rejected at scoring boundary: {leaked}"
            )
        return self


class ReasonItem(BaseModel):
    feature: str
    label: str
    shap_impact: float
    feature_value: float


class OrderScoreResponse(BaseModel):
    order_id: str
    risk_score: float = Field(..., ge=0.0, le=1.0)
    risk_pct: str
    risk_tier: str
    action_code: str
    action_label: str
    expected_loss_inr: float
    expected_net_savings_inr: float
    reasons: list[ReasonItem]
    persisted: bool


class BatchAuditResponse(BaseModel):
    total_orders: int
    high_risk_count: int
    medium_risk_count: int
    low_risk_count: int
    total_expected_savings_inr: float
    orders: list[OrderScoreResponse]


class TriageQueueItem(BaseModel):
    order_id: str
    scored_at: datetime
    seller_id: str
    seller_state: str
    customer_state: str
    primary_category: str | None
    distance_km: float | None
    promised_sla_days: float | None
    order_value_inr: float
    risk_score: float
    risk_tier: str
    action_code: str
    action_label: str
    expected_loss_inr: float
    expected_net_savings_inr: float
    reasons: list[ReasonItem]
    status: str
    last_action_taken: str | None = None
    last_action_by: str | None = None
    last_action_notes: str | None = None
    last_action_at: datetime | None = None


class TriageQueueResponse(BaseModel):
    total_items: int
    items: list[TriageQueueItem]


class LogActionRequest(BaseModel):
    order_id: str = Field(..., min_length=1, max_length=64)
    action_taken: ActionCode
    operator_name: str = Field(default="Ops_Manager", min_length=1, max_length=64)
    notes: str | None = Field(default=None, max_length=1000)


class DemoResetSeedResponse(BaseModel):
    status: str
    seeded_count: int
    high_risk_count: int
    medium_risk_count: int


class LogActionResponse(BaseModel):
    action_id: int
    order_id: str
    action_taken: str
    operator_name: str
    notes: str | None
    order_status: str
    created_at: datetime


class PolicySimulationRequest(BaseModel):
    distance_cutoff_km: float = Field(default=800.0, ge=0.0)
    weight_cutoff_g: float = Field(default=5000.0, ge=0.0)
    express_upgrade_cost_inr: float = Field(default=120.0, ge=0.0)
    avg_late_loss_inr: float = Field(default=450.0, gt=0.0)


class PolicySimulationResponse(BaseModel):
    holdout_orders: int
    holdout_late_orders: int
    baseline_holdout_loss_inr: float
    orders_impacted: int
    true_late_captured: int
    late_deliveries_prevented: float
    added_freight_spend_inr: float
    gross_loss_prevented_inr: float
    net_inr_savings: float


class DashboardSummaryResponse(BaseModel):
    total_scored_orders: int
    high_risk_count: int
    medium_risk_count: int
    low_risk_count: int
    pending_review_count: int
    actioned_count: int
    action_completion_rate: float
    total_expected_loss_inr: float
    total_expected_net_savings_inr: float
    model_card: dict[str, Any]


class TelemetryEventRequest(BaseModel):
    event_name: TelemetryEventName
    page_path: str = Field(..., min_length=1, max_length=128)
    session_id: str = Field(..., min_length=4, max_length=64)
    metadata: dict[str, Any] = Field(default_factory=dict)


class TelemetryEventResponse(BaseModel):
    recorded: bool
    event_name: str
    created_at: datetime


class TelemetryFunnelResponse(BaseModel):
    total_events: int
    unique_sessions: int
    counts_by_event: dict[str, int]
    top_pages: list[dict[str, Any]]
    conversion_rate_pct: float
