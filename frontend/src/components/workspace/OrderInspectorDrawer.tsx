import { AnimatePresence, motion } from "framer-motion";
import { ArrowRight, CheckCircle2, X } from "lucide-react";
import { useEffect, useState } from "react";
import { apiClient } from "../../lib/apiClient";
import { formatInr } from "../../lib/formatters";
import type { ActionCode, ModelCard, TriageQueueItem } from "../../types/api";
import { RiskGaugeDial } from "../charts/RiskGaugeDial";
import {
  ACTION_HUMAN_LABELS,
  ActionStamp,
  SignalBadge,
  humanizeActionCode,
} from "../primitives/SignalBadge";
import { TactileButton } from "../primitives/TactileButton";
import { ShapDriverList } from "./ShapDriverList";

interface OrderInspectorDrawerProps {
  order: TriageQueueItem | null;
  modelCard?: ModelCard;
  technicalMode?: boolean;
  onClose: () => void;
  onActionLogged: (
    orderId: string,
    newStatus: string,
    actionTaken: string,
    operatorName: string,
    notes: string | null
  ) => void;
}

const ACTION_OPTIONS: ActionCode[] = [
  "PRIORITY_PACKED",
  "COURIER_UPGRADED",
  "CUSTOMER_NOTIFIED",
  "NO_INTERVENTION_NEEDED",
];

