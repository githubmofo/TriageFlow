import { motion } from "framer-motion";
import type { ReactNode } from "react";

interface TactileButtonProps {
  children: ReactNode;
  onClick?: () => void;
  type?: "button" | "submit" | "reset";
  variant?: "primary" | "secondary" | "danger" | "ghost";
  size?: "sm" | "md";
  disabled?: boolean;
  className?: string;
  ariaLabel?: string;
}

const VARIANT_CLASSES: Record<NonNullable<TactileButtonProps["variant"]>, string> = {
  primary:
    "bg-[var(--ink-primary)] text-[var(--ink-on-dark)] border border-[var(--ink-primary)] hover:opacity-92",
  secondary:
    "bg-[var(--surface-card)] text-[var(--ink-primary)] border border-[var(--border-hairline)] hover:border-[var(--border-strong)] hover:bg-[var(--surface-elevated)]",
  danger:
    "bg-[var(--signal-high)] text-[var(--ink-on-dark)] border border-[var(--signal-high)] hover:opacity-92",
  ghost:
    "bg-transparent text-[var(--ink-secondary)] border border-transparent hover:bg-[var(--surface-elevated)] hover:text-[var(--ink-primary)]",
};

const SIZE_CLASSES: Record<NonNullable<TactileButtonProps["size"]>, string> = {
  sm: "min-h-[36px] px-3 py-1.5 text-xs",
  md: "min-h-[44px] px-4 py-2 text-sm",
};

export function TactileButton({
  children,
  onClick,
  type = "button",
  variant = "primary",
  size = "md",
  disabled = false,
  className = "",
  ariaLabel,
}: TactileButtonProps) {
  return (
    <motion.button
      type={type}
      onClick={onClick}
      disabled={disabled}
      aria-label={ariaLabel}
      whileTap={disabled ? undefined : { scale: 0.97 }}
      transition={{ type: "spring", stiffness: 380, damping: 22, mass: 0.5 }}
      className={`inline-flex items-center justify-center gap-2 rounded-[10px] font-medium cursor-pointer transition-[color,background-color,border-color,opacity] duration-150 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-[var(--signal-info)] disabled:opacity-45 disabled:cursor-not-allowed ${VARIANT_CLASSES[variant]} ${SIZE_CLASSES[size]} ${className}`}
    >
      {children}
    </motion.button>
  );
}
