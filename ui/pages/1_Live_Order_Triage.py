"""Streamlit Screen 2: Live Order Triage, Batch Manifest Audit & Test Single Order."""

from __future__ import annotations

import html
import sys
from datetime import datetime, timedelta
from pathlib import Path

import pandas as pd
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
from ui.components.risk_badges import (
    ACTION_HUMAN_LABELS,
    format_reason_pills,
    humanize_action_code,
    render_action_badge,
    render_risk_badge,
)

st.set_page_config(page_title="TriageFlow · Live Order Triage", page_icon="🚦", layout="wide")
inject_ui_styles()

st.title("Live Order Triage & Batch Manifest Audit")
st.info(
    "Step 1: Filter High-Risk orders → Step 2: Check plain-English delay reasons → "
    "Step 3: Stamp the exact warehouse action taken"
)

client = OrderRiskAPIClient()
sample_manifest_path = PROJECT_ROOT / "data" / "samples" / "sample_manifest_100.csv"
view_mode = render_view_mode_sidebar()
is_tech = view_mode == "Technical View"

try:
    client.health_check()
except APIClientError as exc:
    st.error(str(exc))
    st.stop()

try:
    all_queue_items = client.get_triage_queue(risk_tier="ALL").get("items", [])
    dash_summary = client.get_dashboard_summary()
except APIClientError:
    all_queue_items = []
    dash_summary = {}

high_pending_cnt = sum(
    1
    for r in all_queue_items
    if r.get("risk_tier") == "HIGH" and r.get("status") == "PENDING_REVIEW"
)
total_actioned_cnt = int(
    dash_summary.get(
        "actioned_count",
        sum(1 for r in all_queue_items if r.get("status") == "ACTIONED"),
    )
)
upgraded_packed_cnt = sum(
    1
    for r in all_queue_items
    if r.get("last_action_taken") in {"COURIER_UPGRADED", "PRIORITY_PACKED"}
)
protected_value_inr = sum(
    float(r.get("expected_net_savings_inr", 0.0))
    for r in all_queue_items
    if r.get("status") == "ACTIONED" and r.get("last_action_taken") != "NO_INTERVENTION_NEEDED"
)

render_kpi_row(
    [
        {
            "label": "High-Risk Pending",
            "value": f"{high_pending_cnt:,}",
            "subtitle": "Urgent parcels awaiting floor action",
            "accent": "#dc2626",
        },
        {
            "label": "Total Actioned",
            "value": f"{total_actioned_cnt:,}",
            "subtitle": "Orders stamped by warehouse team",
            "accent": "#059669",
        },
        {
            "label": "Upgraded / Priority Packed",
            "value": f"{upgraded_packed_cnt:,}",
            "subtitle": "Physical dispatch interventions",
            "accent": "#0284c7",
        },
        {
            "label": "Protected Value (₹)",
            "value": format_inr(protected_value_inr),
            "subtitle": "Net savings on actioned shipments",
            "accent": "#059669",
        },
    ]
)

tab_queue, tab_batch, tab_single = st.tabs(
    ["Warehouse Action Queue", "Batch Manifest CSV Audit", "Test Single Order"]
)

OUTCOME_FILTERS = [
    "ALL",
    "PENDING_REVIEW",
    "PRIORITY_PACKED",
    "COURIER_UPGRADED",
    "CUSTOMER_NOTIFIED",
    "NO_INTERVENTION_NEEDED",
]

