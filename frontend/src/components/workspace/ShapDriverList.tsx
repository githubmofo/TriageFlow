import { motion } from "framer-motion";
import type { ReasonItem } from "../../types/api";

interface ShapDriverListProps {
  reasons: ReasonItem[];
  compact?: boolean;
  technicalMode?: boolean;
}

function formatImpactLabel(impact: number): string {
  return impact >= 0.6 ? "Major Factor" : "Contributing Factor";
}

export function ShapDriverList({
  reasons,
  compact = false,
  technicalMode = false,
}: ShapDriverListProps) {
  if (!reasons.length) {
    return (
      <p className="text-xs italic text-[var(--ink-muted)]">
        All order attributes currently favor on-time delivery.
      </p>
    );
  }

  const maxImpact = Math.max(...reasons.map((r) => Math.abs(r.shap_impact)), 0.05);

  if (compact) {
    return (
      <ul className="flex flex-wrap gap-1.5" aria-label="Delay drivers">
        {reasons.map((item) => (
          <li
            key={item.feature}
            className="inline-flex items-center gap-1.5 rounded-[6px] border border-[var(--signal-high-border)] bg-[var(--signal-high-bg)] px-2 py-0.5 text-[11px] font-medium text-[var(--signal-high)]"
          >
            <span>{item.label}</span>
            <span className="font-mono-telemetry text-[10px] font-bold">
              {technicalMode
                ? `+${item.shap_impact.toFixed(2)}`
                : `· ${formatImpactLabel(item.shap_impact)}`}
            </span>
          </li>
        ))}
      </ul>
    );
  }

  return (
    <ul className="flex flex-col gap-2.5" aria-label="Order delay factors">
      {reasons.map((item, index) => {
        const widthPct = Math.min(100, Math.max(8, (item.shap_impact / maxImpact) * 100));
        return (
          <li
            key={item.feature}
            className="rounded-[10px] border border-[var(--border-hairline)] bg-[var(--surface-elevated)] p-2.5"
          >
            <div className="flex items-center justify-between gap-2 text-xs">
              <span className="font-medium text-[var(--ink-primary)]">
                {item.label}
              </span>
              <span className="font-mono-telemetry font-semibold text-[var(--signal-high)] shrink-0">
                {technicalMode
                  ? `+${item.shap_impact.toFixed(3)}`
                  : formatImpactLabel(item.shap_impact)}
              </span>
            </div>
            <div className="mt-1.5 h-1.5 w-full overflow-hidden rounded-full bg-[var(--surface-card)]">
              <motion.div
                initial={{ width: 0 }}
                animate={{ width: `${widthPct}%` }}
                transition={{
                  type: "spring",
                  stiffness: 240,
                  damping: 26,
                  delay: index * 0.05,
                }}
                className="h-full rounded-full bg-[var(--signal-high)]"
              />
            </div>
            {technicalMode && (
              <p className="mt-1 font-mono-telemetry text-[10px] text-[var(--ink-muted)]">
                {item.feature} = {item.feature_value.toFixed(2)}
              </p>
            )}
          </li>
        );
      })}
    </ul>
  );
}