export function OrderInspectorDrawer({
  order,
  modelCard,
  technicalMode = false,
  onClose,
  onActionLogged,
}: OrderInspectorDrawerProps) {
  const [actionTaken, setActionTaken] = useState<ActionCode>("COURIER_UPGRADED");
  const [operatorName, setOperatorName] = useState("Ops_Lead");
  const [notes, setNotes] = useState("");
  const [submitting, setSubmitting] = useState(false);
  const [feedback, setFeedback] = useState<string | null>(null);
  const [justStamped, setJustStamped] = useState(false);

  useEffect(() => {
    setFeedback(null);
    setJustStamped(false);
    setNotes("");
    if (order?.last_action_taken && order.last_action_taken in ACTION_HUMAN_LABELS) {
      setActionTaken(order.last_action_taken as ActionCode);
    } else if (order?.action_code === "PROACTIVE_ETA_NUDGE") {
      setActionTaken("CUSTOMER_NOTIFIED");
    } else if (order?.action_code === "PRIORITY_DISPATCH_AND_NUDGE") {
      setActionTaken("PRIORITY_PACKED");
    } else {
      setActionTaken("COURIER_UPGRADED");
    }
  }, [order]);

  useEffect(() => {
    if (!order) return;
    const onKeyDown = (e: KeyboardEvent) => {
      if (e.key === "Escape") onClose();
    };
    window.addEventListener("keydown", onKeyDown);
    return () => window.removeEventListener("keydown", onKeyDown);
  }, [order, onClose]);

  async function handleSubmit(e: React.FormEvent) {
    e.preventDefault();
    if (!order) return;
    setSubmitting(true);
    setFeedback(null);
    try {
      const cleanOp = operatorName.trim() || "Ops_Lead";
      const cleanNotes = notes.trim() || null;
      const res = await apiClient.logAction({
        order_id: order.order_id,
        action_taken: actionTaken,
        operator_name: cleanOp,
        notes: cleanNotes,
      });
      setJustStamped(true);
      setFeedback(
        `Executed ${humanizeActionCode(res.action_taken)} · by ${res.operator_name}.`
      );
      onActionLogged(
        order.order_id,
        res.order_status,
        res.action_taken,
        res.operator_name,
        res.notes
      );
    } catch (err) {
      setFeedback(
        err instanceof Error ? err.message : "Failed to log warehouse action."
      );
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <AnimatePresence>
      {order && (
        <div
          className="fixed inset-0 z-50 flex justify-end"
          role="dialog"
          aria-modal="true"
          aria-label={`Inspect order ${order.order_id}`}
        >
          <motion.div
            initial={{ opacity: 0 }}
            animate={{ opacity: 1 }}
            exit={{ opacity: 0 }}
            onClick={onClose}
            className="fixed inset-0 bg-[oklch(0.18_0.01_250/0.32)] backdrop-blur-[2px]"
          />

          <motion.aside
            initial={{ x: "100%" }}
            animate={{ x: 0 }}
            exit={{ x: "100%" }}
            transition={{ type: "spring", stiffness: 240, damping: 28, mass: 0.9 }}
            className="relative z-10 flex h-full w-full max-w-[480px] flex-col overflow-y-auto border-l border-[var(--border-hairline)] bg-[var(--surface-canvas)] p-6 shadow-[var(--shadow-lift)]"
          >
            <header className="flex items-start justify-between gap-3 border-b border-[var(--border-hairline)] pb-4">
              <div className="min-w-0">
                <div className="flex flex-wrap items-center gap-2">
                  <span className="font-mono-telemetry text-xs font-semibold text-[var(--ink-muted)]">
                    WAYBILL INSPECTOR
                  </span>
                  <ActionStamp
                    status={justStamped ? "ACTIONED" : order.status}
                    lastActionTaken={
                      justStamped ? actionTaken : order.last_action_taken
                    }
                    animateIn={justStamped}
                  />
                </div>
                <h2 className="mt-1 font-mono-telemetry text-lg font-bold text-[var(--ink-primary)] truncate">
                  {order.order_id}
                </h2>
                <p className="mt-1 flex items-center gap-1.5 text-xs text-[var(--ink-secondary)]">
                  <span>{order.seller_state}</span>
                  <ArrowRight className="h-3 w-3" aria-hidden="true" />
                  <span>{order.customer_state}</span>
                  <span>·</span>
                  <span className="font-mono-telemetry">
                    {order.distance_km?.toFixed(0) ?? "—"} km
                  </span>
                  <span>·</span>
                  <span className="font-mono-telemetry">
                    SLA {order.promised_sla_days?.toFixed(1) ?? "—"}d
                  </span>
                </p>
              </div>
              <button
                type="button"
                onClick={onClose}
                aria-label="Close order inspector"
                className="inline-flex h-10 w-10 shrink-0 items-center justify-center rounded-[10px] border border-[var(--border-hairline)] bg-[var(--surface-card)] text-[var(--ink-secondary)] cursor-pointer hover:text-[var(--ink-primary)] focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-[var(--signal-info)]"
              >
                <X className="h-4 w-4" aria-hidden="true" />
              </button>
            </header>

            <div className="mt-5 flex flex-col gap-5">
              <div className="rounded-[14px] border border-[var(--border-hairline)] bg-[var(--surface-card)] p-4">
                <div className="flex items-center justify-between gap-2 mb-2">
                  <SignalBadge
                    tier={order.risk_tier}
                    pctLabel={`${(order.risk_score * 100).toFixed(1)}%`}
                  />
                  <span className="font-mono-telemetry text-xs text-[var(--ink-secondary)]">
                    Value: {formatInr(order.order_value_inr)}
                  </span>
                </div>
                <RiskGaugeDial
                  score={order.risk_score}
                  mediumThreshold={modelCard?.thresholds?.medium_risk_threshold}
                  highThreshold={modelCard?.thresholds?.high_risk_threshold}
                />
                <div className="mt-3 grid grid-cols-2 gap-3 border-t border-[var(--border-hairline)] pt-3 text-xs">
                  <div>
                    <p className="text-[var(--ink-muted)]">Expected Exposure</p>
                    <p className="font-mono-telemetry text-sm font-bold text-[var(--signal-high)]">
                      {formatInr(order.expected_loss_inr)}
                    </p>
                  </div>
                  <div>
                    <p className="text-[var(--ink-muted)]">Est. Net Savings</p>
                    <p className="font-mono-telemetry text-sm font-bold text-[var(--signal-low)]">
                      {formatInr(order.expected_net_savings_inr)}
                    </p>
                  </div>
                </div>
              </div>

              <section aria-label="Delay root causes">
                <h3 className="font-mono-telemetry text-[11px] font-semibold uppercase tracking-[0.09em] text-[var(--ink-muted)] mb-2">
                  {technicalMode ? "Top SHAP Delay Drivers" : "Why This Order Is Risky"}
                </h3>
                <ShapDriverList reasons={order.reasons} technicalMode={technicalMode} />
              </section>

              <form
                onSubmit={handleSubmit}
                className="rounded-[14px] border border-[var(--border-hairline)] bg-[var(--surface-card)] p-4 flex flex-col gap-3"
              >
                <div>
                  <p className="font-mono-telemetry text-[11px] font-semibold uppercase tracking-[0.09em] text-[var(--ink-muted)]">
                    Recommended Action
                  </p>
                  <p className="mt-0.5 text-sm font-semibold text-[var(--ink-primary)]">
                    {order.action_label}
                  </p>
                </div>

                <label className="flex flex-col gap-1 text-xs font-medium text-[var(--ink-secondary)]">
                  Intervention Executed
                  <select
                    value={actionTaken}
                    onChange={(e) => setActionTaken(e.target.value as ActionCode)}
                    className="min-h-[40px] rounded-[8px] border border-[var(--border-hairline)] bg-[var(--surface-canvas)] px-3 text-sm text-[var(--ink-primary)] focus-visible:outline-2 focus-visible:outline-[var(--signal-info)]"
                  >
                    {ACTION_OPTIONS.map((opt) => (
                      <option key={opt} value={opt}>
                        {ACTION_HUMAN_LABELS[opt]}
                      </option>
                    ))}
                  </select>
                </label>

                <label className="flex flex-col gap-1 text-xs font-medium text-[var(--ink-secondary)]">
                  Operator Name
                  <input
                    type="text"
                    value={operatorName}
                    onChange={(e) => setOperatorName(e.target.value)}
                    className="min-h-[40px] rounded-[8px] border border-[var(--border-hairline)] bg-[var(--surface-canvas)] px-3 text-sm text-[var(--ink-primary)] focus-visible:outline-2 focus-visible:outline-[var(--signal-info)]"
                  />
                </label>

                <label className="flex flex-col gap-1 text-xs font-medium text-[var(--ink-secondary)]">
                  Warehouse Dispatch Notes
                  <input
                    type="text"
                    placeholder="e.g. Moved to express air manifest #14"
                    value={notes}
                    onChange={(e) => setNotes(e.target.value)}
                    className="min-h-[40px] rounded-[8px] border border-[var(--border-hairline)] bg-[var(--surface-canvas)] px-3 text-sm text-[var(--ink-primary)] focus-visible:outline-2 focus-visible:outline-[var(--signal-info)]"
                  />
                </label>

                <TactileButton type="submit" disabled={submitting}>
                  <CheckCircle2 className="h-4 w-4" aria-hidden="true" />
                  {submitting ? "Saving…" : "Stamp Warehouse Action"}
                </TactileButton>

                {feedback && (
                  <p className="rounded-[8px] border border-[var(--signal-low-border)] bg-[var(--signal-low-bg)] px-3 py-2 text-xs font-medium text-[var(--signal-low)]">
                    {feedback}
                  </p>
                )}
              </form>
            </div>
          </motion.aside>
        </div>
      )}
    </AnimatePresence>
  );
}
