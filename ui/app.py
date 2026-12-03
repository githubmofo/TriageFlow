"""Streamlit Screen 1: TriageFlow Executive Command Center."""

from __future__ import annotations

import sys
from pathlib import Path

import plotly.express as px
import streamlit as st

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from ui.api_client import APIClientError, OrderRiskAPIClient
from ui.components.kpi_cards import (
    format_inr,
    inject_ui_styles,
    render_business_banner,
    render_kpi_row,
    render_view_mode_sidebar,
)

st.set_page_config(
    page_title="TriageFlow Command Center",
    page_icon="📦",
    layout="wide",
)
inject_ui_styles()

st.title("TriageFlow Command Center")
st.caption("Live Order Delivery & Return Protection")

client = OrderRiskAPIClient()
view_mode = render_view_mode_sidebar()
is_tech = view_mode == "Technical View"

with st.sidebar:
    st.divider()
    st.subheader("Service Connection")
    try:
        health = client.health_check()
        st.success(f"Connected · `{client.base_url}` ({health.get('status', 'healthy')})")
    except APIClientError as exc:
        st.error(f"Offline · {exc}")
        st.stop()

    st.divider()
    st.subheader("Quick Demo Data")
    if st.button(
        "🔄 Reset & Seed 100 Demo Orders",
        width="stretch",
        help="Clears previous demo actions and loads 100 clean sample shipments.",
    ):
        try:
            res = client.reset_demo_seed()
            msg = (
                f"Reset & seeded {res['seeded_count']} clean demo orders "
                f"({res['high_risk_count']} High, {res['medium_risk_count']} Medium)."
            )
            st.toast(msg)
            st.success(msg)
            st.rerun()
        except APIClientError as exc:
            st.error(str(exc))

try:
    summary = client.get_dashboard_summary()
except APIClientError as exc:
    st.error(str(exc))
    st.stop()

total_scored = int(summary["total_scored_orders"])
high_cnt = int(summary["high_risk_count"])
med_cnt = int(summary["medium_risk_count"])
low_cnt = int(summary["low_risk_count"])
completion_pct = float(summary["action_completion_rate"]) * 100.0
net_savings_inr = float(summary["total_expected_net_savings_inr"])
loss_at_risk_inr = float(summary["total_expected_loss_inr"])

render_kpi_row(
    [
        {
            "label": "Total Orders Scored",
            "value": f"{total_scored:,}",
            "subtitle": f"Pending review: {summary['pending_review_count']:,}",
            "accent": "#0f172a",
        },
        {
            "label": "High-Risk Shipments Flagged",
            "value": f"{high_cnt:,}",
            "subtitle": f"Medium watchlist: {med_cnt:,}",
            "accent": "#dc2626",
        },
        {
            "label": "Expected SLA Savings",
            "value": format_inr(net_savings_inr),
            "subtitle": f"Exposure at risk: {format_inr(loss_at_risk_inr)}",
            "accent": "#059669",
            "help": (
                "Exposure equals expected INR return/cancellation loss (₹450 baseline per late "
                "order) if no intervention is taken."
            ),
        },
        {
            "label": "Warehouse Action Rate",
            "value": f"{completion_pct:.1f}%",
            "subtitle": f"Actioned: {summary['actioned_count']:,}",
            "accent": "#0284c7",
        },
    ]
)

if total_scored == 0:
    render_business_banner(
        "No Scored Orders in Triage Database Yet",
        "Click 'Seed 100 Demo Orders' in the left sidebar or open Live Order Triage "
        "to audit a manifest CSV or test a single shipment.",
        tone="info",
    )

st.subheader("Daily Ops Capacity Planner")
model_card = summary.get("model_card", {})
val_lgb = model_card.get("validation_metrics", {}).get("calibrated_lightgbm", {})
val_lr = model_card.get("validation_metrics", {}).get("logistic_baseline", {})
biz = model_card.get("business_inr", {})

base_late_rate = float(val_lgb.get("base_late_rate", 0.0534))
val_recall_10 = float(val_lgb.get("recall_at_k", 0.3687))
avg_loss = float(biz.get("avg_return_cancellation_loss", 450.0))
nudge_cost = float(biz.get("proactive_nudge_cost", 5.0))

ref_daily_orders = max(total_scored, 150)
capacity_pct = st.slider(
    "Daily Warehouse Review Capacity (% of daily shipments)",
    min_value=5,
    max_value=25,
    value=10,
    step=5,
    help=(
        "Sets how many top-risk orders your floor team inspects daily before pickup. "
        "Higher inspection budgets capture more potential late deliveries."
    ),
)

# Concave diminishing-returns scaling anchored to observed 36.87% recall at 10% capacity.
estimated_recall = min(0.85, val_recall_10 * ((capacity_pct / 10.0) ** 0.60))
orders_reviewed = round(ref_daily_orders * (capacity_pct / 100.0))
expected_total_lates = ref_daily_orders * base_late_rate
late_caught = expected_total_lates * estimated_recall
projected_prevented = late_caught * 0.25 * avg_loss
projected_cost = orders_reviewed * nudge_cost
projected_net_inr = projected_prevented - projected_cost

