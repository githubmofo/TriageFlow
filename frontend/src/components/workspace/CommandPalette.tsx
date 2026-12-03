import { AnimatePresence, motion } from "framer-motion";
import {
  Activity,
  Database,
  LayoutDashboard,
  ListChecks,
  MapPin,
  Search,
  SlidersHorizontal,
  X,
} from "lucide-react";
import { useEffect, useMemo, useState } from "react";
import type { AppRoute } from "../../lib/router";

export type PageKey = "command" | "triage" | "scorecards" | "simulator";

interface CommandPaletteProps {
  open: boolean;
  onClose: () => void;
  onNavigate: (page: AppRoute) => void;
  onSeedDemo: () => Promise<void>;
}

export function CommandPalette({
  open,
  onClose,
  onNavigate,
  onSeedDemo,
}: CommandPaletteProps) {
  const [query, setQuery] = useState("");

  useEffect(() => {
    if (!open) {
      setQuery("");
      return;
    }
    const onKeyDown = (e: KeyboardEvent) => {
      if (e.key === "Escape") onClose();
    };
    window.addEventListener("keydown", onKeyDown);
    return () => window.removeEventListener("keydown", onKeyDown);
  }, [open, onClose]);

  const actions = useMemo(
    () => [
      {
        id: "command",
        label: "Open Dispatch Command Center",
        hint: "KPIs, Capacity Planner & Drift Watch",
        icon: LayoutDashboard,
        run: () => {
          onNavigate("command");
          onClose();
        },
      },
      {
        id: "triage",
        label: "Open Live Order Triage & CSV Scanner",
        hint: "Queue filters, batch CSV & SHAP drawer",
        icon: ListChecks,
        run: () => {
          onNavigate("triage");
          onClose();
        },
      },
      {
        id: "scorecards",
        label: "Open Seller & Corridor Scorecards",
        hint: "Top 15 bottleneck sellers & interstate arcs",
        icon: MapPin,
        run: () => {
          onNavigate("scorecards");
          onClose();
        },
      },
      {
        id: "simulator",
        label: "Open What-If Courier Policy Sandbox",
        hint: "Distance/weight cutoffs & INR Waterfall",
        icon: SlidersHorizontal,
        run: () => {
          onNavigate("simulator");
          onClose();
        },
      },
      {
        id: "seed",
        label: "Seed 100 Holdout Demo Orders",
        hint: "Reset and score sample_manifest_100.csv",
        icon: Database,
        run: async () => {
          onClose();
          await onSeedDemo();
        },
      },
      {
        id: "privacy",
        label: "Open Privacy Policy",
        hint: "Data handling & analytics consent",
        icon: Activity,
        run: () => {
          onNavigate("privacy");
          onClose();
        },
      },
      {
        id: "terms",
        label: "Open Terms of Service",
        hint: "Decision-support terms & API usage",
        icon: Activity,
        run: () => {
          onNavigate("terms");
          onClose();
        },
      },
    ],
    [onClose, onNavigate, onSeedDemo]
  );

  const filtered = actions.filter(
    (a) =>
      a.label.toLowerCase().includes(query.toLowerCase()) ||
      a.hint.toLowerCase().includes(query.toLowerCase())
  );

  return (
    <AnimatePresence>
      {open && (
        <div
          className="fixed inset-0 z-50 flex items-start justify-center pt-[12vh] px-4"
          role="dialog"
          aria-modal="true"
          aria-label="Command palette"
        >
          <motion.div
            initial={{ opacity: 0 }}
            animate={{ opacity: 1 }}
            exit={{ opacity: 0 }}
            onClick={onClose}
            className="fixed inset-0 bg-[oklch(0.18_0.01_250/0.36)] backdrop-blur-[3px]"
          />
          <motion.div
            initial={{ opacity: 0, scale: 0.96, y: -8 }}
            animate={{ opacity: 1, scale: 1, y: 0 }}
            exit={{ opacity: 0, scale: 0.96, y: -8 }}
            transition={{ type: "spring", stiffness: 320, damping: 26 }}
            className="relative z-10 w-full max-w-[540px] overflow-hidden rounded-[16px] border border-[var(--border-hairline)] bg-[var(--surface-card)] shadow-[var(--shadow-lift)]"
          >
            <div className="flex items-center gap-3 border-b border-[var(--border-hairline)] px-4 py-3">
              <Search
                className="h-4 w-4 shrink-0 text-[var(--ink-muted)]"
                aria-hidden="true"
              />
              <input
                type="text"
                autoFocus
                value={query}
                onChange={(e) => setQuery(e.target.value)}
                placeholder="Jump to workspace or execute action…"
                className="w-full bg-transparent text-sm text-[var(--ink-primary)] placeholder:text-[var(--ink-muted)] focus:outline-none"
              />
              <button
                type="button"
                onClick={onClose}
                aria-label="Close command palette"
                className="inline-flex h-7 w-7 items-center justify-center rounded-[6px] text-[var(--ink-muted)] cursor-pointer hover:bg-[var(--surface-elevated)] focus-visible:outline-2 focus-visible:outline-[var(--signal-info)]"
              >
                <X className="h-4 w-4" aria-hidden="true" />
              </button>
            </div>
            <ul className="max-h-[320px] overflow-y-auto p-2">
              {filtered.length ? (
                filtered.map((item) => {
                  const Icon = item.icon;
                  return (
                    <li key={item.id}>
                      <button
                        type="button"
                        onClick={() => void item.run()}
                        className="flex w-full items-center justify-between gap-3 rounded-[10px] px-3 py-2.5 text-left cursor-pointer hover:bg-[var(--surface-elevated)] focus-visible:outline-2 focus-visible:outline-[var(--signal-info)]"
                      >
                        <div className="flex items-center gap-3 min-w-0">
                          <Icon
                            className="h-4 w-4 shrink-0 text-[var(--ink-secondary)]"
                            aria-hidden="true"
                          />
                          <div className="min-w-0">
                            <p className="text-sm font-medium text-[var(--ink-primary)] truncate">
                              {item.label}
                            </p>
                            <p className="text-xs text-[var(--ink-muted)] truncate">
                              {item.hint}
                            </p>
                          </div>
                        </div>
                        <Activity
                          className="h-3.5 w-3.5 shrink-0 text-[var(--ink-muted)]"
                          aria-hidden="true"
                        />
                      </button>
                    </li>
                  );
                })
              ) : (
                <li className="px-3 py-6 text-center text-xs text-[var(--ink-muted)]">
                  No matching workspace command.
                </li>
              )}
            </ul>
          </motion.div>
        </div>
      )}
    </AnimatePresence>
  );
}
