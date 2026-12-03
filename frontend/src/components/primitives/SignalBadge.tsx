import { motion } from "framer-motion";
import type { ActionCode } from "../../types/api";

export const ACTION_HUMAN_LABELS: Record<ActionCode, string> = {
  PRIORITY_PACKED: "Priority Packed",
  COURIER_UPGRADED: "Courier Upgraded",
  CUSTOMER_NOTIFIED: "Customer Notified",
  NO_INTERVENTION_NEEDED: "No Intervention Needed",
};

export function humanizeActionCode(code?: string | null): string {
  if (!code) return "Pending Review";
  const upper = code.toUpperCase() as ActionCode;
  return ACTION_HUMAN_LABELS[upper] ?? code.replaceAll("_", " ");
}

interface SignalBadgeProps {
  tier: string;
  pctLabel?: string;
}

const TIER_STYLES: Record<string, { box: string; dot: string }> = {
  HIGH: {
    box: "bg-[var(--signal-high-bg)] text-[var(--signal-high)] border-[var(--signal-high-border)]",
    dot: "bg-[var(--signal-high)]",
  },
  MEDIUM: {
    box: "bg-[var(--signal-medium-bg)] text-[var(--signal-medium)] border-[var(--signal-medium-border)]",
    dot: "bg-[var(--signal-medium)]",
  },
  LOW: {
    box: "bg-[var(--signal-low-bg)] text-[var(--signal-low)] border-[var(--signal-low-border)]",
    dot: "bg-[var(--signal-low)]",
  },
};

export function SignalBadge({ tier, pctLabel }: SignalBadgeProps) {
  const upper = tier.toUpperCase();
  const styles = TIER_STYLES[upper] ?? {
    box: "bg-[var(--surface-elevated)] text-[var(--ink-secondary)] border-[var(--border-hairline)]",
    dot: "bg-[var(--ink-muted)]",
  };

  return (
    <span
      className={`inline-flex items-center gap-1.5 rounded-full border px-2.5 py-1 font-mono-telemetry text-[11px] font-semibold tracking-wide ${styles.box}`}
    >
      <span
        aria-hidden="true"
        className={`h-1.5 w-1.5 rounded-full ${styles.dot}`}
      />
      <span>{upper} RISK</span>
      {pctLabel && <span>· {pctLabel}</span>}
    </span>
  );
}

const ACTION_BADGE_MAP: Record<
  ActionCode,
  { label: string; styleClass: string }
> = {
  PRIORITY_PACKED: {
    label: "⚡ PRIORITY PACKED",
    styleClass:
      "border-[var(--signal-info-border)] bg-[var(--signal-info-bg)] text-[var(--signal-info)]",
  },
  COURIER_UPGRADED: {
    label: "🚀 COURIER UPGRADED",
    styleClass:
      "border-[var(--signal-low-border)] bg-[var(--signal-low-bg)] text-[var(--signal-low)]",
  },
  CUSTOMER_NOTIFIED: {
    label: "💬 CUSTOMER NOTIFIED",
    styleClass:
      "border-[var(--signal-low-border)] bg-[var(--signal-info-bg)] text-[var(--signal-low)]",
  },
  NO_INTERVENTION_NEEDED: {
    label: "➖ NO INTERVENTION NEEDED",
    styleClass:
      "border-[var(--border-strong)] bg-[var(--surface-elevated)] text-[var(--ink-secondary)]",
  },
};

interface ActionStampProps {
  status: string;
  lastActionTaken?: string | null;
  animateIn?: boolean;
}

export function ActionStamp({
  status,
  lastActionTaken,
  animateIn = false,
}: ActionStampProps) {
  const code = (lastActionTaken ?? "").toUpperCase() as ActionCode;
  const spec = ACTION_BADGE_MAP[code];

  if (spec) {
    return (
      <motion.span
        initial={animateIn ? { scale: 1.3, opacity: 0, rotate: -4 } : false}
        animate={{ scale: 1, opacity: 1, rotate: 0 }}
        transition={{ type: "spring", stiffness: 400, damping: 16, mass: 0.7 }}
        className={`inline-flex items-center rounded-[6px] border px-2.5 py-0.5 font-mono-telemetry text-[10px] font-bold uppercase tracking-[0.06em] ${spec.styleClass}`}
      >
        {spec.label}
      </motion.span>
    );
  }

  const upper = status.toUpperCase();
  return (
    <span className="inline-flex items-center rounded-[4px] border border-[var(--border-hairline)] bg-[var(--surface-elevated)] px-2 py-0.5 font-mono-telemetry text-[10px] font-semibold uppercase tracking-[0.08em] text-[var(--ink-secondary)]">
      {upper}
    </span>
  );
}