with tab_queue:
    f1, f2 = st.columns([1, 2.5])
    with f1:
        tier_filter = st.selectbox("Filter by Risk Tier", ["HIGH", "MEDIUM", "ALL"])
    with f2:
        outcome_filter = st.radio(
            "Filter by Exact Outcome",
            OUTCOME_FILTERS,
            horizontal=True,
            format_func=lambda code: (
                "All Outcomes"
                if code == "ALL"
                else ("Pending Review" if code == "PENDING_REVIEW" else humanize_action_code(code))
            ),
        )

    try:
        queue_res = client.get_triage_queue(
            risk_tier=tier_filter,
            action_taken=outcome_filter,
        )
        items = queue_res.get("items", [])
    except APIClientError as exc:
        st.error(str(exc))
        items = []

    if not items:
        st.info(
            "No orders match these filters. Upload a CSV in Batch Manifest CSV Audit or click "
            "Reset & Seed 100 Demo Orders in the sidebar."
        )
    else:
        st.caption(f"Showing {len(items)} prioritized shipments (highest risk first).")
        for item in items[:20]:
            route = f"{item['seller_state']} -> {item['customer_state']}"
            badge_html = render_risk_badge(item["risk_tier"], f"{item['risk_score'] * 100:.1f}%")
            action_badge_html = render_action_badge(item["status"], item.get("last_action_taken"))
            pills_html = format_reason_pills(item.get("reasons", []), technical_view=is_tech)

            if item["status"] == "ACTIONED" and item.get("last_action_taken"):
                exec_label = html.escape(humanize_action_code(item.get("last_action_taken")))
                exec_by = html.escape(str(item.get("last_action_by") or "Ops_Manager"))
                note_raw = (item.get("last_action_notes") or "").strip()
                note_part = f" · Note: <em>{html.escape(note_raw)}</em>" if note_raw else ""
                footer_html = (
                    f'<strong style="color:#047857;">Executed:</strong> {exec_label} '
                    f"&middot; by <strong>{exec_by}</strong>{note_part}"
                )
            else:
                footer_html = (
                    f"<strong>Recommended:</strong> {html.escape(item['action_label'])} "
                    f"(Est. Net Savings: "
                    f"<strong>{format_inr(item['expected_net_savings_inr'])}</strong>)"
                )

            st.markdown(
                f"""
                <div style="border:1px solid #e2e8f0;border-radius:6px;padding:12px 14px;
                            margin-bottom:6px;background:#ffffff;">
                    <div style="display:flex;justify-content:space-between;align-items:center;
                                flex-wrap:wrap;gap:6px;">
                        <div>
                            <strong>{html.escape(item["order_id"])}</strong> &nbsp;|&nbsp;
                            Route: <strong>{html.escape(route)}</strong> &nbsp;|&nbsp;
                            Value: <strong>{format_inr(item["order_value_inr"])}</strong>
                        </div>
                        <div style="display:flex;gap:6px;align-items:center;">
                            {badge_html}
                            {action_badge_html}
                        </div>
                    </div>
                    <div style="margin-top:6px;">{pills_html}</div>
                    <div style="margin-top:6px;font-size:0.86rem;color:#0f172a;">
                        {footer_html}
                    </div>
                </div>
                """,
                unsafe_allow_html=True,
            )

            if item["status"] == "PENDING_REVIEW":
                b1, b2, b3, b4 = st.columns(4)
                quick_actions = [
                    (b1, "⚡ Priority Packed", "PRIORITY_PACKED", "1-click priority packing"),
                    (b2, "🚀 Courier Upgraded", "COURIER_UPGRADED", "1-click express upgrade"),
                    (b3, "💬 Customer Notified", "CUSTOMER_NOTIFIED", "1-click ETA notification"),
                    (
                        b4,
                        "➖ No Intervention Needed",
                        "NO_INTERVENTION_NEEDED",
                        "1-click monitor only",
                    ),
                ]
                for col, btn_label, code, default_note in quick_actions:
                    with col:
                        if st.button(
                            btn_label,
                            key=f"{code}_{item['order_id']}",
                            width="stretch",
                        ):
                            try:
                                client.log_action(
                                    {
                                        "order_id": item["order_id"],
                                        "action_taken": code,
                                        "operator_name": "Ops_Manager",
                                        "notes": default_note,
                                    }
                                )
                                st.rerun()
                            except APIClientError as exc:
                                st.error(str(exc))

        st.divider()
        st.subheader("Custom Action & Notes Form")
        action_codes = list(ACTION_HUMAN_LABELS.keys())
        with st.form("log_action_form"):
            c1, c2 = st.columns(2)
            with c1:
                selected_order_id = st.selectbox(
                    "Order ID", options=[row["order_id"] for row in items]
                )
                action_taken = st.selectbox(
                    "Action Taken",
                    options=action_codes,
                    format_func=humanize_action_code,
                )
            with c2:
                operator_name = st.text_input("Operator Name", value="Ops_Manager")
                notes = st.text_input(
                    "Notes (Optional)", value="Reviewed before carrier pickup cutoff"
                )
            submit_action = st.form_submit_button("Submit Action", type="primary")

        if submit_action:
            try:
                logged = client.log_action(
                    {
                        "order_id": selected_order_id,
                        "action_taken": action_taken,
                        "operator_name": operator_name,
                        "notes": notes or None,
                    }
                )
                st.success(
                    f"Logged `{humanize_action_code(logged['action_taken'])}` "
                    f"for `{logged['order_id']}`."
                )
                st.rerun()
            except APIClientError as exc:
                st.error(str(exc))

