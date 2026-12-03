"""Streamlit Screen 3: Seller & Route Delay Report."""

from __future__ import annotations

import html
import sys
from pathlib import Path

import pandas as pd
import plotly.express as px
import streamlit as st

PROJECT_ROOT = Path(__file__).resolve().parents[2]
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
    page_title="TriageFlow · Seller & Route Delay Report",
    page_icon="📊",
    layout="wide",
)
inject_ui_styles()

st.title("Seller & Route Delay Report")
st.caption(
    "Spot vendors with repeat dispatch delays and interstate shipping lanes losing the most "
    "delivery time and money."
)

client = OrderRiskAPIClient()
render_view_mode_sidebar()

try:
    scorecards = client.get_scorecards()
except APIClientError as exc:
    st.error(str(exc))
    st.stop()

sellers_df = pd.DataFrame(scorecards.get("top_risky_sellers", []))
corridors_df = pd.DataFrame(scorecards.get("top_risky_corridors", []))
global_rate = float(scorecards.get("global_late_rate", 0.0))

worst_seller_pct = float(sellers_df["late_rate"].max() * 100) if not sellers_df.empty else 0.0
worst_seller_lbl = (
    f"Seller #{str(sellers_df.iloc[0]['seller_id'])[:6]} "
    f"· {int(sellers_df.iloc[0]['orders'])} orders"
    if not sellers_df.empty
    else "N/A"
)
worst_corridor = str(corridors_df.iloc[0]["corridor"]) if not corridors_df.empty else "N/A"
worst_corridor_pct = (
    float(corridors_df.iloc[0]["late_rate"] * 100) if not corridors_df.empty else 0.0
)
total_exposure_inr = float(
    (corridors_df["estimated_loss_inr"].sum() if not corridors_df.empty else 0.0)
    + (sellers_df["estimated_loss_inr"].sum() if not sellers_df.empty else 0.0)
)

render_kpi_row(
    [
        {
            "label": "Storewide Late Rate",
            "value": f"{global_rate * 100:.2f}%",
            "subtitle": "Across all historical delivered orders",
            "accent": "#0f172a",
        },
        {
            "label": "Highest-Delay Seller",
            "value": f"{worst_seller_pct:.1f}%",
            "subtitle": worst_seller_lbl,
            "accent": "#dc2626",
        },
        {
            "label": "Most Delayed Route",
            "value": worst_corridor,
            "subtitle": f"Late delivery rate: {worst_corridor_pct:.1f}% (>=50 orders)",
            "accent": "#d97706",
        },
        {
            "label": "Total Delay Exposure (₹)",
            "value": format_inr(total_exposure_inr),
            "subtitle": "Top 15 slow sellers + top 15 routes",
            "accent": "#dc2626",
        },
    ]
)

render_business_banner(
    "How to Use This Report",
    "Review sellers marked 'Needs SLA Review' (>=25% late deliveries) for stricter warehouse "
    "pickup cutoffs, and route congested interstate lanes onto express air couriers.",
    tone="info",
)

left_col, right_col = st.columns(2)


def _format_seller_label(row: pd.Series) -> str:
    short_hex = str(row["seller_id"])[:6]
    state = (
        str(row["seller_state"]).strip()
        if "seller_state" in row and pd.notna(row["seller_state"]) and row["seller_state"]
        else ""
    )
    state_part = f" · {state}" if state else ""
    return f"Seller #{short_hex}{state_part} · {int(row['orders'])} orders"


with left_col:
    st.subheader("Top 15 High-Delay Sellers")
    if not sellers_df.empty:
        sellers_plot = sellers_df.copy()
        sellers_plot["seller_label"] = sellers_plot.apply(_format_seller_label, axis=1)

        for _, row in sellers_plot.head(10).iterrows():
            late_pct = float(row["late_rate"]) * 100.0
            needs_review = float(row["late_rate"]) >= 0.25
            badge_bg, badge_fg, badge_txt = (
                ("#fef2f2", "#b91c1c", "Needs SLA Review")
                if needs_review
                else ("#fffbeb", "#b45309", "Monitor")
            )
            bar_w = min(100.0, max(4.0, late_pct))
            st.markdown(
                f"""
                <div style="border:1px solid #e2e8f0;border-radius:6px;padding:10px 12px;
                            margin-bottom:6px;background:#ffffff;">
                    <div style="display:flex;justify-content:space-between;align-items:center;">
                        <strong style="font-size:0.86rem;">
                            {html.escape(str(row["seller_label"]))}
                        </strong>
                        <span style="background:{badge_bg};color:{badge_fg};font-weight:700;
                                     font-size:0.74rem;padding:2px 8px;border-radius:999px;">
                            {badge_txt}
                        </span>
                    </div>
                    <div style="margin-top:6px;height:6px;background:#f1f5f9;border-radius:999px;">
                        <div style="width:{bar_w:.1f}%;height:100%;background:#dc2626;
                                    border-radius:999px;"></div>
                    </div>
                    <div style="margin-top:5px;font-size:0.78rem;color:#475569;">
                        Late rate: <strong>{late_pct:.1f}%</strong>
                        ({int(row["late_orders"])} late) &middot;
                        Exposure: <strong>{format_inr(float(row["estimated_loss_inr"]))}</strong>
                    </div>
                </div>
                """,
                unsafe_allow_html=True,
            )

        st.download_button(
            "Download Underperforming Sellers CSV",
            data=sellers_df.to_csv(index=False).encode("utf-8"),
            file_name="top_risky_sellers_sla_review.csv",
            mime="text/csv",
        )
    else:
        st.info("No seller scorecard records available.")

with right_col:
    st.subheader("Top 15 Delayed State Routes")
    if not corridors_df.empty:
        corr_plot = corridors_df.copy()
        corr_plot["late_pct"] = corr_plot["late_rate"] * 100.0
        fig_c = px.bar(
            corr_plot.sort_values("late_pct", ascending=True),
            x="late_pct",
            y="corridor",
            orientation="h",
            color="estimated_loss_inr",
            color_continuous_scale="OrRd",
            labels={"late_pct": "Late Rate (%)", "corridor": "Route Corridor"},
            hover_data={"orders": True, "late_orders": True},
        )
        fig_c.update_layout(height=440, margin={"l": 10, "r": 10, "t": 20, "b": 10})
        st.plotly_chart(fig_c, width="stretch")

        display_corr = corridors_df.copy()
        display_corr["late_rate_pct"] = (display_corr["late_rate"] * 100).round(2)
        display_corr["estimated_loss"] = display_corr["estimated_loss_inr"].map(format_inr)
        st.dataframe(
            display_corr[["corridor", "orders", "late_orders", "late_rate_pct", "estimated_loss"]],
            width="stretch",
            hide_index=True,
        )
    else:
        st.info("No corridor scorecard records available.")
