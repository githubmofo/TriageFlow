import { motion } from "framer-motion";
import type { ReactNode } from "react";

interface WaybillCardProps {
  children: ReactNode;
  accentTone?: "high" | "medium" | "low" | "info" | "neutral";
  eyebrow?: string;
  title?: string;
  headerRight?: ReactNode;
  footer?: ReactNode;
  className?: string;
  interactive?: boolean;
  onClick?: () => void;
}

const TONE_BAR_MAP: Record<NonNullable<WaybillCardProps["accentTone"]>, string> = {
  high: "bg-[var(--signal-high)]",
  medium: "bg-[var(--signal-medium)]",
  low: "bg-[var(--signal-low)]",
  info: "bg-[var(--signal-info)]",
  neutral: "bg-[var(--ink-primary)]",
};

export function WaybillCard({
  children,
  accentTone = "neutral",
  eyebrow,
  title,
  headerRight,
  footer,
  className = "",
  interactive = false,
  onClick,
}: WaybillCardProps) {
  const Component = interactive ? motion.article : motion.section;

  return (
    <Component
      initial={{ opacity: 0, y: 10 }}
      animate={{ opacity: 1, y: 0 }}
      transition={{ type: "spring", stiffness: 280, damping: 26, mass: 0.8 }}
      whileHover={interactive ? { y: -2 } : undefined}
      onClick={onClick}
      className={`waybill-surface p-5 min-w-0 overflow-hidden ${
        interactive
          ? "cursor-pointer transition-[box-shadow,border-color] duration-150 hover:border-[var(--border-strong)] hover:shadow-[var(--shadow-lift)]"
          : ""
      } ${className}`}
    >
      {/* Signature chamfer accent stripe */}
      <span
        aria-hidden="true"
        className={`absolute top-0 left-0 h-[3px] w-14 ${TONE_BAR_MAP[accentTone]}`}
      />

      {(eyebrow || title || headerRight) && (
        <header className="mb-3 flex items-start justify-between gap-3 min-w-0">
          <div className="min-w-0">
            {eyebrow && (
              <p className="font-mono-telemetry text-[11px] font-semibold uppercase tracking-[0.09em] text-[var(--ink-muted)] truncate">
                {eyebrow}
              </p>
            )}
            {title && (
              <h2 className="mt-0.5 text-base font-semibold text-[var(--ink-primary)] leading-snug">
                {title}
              </h2>
            )}
          </div>
          {headerRight && <div className="shrink-0">{headerRight}</div>}
        </header>
      )}

      <div className="min-w-0">{children}</div>

      {footer && (
        <footer className="waybill-perforation mt-4 pt-3 text-xs text-[var(--ink-secondary)]">
          {footer}
        </footer>
      )}
    </Component>
  );
}