with tab_batch:
    u1, u2 = st.columns([2, 1])
    with u1:
        uploaded = st.file_uploader("Upload Pre-Dispatch Order Manifest CSV", type=["csv"])
    with u2:
        st.write("")
        st.write("")
        load_sample = st.button(
            "Load Sample 100-Order Manifest",
            disabled=not sample_manifest_path.is_file(),
            width="stretch",
        )

    csv_payload: tuple[str, bytes] | None = None
    if uploaded is not None:
        csv_payload = (uploaded.name, uploaded.getvalue())
    elif load_sample and sample_manifest_path.is_file():
        csv_payload = ("sample_manifest_100.csv", sample_manifest_path.read_bytes())

    if csv_payload is not None:
        fname, fbytes = csv_payload
        try:
            audit_res = client.audit_manifest(fname, fbytes)
            st.session_state["last_batch_audit"] = audit_res
        except APIClientError as exc:
            st.error(str(exc))

    if "last_batch_audit" in st.session_state:
        res = st.session_state["last_batch_audit"]
        render_kpi_row(
            [
                {
                    "label": "Total Orders Audited",
                    "value": f"{res['total_orders']:,}",
                    "subtitle": "Sorted highest risk first",
                    "accent": "#0f172a",
                },
                {
                    "label": "High Risk",
                    "value": f"{res['high_risk_count']:,}",
                    "subtitle": "Priority warehouse attention",
                    "accent": "#dc2626",
                },
                {
                    "label": "Medium Risk",
                    "value": f"{res['medium_risk_count']:,}",
                    "subtitle": "Proactive ETA updates",
                    "accent": "#d97706",
                },
                {
                    "label": "Expected Net Savings",
                    "value": format_inr(res["total_expected_savings_inr"]),
                    "subtitle": "Across actionable orders",
                    "accent": "#059669",
                },
            ]
        )

        rows_export = []
        for o in res["orders"]:
            top_drivers = "; ".join(r["label"] for r in o.get("reasons", []))
            rows_export.append(
                {
                    "order_id": o["order_id"],
                    "risk_tier": o["risk_tier"],
                    "risk_pct": o["risk_pct"],
                    "risk_score": o["risk_score"],
                    "action_code": o["action_code"],
                    "action_label": o["action_label"],
                    "expected_loss_inr": o["expected_loss_inr"],
                    "expected_net_savings_inr": o["expected_net_savings_inr"],
                    "top_risk_drivers": top_drivers,
                }
            )
        export_df = pd.DataFrame(rows_export)
        st.dataframe(export_df, width="stretch", hide_index=True)
        st.download_button(
            "Download Annotated Risk Manifest CSV",
            data=export_df.to_csv(index=False).encode("utf-8"),
            file_name="annotated_order_risk_manifest.csv",
            mime="text/csv",
        )

