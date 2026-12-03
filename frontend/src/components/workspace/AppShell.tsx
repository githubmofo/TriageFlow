import { motion } from "framer-motion";
import {
  Command,
  Database,
  LayoutDashboard,
  ListChecks,
  MapPin,
  PackageCheck,
  SlidersHorizontal,
} from "lucide-react";
import type { ReactNode } from "react";
import type { AppRoute } from "../../lib/router";
import type { ViewMode } from "../../types/api";
import { TactileButton } from "../primitives/TactileButton";
import type { PageKey } from "./CommandPalette";

interface AppShellProps {
  activePage: AppRoute;
  onNavigate: (page: AppRoute) => void;
  viewMode: ViewMode;
  onViewModeChange: (mode: ViewMode) => void;
  apiOnline: boolean;
  seeding: boolean;
  onSeedDemo: () => Promise<void>;
  onOpenCommand: () => void;
  onOpenConsent: () => void;
  children: ReactNode;
}

const NAV_ITEMS: Array<{
  key: PageKey;
  label: string;
  shortTag: string;
  icon: typeof LayoutDashboard;
}> = [
  {
    key: "command",
    label: "Command Center",
    shortTag: "01",
    icon: LayoutDashboard,
  },
  {
    key: "triage",
    label: "Live Order Triage",
    shortTag: "02",
    icon: ListChecks,
  },
  {
    key: "scorecards",
    label: "Delay Report",
    shortTag: "03",
    icon: MapPin,
  },
  {
    key: "simulator",
    label: "Policy Simulator",
    shortTag: "04",
    icon: SlidersHorizontal,
  },
];

