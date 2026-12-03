"""Indian Rupee formatting, executive KPI cards, view toggle, and business insight banners."""

from __future__ import annotations

import html
from typing import Any

import streamlit as st


def format_inr(amount: float) -> str:
    """Format a numeric amount using Indian Rupee grouping (e.g., Rs 1,24,500)."""
    sign = "-" if amount < 0 else ""
    digits = str(round(abs(float(amount))))
    if len(digits) <= 3:
        return f"{sign}₹{digits}"

    last_three = digits[-3:]
    leading = digits[:-3]
    groups: list[str] = []
    while len(leading) > 2:
        groups.append(leading[-2:])
        leading = leading[:-2]
    if leading:
        groups.append(leading)
    formatted = ",".join(reversed(groups)) + "," + last_three
    return f"{sign}₹{formatted}"


def render_view_mode_sidebar() -> str:
    """Render shared Business View vs Technical View sidebar toggle."""
    with st.sidebar:
        st.markdown("## **TriageFlow**")
        st.caption("SMART DISPATCH ASSISTANT")
        mode = st.radio(
            "Display Mode",
            ["Business View", "Technical View"],
            index=0,
            key="ui_view_mode",
            help="Switch between plain-English operations copy and technical ML diagnostics.",
        )
    return str(mode)


def inject_ui_styles() -> None:
    """Inject clean Swiss-slate CSS styling across Streamlit pages."""
    st.markdown(
        """
        <style>
        .exec-card {
            background: #ffffff;
            border: 1px solid #e2e8f0;
            border-left: 4px solid #0f172a;
            border-radius: 6px;
            padding: 14px 16px;
            margin-bottom: 8px;
        }
        .exec-label {
            font-size: 0.76rem;
            font-weight: 700;
            text-transform: uppercase;
            letter-spacing: 0.04em;
            color: #475569;
            margin-bottom: 4px;
        }
        .exec-value {
            font-size: 1.55rem;
            font-weight: 700;
            color: #0f172a;
            line-height: 1.2;
        }
        .exec-sub {
            font-size: 0.78rem;
            color: #64748b;
            margin-top: 4px;
        }
        .biz-banner {
            border-radius: 6px;
            padding: 14px 18px;
            margin: 12px 0;
            border-left: 5px solid #0284c7;
            background: #f8fafc;
            border-top: 1px solid #e2e8f0;
            border-right: 1px solid #e2e8f0;
            border-bottom: 1px solid #e2e8f0;
        }
        .biz-banner h4 {
            margin: 0 0 4px 0;
            color: #0f172a;
            font-size: 1.0rem;
        }
        .biz-banner p {
            margin: 0;
            color: #334155;
            font-size: 0.90rem;
        }
        </style>
        """,
        unsafe_allow_html=True,
    )


def render_kpi_row(metrics: list[dict[str, Any]]) -> None:
    """Render a responsive row of styled executive metric cards with optional tooltips."""
    if not metrics:
        return
    cols = st.columns(len(metrics))
    for col, item in zip(cols, metrics, strict=False):
        label = html.escape(str(item.get("label", "")))
        value = html.escape(str(item.get("value", "")))
        subtitle = html.escape(str(item.get("subtitle", "")))
        accent = html.escape(str(item.get("accent", "#0f172a")))
        help_text = item.get("help")
        help_badge = (
            f' <span title="{html.escape(str(help_text))}" '
            'style="cursor:help;color:#0284c7;">ⓘ</span>'
            if help_text
            else ""
        )
        with col:
            st.markdown(
                f"""
                <div class="exec-card" style="border-left-color: {accent};">
                    <div class="exec-label">{label}{help_badge}</div>
                    <div class="exec-value">{value}</div>
                    <div class="exec-sub">{subtitle}</div>
                </div>
                """,
                unsafe_allow_html=True,
            )


def render_business_banner(title: str, body: str, tone: str = "info") -> None:
    """Render a plain-English financial or operational callout banner."""
    border_colors = {
        "success": "#059669",
        "warning": "#d97706",
        "danger": "#dc2626",
        "info": "#0284c7",
    }
    accent = border_colors.get(tone, "#0284c7")
    st.markdown(
        f"""
        <div class="biz-banner" style="border-left-color: {accent};">
            <h4>{html.escape(title)}</h4>
            <p>{html.escape(body)}</p>
        </div>
        """,
        unsafe_allow_html=True,
    )
