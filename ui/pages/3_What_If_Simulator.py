"""Streamlit Screen 4: What-If Courier Policy & INR ROI Simulator."""

from __future__ import annotations

import sys
from pathlib import Path
from typing import Any

import plotly.graph_objects as go
import streamlit as st

PROJECT_ROOT = Path(__file__).resolve().parents[2]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from ui.api_client import APIClientError, OrderRiskAPIClient
from ui.components.kpi_cards import (
    format_inr,
    inject_ui_styles,
    render_kpi_row,
    render_view_mode_sidebar,
)

st.set_page_config(
    page_title="TriageFlow · What-If Courier Simulator",
    page_icon="💰",
    layout="wide",
)
inject_ui_styles()

st.title("What-If Courier Policy Simulator")
st.caption(
    "Test manual distance and weight shipping rules on past orders to see whether they save "
    "or lose money."
)

client = OrderRiskAPIClient()
render_view_mode_sidebar()

PRESETS: dict[str, dict[str, Any]] = {
    "Balanced Guard": {
        "dist": 800,
        "weight": 5000,
        "cost": 120,
        "loss": 450,
        "desc": "Upgrades parcels shipping >=800 km OR >=5 kg under standard ₹450 RTO assumptions.",
    },
    "Long-Haul Only": {
        "dist": 1500,
        "weight": 12000,
        "cost": 120,
        "loss": 450,
        "desc": "Restricts upgrades to ultra-long interstate routes (>=1,500 km) or >=12 kg cargo.",
    },
    "High-Value Protection": {
        "dist": 600,
        "weight": 3000,
        "cost": 100,
        "loss": 750,
        "desc": (
            "Simulates premium orders with ₹750 cancellation exposure "
            "and negotiated ₹100 express rates."
        ),
    },
}

st.session_state.setdefault("sim_dist_cutoff", 800)
st.session_state.setdefault("sim_weight_cutoff", 5000)
st.session_state.setdefault("sim_express_cost", 120)
st.session_state.setdefault("sim_late_loss", 450)
st.session_state.setdefault("sim_active_preset", "Balanced Guard")

p_cols = st.columns(3)
for col, (preset_name, cfg) in zip(p_cols, PRESETS.items(), strict=False):
    with col:
        if st.button(preset_name, key=f"preset_{preset_name}", width="stretch"):
            st.session_state["sim_dist_cutoff"] = cfg["dist"]
            st.session_state["sim_weight_cutoff"] = cfg["weight"]
            st.session_state["sim_express_cost"] = cfg["cost"]
            st.session_state["sim_late_loss"] = cfg["loss"]
            st.session_state["sim_active_preset"] = preset_name

active_desc = PRESETS.get(
    st.session_state.get("sim_active_preset", "Balanced Guard"), PRESETS["Balanced Guard"]
)["desc"]
st.caption(f"Active Preset Rule ({st.session_state['sim_active_preset']}): {active_desc}")

with st.sidebar:
    st.divider()
    st.subheader("Shipping Rule Parameters")
    distance_cutoff_km = st.slider(
        "Distance Cutoff (km)",
        min_value=200,
        max_value=2500,
        step=50,
        key="sim_dist_cutoff",
    )
    weight_cutoff_g = st.slider(
        "Parcel Weight Cutoff (g)",
        min_value=500,
        max_value=20000,
        step=500,
        key="sim_weight_cutoff",
    )
    st.subheader("Unit Economics (INR)")
    express_cost = st.slider(
        "Express Courier Upgrade Cost (₹)",
        min_value=50,
        max_value=300,
        step=10,
        key="sim_express_cost",
    )
    avg_late_loss = st.slider(
        "Average Late / Return Loss (₹)",
        min_value=200,
        max_value=1000,
        step=25,
        key="sim_late_loss",
    )