export function AppShell({
  activePage,
  onNavigate,
  viewMode,
  onViewModeChange,
  apiOnline,
  seeding,
  onSeedDemo,
  onOpenCommand,
  onOpenConsent,
  children,
}: AppShellProps) {
  return (
    <div className="cargo-blueprint-bg min-h-screen flex flex-col lg:flex-row">
      <aside
        aria-label="Primary navigation"
        className="lg:sticky lg:top-0 lg:h-screen lg:w-[258px] shrink-0 border-b lg:border-b-0 lg:border-r border-[var(--border-hairline)] bg-[var(--surface-card)] px-4 py-5 flex flex-col justify-between gap-5"
      >
        <div>
          <div className="flex items-center gap-2.5 px-2">
            <span className="inline-flex h-9 w-9 items-center justify-center rounded-[10px] bg-[var(--ink-primary)] text-[var(--ink-on-dark)]">
              <PackageCheck className="h-5 w-5" aria-hidden="true" />
            </span>
            <div className="min-w-0">
              <p className="font-display text-sm font-bold tracking-tight text-[var(--ink-primary)] truncate">
                TRIAGEFLOW
              </p>
              <p className="font-mono-telemetry text-[10px] font-semibold tracking-wide text-[var(--ink-muted)] truncate">
                SMART DISPATCH ASSISTANT
              </p>
            </div>
          </div>

          <nav className="mt-5 flex lg:flex-col gap-1.5 overflow-x-auto pb-1 lg:pb-0">
            {NAV_ITEMS.map((item) => {
              const Icon = item.icon;
              const isActive = activePage === item.key;
              return (
                <button
                  key={item.key}
                  type="button"
                  onClick={() => onNavigate(item.key)}
                  aria-current={isActive ? "page" : undefined}
                  className={`relative flex items-center justify-between gap-2 rounded-[10px] px-3 py-2.5 text-sm font-medium shrink-0 cursor-pointer transition-colors duration-150 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-[var(--signal-info)] ${
                    isActive
                      ? "text-[var(--ink-primary)]"
                      : "text-[var(--ink-secondary)] hover:text-[var(--ink-primary)] hover:bg-[var(--surface-elevated)]"
                  }`}
                >
                  {isActive && (
                    <motion.span
                      layoutId="nav-active-pill"
                      transition={{
                        type: "spring",
                        stiffness: 350,
                        damping: 26,
                      }}
                      className="absolute inset-0 rounded-[10px] border border-[var(--border-strong)] bg-[var(--surface-elevated)]"
                      aria-hidden="true"
                    />
                  )}
                  <span className="relative z-10 flex items-center gap-2.5">
                    <Icon className="h-4 w-4 shrink-0" aria-hidden="true" />
                    <span>{item.label}</span>
                  </span>
                  <span className="relative z-10 font-mono-telemetry text-[10px] text-[var(--ink-muted)] hidden lg:inline">
                    {item.shortTag}
                  </span>
                </button>
              );
            })}
          </nav>

          {/* Business View vs Technical View Toggle */}
          <div className="mt-5 rounded-[10px] border border-[var(--border-hairline)] bg-[var(--surface-elevated)] p-2">
            <p className="px-1 pb-1.5 font-mono-telemetry text-[10px] font-semibold uppercase tracking-[0.08em] text-[var(--ink-muted)]">
              Display Mode
            </p>
            <div
              role="radiogroup"
              aria-label="Display Mode"
              className="grid grid-cols-2 gap-1"
            >
              {(
                [
                  { id: "business", label: "Business View" },
                  { id: "technical", label: "Technical View" },
                ] as const
              ).map((opt) => {
                const selected = viewMode === opt.id;
                return (
                  <button
                    key={opt.id}
                    type="button"
                    role="radio"
                    aria-checked={selected}
                    onClick={() => onViewModeChange(opt.id)}
                    className={`rounded-[7px] px-2 py-1.5 text-[11px] font-semibold cursor-pointer transition-colors focus-visible:outline-2 focus-visible:outline-[var(--signal-info)] ${
                      selected
                        ? "bg-[var(--surface-card)] text-[var(--ink-primary)] border border-[var(--border-hairline)] shadow-xs"
                        : "text-[var(--ink-muted)] hover:text-[var(--ink-primary)]"
                    }`}
                  >
                    {opt.label}
                  </button>
                );
              })}
            </div>
          </div>
        </div>

        <div className="hidden lg:flex flex-col gap-3 border-t border-[var(--border-hairline)] pt-4">
          <div className="flex items-center justify-between rounded-[10px] border border-[var(--border-hairline)] bg-[var(--surface-elevated)] px-3 py-2">
            <span className="text-xs font-medium text-[var(--ink-secondary)]">
              Scoring Service
            </span>
            <span className="inline-flex items-center gap-1.5 font-mono-telemetry text-[11px] font-semibold">
              <span
                aria-hidden="true"
                className={`h-2 w-2 rounded-full ${
                  apiOnline ? "bg-[var(--signal-low)]" : "bg-[var(--signal-high)]"
                }`}
              />
              <span
                className={
                  apiOnline
                    ? "text-[var(--signal-low)]"
                    : "text-[var(--signal-high)]"
                }
              >
                {apiOnline ? "ONLINE" : "OFFLINE"}
              </span>
            </span>
          </div>

          <TactileButton
            variant="secondary"
            size="sm"
            disabled={!apiOnline || seeding}
            onClick={() => void onSeedDemo()}
          >
            <Database className="h-3.5 w-3.5" aria-hidden="true" />
            {seeding ? "Resetting 100 Orders…" : "🔄 Reset & Seed 100 Demo Orders"}
          </TactileButton>
        </div>
      </aside>

      <div className="flex-1 min-w-0 flex flex-col">
        <header className="apple-glass-bar sticky top-0 z-30 flex items-center justify-between gap-4 px-5 lg:px-8 py-3">
          <div className="flex items-center gap-3 min-w-0">
            <span className="font-mono-telemetry text-[11px] font-semibold uppercase tracking-[0.08em] text-[var(--ink-muted)] truncate">
              Live Order Delivery &amp; Return Protection
            </span>
          </div>
          <div className="flex items-center gap-2.5 shrink-0">
            <span
              className={`lg:hidden inline-flex items-center gap-1.5 rounded-[8px] border border-[var(--border-hairline)] bg-[var(--surface-card)] px-2 py-1 font-mono-telemetry text-[10px] font-semibold ${
                apiOnline ? "text-[var(--signal-low)]" : "text-[var(--signal-high)]"
              }`}
            >
              <span
                aria-hidden="true"
                className={`h-1.5 w-1.5 rounded-full ${
                  apiOnline ? "bg-[var(--signal-low)]" : "bg-[var(--signal-high)]"
                }`}
              />
              {apiOnline ? "ONLINE" : "OFFLINE"}
            </span>
            <button
              type="button"
              disabled={!apiOnline || seeding}
              onClick={() => void onSeedDemo()}
              className="lg:hidden inline-flex items-center gap-1.5 rounded-[8px] border border-[var(--border-hairline)] bg-[var(--surface-card)] px-2.5 py-1.5 text-xs font-medium text-[var(--ink-primary)] cursor-pointer disabled:opacity-50"
            >
              <Database className="h-3.5 w-3.5" aria-hidden="true" />
              <span>{seeding ? "Seeding…" : "Reset 100"}</span>
            </button>
            <button
              type="button"
              onClick={onOpenCommand}
              className="inline-flex items-center gap-2 rounded-[8px] border border-[var(--border-hairline)] bg-[var(--surface-card)] px-2.5 py-1.5 text-xs text-[var(--ink-secondary)] cursor-pointer hover:border-[var(--border-strong)] hover:text-[var(--ink-primary)] focus-visible:outline-2 focus-visible:outline-[var(--signal-info)]"
            >
              <Command className="h-3.5 w-3.5" aria-hidden="true" />
              <span className="hidden sm:inline">Quick Jump</span>
              <kbd className="font-mono-telemetry text-[10px] rounded bg-[var(--surface-elevated)] px-1.5 py-0.5 text-[var(--ink-muted)]">
                Ctrl+K
              </kbd>
            </button>
          </div>
        </header>

        <main className="mx-auto w-full max-w-[1360px] flex-1 px-4 sm:px-6 lg:px-8 py-6">
          {children}
        </main>

        <footer className="border-t border-[var(--border-hairline)] bg-[var(--surface-card)] px-5 lg:px-8 py-4 text-xs text-[var(--ink-secondary)]">
          <div className="mx-auto flex max-w-[1360px] flex-col gap-2 sm:flex-row sm:items-center sm:justify-between">
            <p className="font-mono-telemetry text-[11px] text-[var(--ink-muted)]">
              TriageFlow · Pre-Dispatch Risk &amp; INR Operations Platform
            </p>
            <nav aria-label="Legal and preferences" className="flex flex-wrap items-center gap-4">
              <a
                href="/privacy"
                onClick={(e) => {
                  e.preventDefault();
                  onNavigate("privacy");
                }}
                className="hover:text-[var(--ink-primary)] underline-offset-2 hover:underline"
              >
                Privacy Policy
              </a>
              <a
                href="/terms"
                onClick={(e) => {
                  e.preventDefault();
                  onNavigate("terms");
                }}
                className="hover:text-[var(--ink-primary)] underline-offset-2 hover:underline"
              >
                Terms of Service
              </a>
              <button
                type="button"
                onClick={onOpenConsent}
                className="cursor-pointer hover:text-[var(--ink-primary)] underline-offset-2 hover:underline"
              >
                Cookie Settings
              </button>
            </nav>
          </div>
        </footer>
      </div>
    </div>
  );
}
