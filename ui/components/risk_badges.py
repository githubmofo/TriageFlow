"""Traffic-light risk badges, parcel action outcome badges, and SHAP driver pills."""

from __future__ import annotations

import html
from typing import Any

TIER_PALETTE: dict[str, tuple[str, str, str]] = {
    "HIGH": ("#fef2f2", "#b91c1c", "#fecaca"),
    "MEDIUM": ("#fffbeb", "#b45309", "#fde68a"),
    "LOW": ("#ecfdf5", "#047857", "#a7f3d0"),
}

ACTION_HUMAN_LABELS: dict[str, str] = {
    "PRIORITY_PACKED": "Priority Packed",
    "COURIER_UPGRADED": "Courier Upgraded",
    "CUSTOMER_NOTIFIED": "Customer Notified",
    "NO_INTERVENTION_NEEDED": "No Intervention Needed",
}

ACTION_BADGE_STYLES: dict[str, tuple[str, str, str, str]] = {
    "PRIORITY_PACKED": ("#eff6ff", "#1d4ed8", "#bfdbfe", "⚡ PRIORITY PACKED"),
    "COURIER_UPGRADED": ("#ecfdf5", "#047857", "#a7f3d0", "🚀 COURIER UPGRADED"),
    "CUSTOMER_NOTIFIED": ("#f0fdfa", "#0f766e", "#99f6e4", "💬 CUSTOMER NOTIFIED"),
    "NO_INTERVENTION_NEEDED": ("#f1f5f9", "#475569", "#cbd5e1", "➖ NO INTERVENTION NEEDED"),
}


def humanize_action_code(action_code: str | None) -> str:
    """Return friendly warehouse label for an intervention code."""
    if not action_code:
        return "Pending Review"
    return ACTION_HUMAN_LABELS.get(action_code.upper(), action_code.replace("_", " ").title())


def render_action_badge(status: str, last_action_taken: str | None = None) -> str:
    """Return HTML markup for exact executed parcel action badge or pending status."""
    code = (last_action_taken or "").upper()
    if code in ACTION_BADGE_STYLES:
        bg, fg, border, label = ACTION_BADGE_STYLES[code]
    elif status.upper() == "ACTIONED":
        bg, fg, border, label = ("#ecfdf5", "#047857", "#a7f3d0", "✓ ACTIONED")
    else:
        bg, fg, border, label = ("#f8fafc", "#475569", "#cbd5e1", status.upper())

    return (
        f'<span style="display:inline-block;background:{bg};color:{fg};'
        f"border:1px solid {border};font-weight:700;font-size:0.76rem;"
        f'padding:2px 9px;border-radius:6px;">'
        f"{html.escape(label)}</span>"
    )


def render_risk_badge(risk_tier: str, risk_pct: str = "") -> str:
    """Return HTML markup for a traffic-light risk tier badge."""
    tier = risk_tier.upper()
    bg, fg, border = TIER_PALETTE.get(tier, ("#f1f5f9", "#334155", "#cbd5e1"))
    suffix = f" · {html.escape(risk_pct)}" if risk_pct else ""
    return (
        f'<span style="display:inline-block;background:{bg};color:{fg};'
        f"border:1px solid {border};font-weight:700;font-size:0.82rem;"
        f'padding:3px 10px;border-radius:999px;">'
        f"{html.escape(tier)} RISK{suffix}</span>"
    )


def format_reason_pills(
    reasons: list[dict[str, Any]],
    technical_view: bool = False,
) -> str:
    """Return HTML pill tags for SHAP drivers (impact labels in Business View)."""
    if not reasons:
        return (
            '<span style="color:#64748b;font-size:0.84rem;">'
            "All order attributes favor on-time delivery."
            "</span>"
        )

    pills: list[str] = []
    for item in reasons:
        label = html.escape(str(item.get("label", item.get("feature", ""))))
        impact = float(item.get("shap_impact", 0.0))
        if technical_view:
            tag_suffix = f"(+{impact:.2f})"
        else:
            tag_suffix = "· Major Factor" if impact >= 0.60 else "· Contributing Factor"

        pills.append(
            f'<span style="display:inline-block;background:#fff1f2;color:#9f1239;'
            f"border:1px solid #fecdd3;border-radius:6px;padding:3px 9px;"
            f'margin:2px 6px 2px 0;font-size:0.80rem;font-weight:600;">'
            f"{label} {tag_suffix}</span>"
        )
    return "".join(pills)