try:
    sim = client.simulate_policy(
        {
            "distance_cutoff_km": float(distance_cutoff_km),
            "weight_cutoff_g": float(weight_cutoff_g),
            "express_upgrade_cost_inr": float(express_cost),
            "avg_late_loss_inr": float(avg_late_loss),
        }
    )
except APIClientError as exc:
    st.error(str(exc))
    st.stop()

ai_benchmark_net = 24750.0
try:
    summary = client.get_dashboard_summary()
    ai_benchmark_net = float(
        summary.get("model_card", {})
        .get("validation_metrics", {})
        .get("calibrated_lightgbm", {})
        .get("inr_impact_cost_optimal", {})
        .get("net_savings_inr", 24750.0)
    )
except APIClientError:
    pass

orders_impacted = int(sim["orders_impacted"])
late_prevented = float(sim["late_deliveries_prevented"])
added_spend = float(sim["added_freight_spend_inr"])
gross_prevented = float(sim["gross_loss_prevented_inr"])
net_savings = float(sim["net_inr_savings"])
holdout_orders = int(sim["holdout_orders"])

render_kpi_row(
    [
        {
            "label": "Orders Affected",
            "value": f"{orders_impacted:,}",
            "subtitle": (
                f"{orders_impacted / max(holdout_orders, 1) * 100:.1f}% "
                f"of {holdout_orders:,} holdout orders"
            ),
            "accent": "#0f172a",
        },
        {
            "label": "Late Deliveries Prevented",
            "value": f"{late_prevented:,.1f}",
            "subtitle": f"Out of {int(sim['true_late_captured']):,} flagged late orders",
            "accent": "#0284c7",
        },
        {
            "label": "Added Shipping Cost (₹)",
            "value": format_inr(added_spend),
            "subtitle": f"At {format_inr(express_cost)} per upgrade",
            "accent": "#d97706",
        },
        {
            "label": "Net Profit / Loss (₹)",
            "value": format_inr(net_savings),
            "subtitle": f"Gross loss avoided: {format_inr(gross_prevented)}",
            "accent": "#059669" if net_savings >= 0 else "#dc2626",
        },
    ]
)

left_chart, right_explain = st.columns([1.45, 1.0])

with left_chart:
    fig = go.Figure(
        go.Waterfall(
            name="INR Impact",
            orientation="v",
            measure=["relative", "relative", "total"],
            x=[
                "Gross Late Loss Avoided",
                "Added Express Freight Spend",
                "Net Financial Impact",
            ],
            textposition="outside",
            text=[
                format_inr(gross_prevented),
                format_inr(-added_spend),
                format_inr(net_savings),
            ],
            y=[gross_prevented, -added_spend, net_savings],
            increasing={"marker": {"color": "#059669"}},
            decreasing={"marker": {"color": "#dc2626"}},
            totals={"marker": {"color": "#0f172a"}},
        )
    )
    fig.update_layout(
        title="Policy Financial Waterfall (Holdout Benchmark)",
        yaxis_title="Amount (INR ₹)",
        height=420,
        margin={"l": 20, "r": 20, "t": 50, "b": 20},
    )
    st.plotly_chart(fig, width="stretch")

with right_explain:
    st.subheader("Plain-English Financial Takeaway")
    if net_savings >= 0:
        st.success(
            f"Upgrading shipments >= {distance_cutoff_km} km or >= {weight_cutoff_g} g "
            f"affects {orders_impacted:,} orders and yields +{format_inr(net_savings)} net, "
            f"while AI Smart Targeting (+{format_inr(ai_benchmark_net)} saved) dynamically "
            f"balances express upgrades against ₹5 customer ETA updates."
        )
    else:
        st.warning(
            f"Warning: Upgrading every parcel over {distance_cutoff_km} km or "
            f"{weight_cutoff_g:,} g upgrades {orders_impacted:,} mostly safe orders, "
            f"losing {format_inr(abs(net_savings))}. Compare this with AI Smart Targeting "
            f"(+{format_inr(ai_benchmark_net)} saved) which upgrades only truly risky shipments."
        )