with tab_single:
    if st.button("Fill High-Risk Sample Order", key="fill_high_risk_sample"):
        st.session_state["sim_seller_state"] = "SP"
        st.session_state["sim_customer_state"] = "AM"
        st.session_state["sim_distance_km"] = 2680.0
        st.session_state["sim_sla_days"] = 3.0
        st.session_state["sim_total_price"] = 4200.0
        st.session_state["sim_total_freight"] = 110.0
        st.session_state["sim_total_weight_g"] = 9800.0
        st.session_state["sim_item_count"] = 3

    with st.form("single_order_sim_form"):
        c1, c2, c3 = st.columns(3)
        with c1:
            seller_state = st.selectbox(
                "Seller State",
                ["SP", "RJ", "MG", "PR", "RS", "SC", "BA"],
                key="sim_seller_state",
            )
            customer_state = st.selectbox(
                "Customer State",
                ["AM", "PA", "CE", "PE", "BA", "RJ", "SP", "MG", "RS"],
                key="sim_customer_state",
            )
            distance_km = st.number_input(
                "Transit Distance (km)",
                min_value=5.0,
                max_value=5000.0,
                value=float(st.session_state.get("sim_distance_km", 1850.0)),
                step=50.0,
                key="sim_distance_km",
            )
        with c2:
            promised_sla_days = st.number_input(
                "Promised Delivery SLA (Days)",
                min_value=1.0,
                max_value=60.0,
                value=float(st.session_state.get("sim_sla_days", 6.0)),
                step=1.0,
                key="sim_sla_days",
            )
            total_price = st.number_input(
                "Order Merchandise Value (₹)",
                min_value=10.0,
                value=float(st.session_state.get("sim_total_price", 2800.0)),
                step=100.0,
                key="sim_total_price",
            )
            total_freight = st.number_input(
                "Freight Charge (₹)",
                min_value=0.0,
                value=float(st.session_state.get("sim_total_freight", 95.0)),
                step=10.0,
                key="sim_total_freight",
            )
        with c3:
            total_weight_g = st.number_input(
                "Parcel Weight (g)",
                min_value=50.0,
                value=float(st.session_state.get("sim_total_weight_g", 4500.0)),
                step=250.0,
                key="sim_total_weight_g",
            )
            item_count = st.number_input(
                "Item Count",
                min_value=1,
                value=int(st.session_state.get("sim_item_count", 2)),
                step=1,
                key="sim_item_count",
            )
            primary_category = st.selectbox(
                "Primary Category",
                [
                    "eletronicos",
                    "beleza_saude",
                    "cama_mesa_banho",
                    "moveis_decoracao",
                    "relogios_presentes",
                ],
            )

        with st.expander("Developer Guardrail Check", expanded=is_tech):
            inject_leakage = st.checkbox(
                "Inject forbidden leakage field (`order_delivered_customer_date`, tests HTTP 422)",
                value=False,
            )

        sim_submit = st.form_submit_button("Check Order Delay Risk", type="primary")

    if sim_submit:
        now = datetime.now().replace(microsecond=0)
        payload: dict[str, object] = {
            "order_id": f"sim_{now.strftime('%Y%m%d_%H%M%S')}",
            "order_purchase_timestamp": now.isoformat(),
            "order_estimated_delivery_date": (
                now + timedelta(days=float(promised_sla_days))
            ).isoformat(),
            "item_count": int(item_count),
            "total_price": float(total_price),
            "total_freight": float(total_freight),
            "total_weight_g": float(total_weight_g),
            "total_volume_cm3": float(total_weight_g * 3.0),
            "seller_id": "sim_seller_demo",
            "primary_category": primary_category,
            "customer_state": customer_state,
            "seller_state": seller_state,
            "distance_km": float(distance_km),
        }
        if inject_leakage:
            payload["order_delivered_customer_date"] = (now + timedelta(days=12)).isoformat()
        try:
            st.session_state["last_single_score"] = client.score_order(payload)
        except APIClientError as exc:
            st.error(str(exc))

    if "last_single_score" in st.session_state:
        score = st.session_state["last_single_score"]
        st.divider()
        st.markdown(
            render_risk_badge(score["risk_tier"], score["risk_pct"]),
            unsafe_allow_html=True,
        )
        render_kpi_row(
            [
                {
                    "label": "Predicted Delay Risk",
                    "value": score["risk_pct"],
                    "subtitle": f"Order ID: {score['order_id']}",
                    "accent": "#0f172a",
                },
                {
                    "label": "Expected Late Loss",
                    "value": format_inr(score["expected_loss_inr"]),
                    "subtitle": "Unmitigated risk exposure",
                    "accent": "#d97706",
                },
                {
                    "label": "Expected Net Savings",
                    "value": format_inr(score["expected_net_savings_inr"]),
                    "subtitle": score["action_code"],
                    "accent": "#059669",
                },
            ]
        )
        tone = "danger" if score["risk_tier"] == "HIGH" else "info"
        render_business_banner("Recommended Warehouse Action", score["action_label"], tone=tone)
        st.markdown("**Key Operational Risk Drivers:**")
        st.markdown(
            format_reason_pills(score.get("reasons", []), technical_view=is_tech),
            unsafe_allow_html=True,
        )