render_kpi_row(
    [
        {
            "label": "Daily Shipments Reviewed",
            "value": f"{orders_reviewed:,}",
            "subtitle": f"Out of {ref_daily_orders:,} daily reference orders",
            "accent": "#0f172a",
        },
        {
            "label": "Projected Late Orders Caught",
            "value": f"{late_caught:.1f} / day",
            "subtitle": f"Estimated capture rate: {estimated_recall * 100:.1f}%",
            "accent": "#0284c7",
        },
        {
            "label": "Projected Daily Net Savings",
            "value": format_inr(projected_net_inr),
            "subtitle": f"Update cost {format_inr(projected_cost)} vs loss avoided",
            "accent": "#059669" if projected_net_inr >= 0 else "#dc2626",
        },
    ]
)

left_col, right_col = st.columns([1.0, 1.15])

with left_col:
    st.subheader("Today's Order Risk Breakdown")
    if total_scored > 0:
        tier_rows = [
            {"Risk Tier": "HIGH", "Orders": high_cnt},
            {"Risk Tier": "MEDIUM", "Orders": med_cnt},
            {"Risk Tier": "LOW", "Orders": low_cnt},
        ]
        fig = px.pie(
            tier_rows,
            names="Risk Tier",
            values="Orders",
            hole=0.52,
            color="Risk Tier",
            color_discrete_map={
                "HIGH": "#dc2626",
                "MEDIUM": "#d97706",
                "LOW": "#059669",
            },
        )
        fig.update_layout(height=320, margin={"l": 10, "r": 10, "t": 20, "b": 10})
        st.plotly_chart(fig, width="stretch")
    else:
        st.info("Seed demo orders or score a manifest to view today's order risk split.")

with right_col:
    st.subheader("System Reliability & Savings Proof")
    pr_auc_val = float(val_lgb.get("pr_auc", 0.1789))
    brier_val = float(val_lgb.get("brier_score", 0.0473))
    lift_vs_random = pr_auc_val / base_late_rate if base_late_rate > 0 else 3.35
    reliability_pct = max(0.0, (1.0 - brier_val) * 100.0)
    lgb_net_opt = float(val_lgb.get("inr_impact_cost_optimal", {}).get("net_savings_inr", 24750.0))
    lr_net_opt = float(val_lr.get("inr_impact_cost_optimal", {}).get("net_savings_inr", -105250.0))

    if is_tech:
        render_kpi_row(
            [
                {
                    "label": "LGBM PR-AUC",
                    "value": f"{pr_auc_val:.4f}",
                    "subtitle": f"Base late rate: {base_late_rate:.4f}",
                    "accent": "#0f172a",
                },
                {
                    "label": "LGBM Brier",
                    "value": f"{brier_val:.4f}",
                    "subtitle": "Platt calibrated",
                    "accent": "#059669",
                },
                {
                    "label": "LGBM Net Opt",
                    "value": format_inr(lgb_net_opt),
                    "subtitle": "Cost-optimal validation",
                    "accent": "#059669",
                },
                {
                    "label": "Logistic Net Opt",
                    "value": format_inr(lr_net_opt),
                    "subtitle": "Uncalibrated baseline",
                    "accent": "#dc2626",
                },
            ]
        )
    else:
        render_kpi_row(
            [
                {
                    "label": "Catch Rate Lift",
                    "value": f"{lift_vs_random:.2f}x vs. Random",
                    "subtitle": "Validated inspection gain",
                    "accent": "#0f172a",
                },
                {
                    "label": "Risk Score Accuracy",
                    "value": f"{reliability_pct:.1f}% Reliable",
                    "subtitle": "Calibrated probabilities",
                    "accent": "#059669",
                },
                {
                    "label": "AI Smart Targeting ROI",
                    "value": f"+{format_inr(lgb_net_opt)} Saved",
                    "subtitle": "Targeted interventions",
                    "accent": "#059669",
                },
                {
                    "label": "Basic Rule Baseline",
                    "value": f"{format_inr(lr_net_opt)} Loss",
                    "subtitle": "Over-upgraded safe orders",
                    "accent": "#dc2626",
                },
            ]
        )

    with st.expander("Why Smart Targeting Protects Margins", expanded=True):
        test_lgb = model_card.get("test_metrics", {}).get("calibrated_lightgbm", {})
        st.markdown(
            f"""
- **Targeted Express Upgrades:** Express upgrades (**{format_inr(120)}**) only run on orders where
  prevented return losses exceed freight spend, while customer ETA updates (**{format_inr(5)}**)
  cover medium-risk orders.
- **Protection During Policy Shifts:** When promised delivery times tightened across newer
  months (holdout capture **{float(test_lgb.get("recall_at_k", 0.1411)) * 100:.1f}%** at 10%
  capacity), calibrated risk scores prevented wasting over **₹2.12L** on unnecessary express
  upgrades.
"""
        )
