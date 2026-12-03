import {
  ArrowUpRight,
  Database,
  Info,
  Layers,
  ShieldAlert,
  TrendingUp,
} from "lucide-react";
import { useState } from "react";
import { RollingInrCounter } from "../components/primitives/RollingInrCounter";
import { TactileButton } from "../components/primitives/TactileButton";
import { WaybillCard } from "../components/primitives/WaybillCard";
import type { PageKey } from "../components/workspace/CommandPalette";
import { formatInr } from "../lib/formatters";
import type { DashboardSummaryResponse, ViewMode } from "../types/api";

interface CommandCenterPageProps {
  summary: DashboardSummaryResponse;
  viewMode: ViewMode;
  seeding: boolean;
  onSeedDemo: () => Promise<void>;
  onNavigate: (page: PageKey) => void;
}

export function CommandCenterPage({
  summary,
  viewMode,
  seeding,
  onSeedDemo,
  onNavigate,
}: CommandCenterPageProps) {
  const [capacityPct, setCapacityPct] = useState(10);
  const [driftView, setDriftView] = useState<"val" | "test">("val");

  const modelCard = summary.model_card ?? {};
  const valLgb = modelCard.validation_metrics?.calibrated_lightgbm ?? {};
  const valLr = modelCard.validation_metrics?.logistic_baseline ?? {};
  const testLgb = modelCard.test_metrics?.calibrated_lightgbm ?? {};
  const testLr = modelCard.test_metrics?.logistic_baseline ?? {};

  const baseLateRate = valLgb.base_late_rate ?? 0.0534;
  const valRecall10 = valLgb.recall_at_k ?? 0.3687;
  const avgLoss = modelCard.business_inr?.avg_return_cancellation_loss ?? 450;
  const nudgeCost = modelCard.business_inr?.proactive_nudge_cost ?? 5;

  const refDailyOrders = Math.max(summary.total_scored_orders, 150);
  const estimatedRecall = Math.min(0.85, valRecall10 * (capacityPct / 10) ** 0.6);
  const ordersReviewed = Math.round(refDailyOrders * (capacityPct / 100));
  const lateCaught = refDailyOrders * baseLateRate * estimatedRecall;
  const projectedPrevented = lateCaught * 0.25 * avgLoss;
  const projectedCost = ordersReviewed * nudgeCost;
  const projectedNetInr = projectedPrevented - projectedCost;

  const totalScored = Math.max(summary.total_scored_orders, 1);
  const highPct = (summary.high_risk_count / totalScored) * 100;
  const medPct = (summary.medium_risk_count / totalScored) * 100;
  const lowPct = (summary.low_risk_count / totalScored) * 100;

  const activeLgb = driftView === "val" ? valLgb : testLgb;
  const activeLr = driftView === "val" ? valLr : testLr;
  const prAucVal = activeLgb.pr_auc ?? (driftView === "val" ? 0.1789 : 0.0834);
  const baseRateSplit = activeLgb.base_late_rate ?? (driftView === "val" ? 0.0534 : 0.0661);
  const catchRateLift = baseRateSplit > 0 ? prAucVal / baseRateSplit : 3.35;
  const brierVal = activeLgb.brier_score ?? (driftView === "val" ? 0.0473 : 0.0665);
  const reliabilityPct = Math.max(0, (1 - brierVal) * 100);
  const lgbNetOpt =
    activeLgb.inr_impact_cost_optimal?.net_savings_inr ??
    (driftView === "val" ? 24750 : -1287.5);
  const lrNetOpt =
    activeLr.inr_impact_cost_optimal?.net_savings_inr ??
    (driftView === "val" ? -105250 : -213892.5);

  const isTech = viewMode === "technical";

  return (
    <div className="flex flex-col gap-6">
      {/* Page Header */}
      <header className="flex flex-col gap-3 sm:flex-row sm:items-end sm:justify-between">
        <div>
          <p className="font-mono-telemetry text-[11px] font-semibold uppercase tracking-[0.1em] text-[var(--ink-muted)]">
            01 · Smart Dispatch Overview
          </p>
          <h1 className="mt-1 text-2xl sm:text-3xl font-bold text-[var(--ink-primary)]">
            TriageFlow Command Center
          </h1>
          <p className="mt-1 max-w-[65ch] text-sm text-[var(--ink-secondary)]">
            Spot shipments likely to miss delivery promises before dispatch, allocate warehouse
            review capacity, and protect return margins in INR.
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <TactileButton variant="secondary" onClick={() => onNavigate("triage")}>
            Open Action Queue
            <ArrowUpRight className="h-4 w-4" aria-hidden="true" />
          </TactileButton>
        </div>
      </header>

      {/* Empty State Onboarding Banner */}
      {summary.total_scored_orders === 0 && (
        <WaybillCard
          accentTone="info"
          eyebrow="Ready to Start"
          title="No Shipments Scored Yet"
          headerRight={
            <TactileButton disabled={seeding} onClick={() => void onSeedDemo()}>
              <Database className="h-4 w-4" aria-hidden="true" />
              {seeding ? "Resetting…" : "🔄 Reset & Seed 100 Demo Orders"}
            </TactileButton>
          }
        >
          <p className="max-w-[65ch] text-sm text-[var(--ink-secondary)]">
            Click <strong>Seed 100 Demo Orders</strong> to score 100 sample shipments and populate
            your warehouse action queue and INR savings metrics.
          </p>
        </WaybillCard>
      )}

      {/* Asymmetric Bento Row 1: 5 / 7 */}
      <div className="grid grid-cols-1 lg:grid-cols-12 gap-5">
        <WaybillCard
          accentTone="low"
          eyebrow="Expected Net SLA Protection"
          title="Live Queue Value Impact"
          className="lg:col-span-5 flex flex-col justify-between"
          footer={
            <div className="flex items-center justify-between gap-2">
              <span>
                Actioned:{" "}
                <strong className="font-mono-telemetry text-[var(--ink-primary)]">
                  {summary.actioned_count}
                </strong>{" "}
                / {summary.actioned_count + summary.pending_review_count} flagged
              </span>
              <span className="font-mono-telemetry font-semibold text-[var(--signal-low)]">
                {(summary.action_completion_rate * 100).toFixed(1)}% handled
              </span>
            </div>
          }
        >
          <div className="flex flex-col gap-4">
            <div>
              <RollingInrCounter
                value={summary.total_expected_net_savings_inr}
                className="text-3xl sm:text-4xl font-bold text-[var(--signal-low)]"
              />
              <p className="mt-1 text-xs text-[var(--ink-muted)]">
                Net savings after ₹120 express upgrades &amp; ₹5 customer ETA updates
              </p>
            </div>

            <div className="grid grid-cols-3 gap-2 rounded-[10px] border border-[var(--border-hairline)] bg-[var(--surface-elevated)] p-3 text-xs">
              <div>
                <p className="text-[var(--ink-muted)]">Scored</p>
                <p className="font-mono-telemetry text-base font-bold text-[var(--ink-primary)]">
                  {summary.total_scored_orders.toLocaleString()}
                </p>
              </div>
              <div>
                <p className="text-[var(--ink-muted)]">High Risk</p>
                <p className="font-mono-telemetry text-base font-bold text-[var(--signal-high)]">
                  {summary.high_risk_count.toLocaleString()}
                </p>
              </div>
              <div>
                <p className="flex items-center gap-1 text-[var(--ink-muted)]">
                  <span>Exposure</span>
                  <span
                    title="Estimated INR loss from late cancellations and return-to-origin (₹450 baseline per missed delivery) if no action is taken."
                    aria-label="Estimated INR loss if no action is taken"
                    className="inline-flex cursor-help text-[var(--ink-muted)] hover:text-[var(--ink-primary)]"
                  >
                    <Info className="h-3.5 w-3.5" aria-hidden="true" />
                  </span>
                </p>
                <p className="font-mono-telemetry text-base font-bold text-[var(--ink-primary)]">
                  {formatInr(summary.total_expected_loss_inr)}
                </p>
              </div>
            </div>
          </div>
        </WaybillCard>

        {/* Right 7 cols: Capacity Planner */}
        <WaybillCard
          accentTone="info"
          eyebrow="Warehouse Staffing Simulation"
          title="Daily Ops Capacity Planner"
          headerRight={
            <div className="flex items-center gap-2">
              <span
                title="Adjusting daily inspection capacity changes how many top-risk orders your floor team reviews before pickup—directly scaling caught delays and preventive savings."
                className="inline-flex cursor-help text-[var(--ink-muted)] hover:text-[var(--ink-primary)]"
              >
                <Info className="h-4 w-4" aria-hidden="true" />
              </span>
              <span className="font-mono-telemetry rounded-[6px] border border-[var(--signal-info-border)] bg-[var(--signal-info-bg)] px-2.5 py-1 text-xs font-bold text-[var(--signal-info)]">
                {capacityPct}% Capacity
              </span>
            </div>
          }
          className="lg:col-span-7"
          footer={
            <span>
              Inspecting the top{" "}
              <strong className="font-mono-telemetry">
                {capacityPct}%
              </strong>{" "}
              highest-risk shipments captures ~
              <strong className="font-mono-telemetry">
                {(estimatedRecall * 100).toFixed(1)}%
              </strong>{" "}
              of all expected delays.
            </span>
          }
        >
          <div className="flex flex-col gap-4">
            <label className="flex flex-col gap-2 text-xs font-medium text-[var(--ink-secondary)]">
              <span>
                Percentage of daily shipments your warehouse can inspect before pickup (
                {ordersReviewed} of {refDailyOrders} orders/day):
              </span>
              <input
                type="range"
                min={5}
                max={25}
                step={5}
                value={capacityPct}
                onChange={(e) => setCapacityPct(Number(e.target.value))}
                className="cargo-slider w-full"
              />
              <div className="flex justify-between font-mono-telemetry text-[10px] text-[var(--ink-muted)]">
                <span>5%</span>
                <span>10%</span>
                <span>15%</span>
                <span>20%</span>
                <span>25%</span>
              </div>
            </label>

            <div className="grid grid-cols-1 sm:grid-cols-3 gap-3">
              <div className="rounded-[10px] border border-[var(--border-hairline)] bg-[var(--surface-elevated)] p-3">
                <p className="text-[11px] uppercase tracking-wider text-[var(--ink-muted)]">
                  Daily Reviewed
                </p>
                <p className="mt-1 font-mono-telemetry text-xl font-bold text-[var(--ink-primary)]">
                  {ordersReviewed}
                </p>
              </div>
              <div className="rounded-[10px] border border-[var(--border-hairline)] bg-[var(--surface-elevated)] p-3">
                <p className="text-[11px] uppercase tracking-wider text-[var(--ink-muted)]">
                  Late Orders Caught
                </p>
                <p className="mt-1 font-mono-telemetry text-xl font-bold text-[var(--signal-info)]">
                  {lateCaught.toFixed(1)} / day
                </p>
                <p className="font-mono-telemetry text-[10px] text-[var(--ink-muted)]">
                  Capture {(estimatedRecall * 100).toFixed(1)}%
                </p>
              </div>
              <div className="rounded-[10px] border border-[var(--border-hairline)] bg-[var(--surface-elevated)] p-3">
                <p className="text-[11px] uppercase tracking-wider text-[var(--ink-muted)]">
                  Est. Daily Net INR
                </p>
                <p
                  className={`mt-1 font-mono-telemetry text-xl font-bold ${
                    projectedNetInr >= 0
                      ? "text-[var(--signal-low)]"
                      : "text-[var(--signal-high)]"
                  }`}
                >
                  {formatInr(projectedNetInr)}
                </p>
                <p className="font-mono-telemetry text-[10px] text-[var(--ink-muted)]">
                  Update cost {formatInr(projectedCost)}
                </p>
              </div>
            </div>
          </div>
        </WaybillCard>
      </div>

      {/* Asymmetric Bento Row 2: 5 / 7 */}
      <div className="grid grid-cols-1 lg:grid-cols-12 gap-5">
        <WaybillCard
          accentTone="medium"
          eyebrow="Active Shipment Split"
          title="Today's Order Risk Breakdown"
          headerRight={
            <Layers className="h-4 w-4 text-[var(--ink-muted)]" aria-hidden="true" />
          }
          className="lg:col-span-5"
        >
          {summary.total_scored_orders > 0 ? (
            <div className="flex flex-col gap-4">
              <div
                className="flex h-4 w-full overflow-hidden rounded-full bg-[var(--surface-elevated)]"
                role="img"
                aria-label="Proportion of HIGH, MEDIUM, and LOW risk orders"
              >
                <div
                  style={{ width: `${highPct}%` }}
                  className="bg-[var(--signal-high)] transition-[width] duration-300"
                />
                <div
                  style={{ width: `${medPct}%` }}
                  className="bg-[var(--signal-medium)] transition-[width] duration-300"
                />
                <div
                  style={{ width: `${lowPct}%` }}
                  className="bg-[var(--signal-low)] transition-[width] duration-300"
                />
              </div>

              <ul className="grid grid-cols-3 gap-2 text-xs">
                <li className="rounded-[10px] border border-[var(--signal-high-border)] bg-[var(--signal-high-bg)] p-3">
                  <p className="font-semibold text-[var(--signal-high)]">HIGH</p>
                  <p className="mt-1 font-mono-telemetry text-lg font-bold text-[var(--ink-primary)]">
                    {summary.high_risk_count}
                  </p>
                  <p className="font-mono-telemetry text-[10px] text-[var(--ink-muted)]">
                    {highPct.toFixed(1)}%
                  </p>
                </li>
                <li className="rounded-[10px] border border-[var(--signal-medium-border)] bg-[var(--signal-medium-bg)] p-3">
                  <p className="font-semibold text-[var(--signal-medium)]">MEDIUM</p>
                  <p className="mt-1 font-mono-telemetry text-lg font-bold text-[var(--ink-primary)]">
                    {summary.medium_risk_count}
                  </p>
                  <p className="font-mono-telemetry text-[10px] text-[var(--ink-muted)]">
                    {medPct.toFixed(1)}%
                  </p>
                </li>
                <li className="rounded-[10px] border border-[var(--signal-low-border)] bg-[var(--signal-low-bg)] p-3">
                  <p className="font-semibold text-[var(--signal-low)]">LOW</p>
                  <p className="mt-1 font-mono-telemetry text-lg font-bold text-[var(--ink-primary)]">
                    {summary.low_risk_count}
                  </p>
                  <p className="font-mono-telemetry text-[10px] text-[var(--ink-muted)]">
                    {lowPct.toFixed(1)}%
                  </p>
                </li>
              </ul>
            </div>
          ) : (
            <p className="text-sm text-[var(--ink-muted)] py-6">
              Seed demo orders or audit a CSV manifest to see today&apos;s order risk split.
            </p>
          )}
        </WaybillCard>

        {/* System Reliability & Savings Proof */}
        <WaybillCard
          accentTone="neutral"
          eyebrow="Historical Proof"
          title="System Reliability & Savings Proof"
          headerRight={
            <div className="inline-flex rounded-[8px] border border-[var(--border-hairline)] bg-[var(--surface-elevated)] p-0.5 text-xs">
              <button
                type="button"
                onClick={() => setDriftView("val")}
                className={`rounded-[6px] px-2.5 py-1 font-medium cursor-pointer ${
                  driftView === "val"
                    ? "bg-[var(--surface-card)] text-[var(--ink-primary)] shadow-xs"
                    : "text-[var(--ink-muted)]"
                }`}
              >
                {isTech ? "Validation" : "Normal Months"}
              </button>
              <button
                type="button"
                onClick={() => setDriftView("test")}
                className={`rounded-[6px] px-2.5 py-1 font-medium cursor-pointer ${
                  driftView === "test"
                    ? "bg-[var(--surface-card)] text-[var(--ink-primary)] shadow-xs"
                    : "text-[var(--ink-muted)]"
                }`}
              >
                {isTech ? "Holdout Drift" : "Policy Shift Test"}
              </button>
            </div>
          }
          className="lg:col-span-7"
        >
          {isTech ? (
            <div className="grid grid-cols-2 sm:grid-cols-4 gap-3 text-xs">
              <div className="rounded-[10px] border border-[var(--border-hairline)] bg-[var(--surface-elevated)] p-3">
                <p className="text-[var(--ink-muted)]">LGBM PR-AUC</p>
                <p className="mt-1 font-mono-telemetry text-lg font-bold text-[var(--ink-primary)]">
                  {prAucVal.toFixed(4)}
                </p>
              </div>
              <div className="rounded-[10px] border border-[var(--border-hairline)] bg-[var(--surface-elevated)] p-3">
                <p className="text-[var(--ink-muted)]">LGBM Brier</p>
                <p className="mt-1 font-mono-telemetry text-lg font-bold text-[var(--signal-low)]">
                  {brierVal.toFixed(4)}
                </p>
              </div>
              <div className="rounded-[10px] border border-[var(--border-hairline)] bg-[var(--surface-elevated)] p-3">
                <p className="text-[var(--ink-muted)]">LGBM Net Opt</p>
                <p
                  className={`mt-1 font-mono-telemetry text-lg font-bold ${
                    lgbNetOpt >= 0 ? "text-[var(--signal-low)]" : "text-[var(--signal-medium)]"
                  }`}
                >
                  {formatInr(lgbNetOpt)}
                </p>
              </div>
              <div className="rounded-[10px] border border-[var(--border-hairline)] bg-[var(--surface-elevated)] p-3">
                <p className="text-[var(--ink-muted)]">Logistic Net Opt</p>
                <p className="mt-1 font-mono-telemetry text-lg font-bold text-[var(--signal-high)]">
                  {formatInr(lrNetOpt)}
                </p>
              </div>
            </div>
          ) : (
            <div className="grid grid-cols-2 sm:grid-cols-4 gap-3 text-xs">
              <div className="rounded-[10px] border border-[var(--border-hairline)] bg-[var(--surface-elevated)] p-3">
                <p className="text-[var(--ink-muted)]">Catch Rate Lift</p>
                <p className="mt-1 font-mono-telemetry text-base font-bold text-[var(--ink-primary)]">
                  {catchRateLift.toFixed(2)}x vs. Random
                </p>
              </div>
              <div className="rounded-[10px] border border-[var(--border-hairline)] bg-[var(--surface-elevated)] p-3">
                <p className="text-[var(--ink-muted)]">Risk Score Accuracy</p>
                <p className="mt-1 font-mono-telemetry text-base font-bold text-[var(--signal-low)]">
                  {reliabilityPct.toFixed(1)}% Reliable
                </p>
              </div>
              <div className="rounded-[10px] border border-[var(--border-hairline)] bg-[var(--surface-elevated)] p-3">
                <p className="text-[var(--ink-muted)]">AI Smart Targeting ROI</p>
                <p
                  className={`mt-1 font-mono-telemetry text-base font-bold ${
                    lgbNetOpt >= 0 ? "text-[var(--signal-low)]" : "text-[var(--signal-medium)]"
                  }`}
                >
                  {lgbNetOpt >= 0 ? `+${formatInr(lgbNetOpt)} Saved` : `${formatInr(lgbNetOpt)} Net`}
                </p>
              </div>
              <div className="rounded-[10px] border border-[var(--border-hairline)] bg-[var(--surface-elevated)] p-3">
                <p className="text-[var(--ink-muted)]">Basic Rule Baseline</p>
                <p className="mt-1 font-mono-telemetry text-base font-bold text-[var(--signal-high)]">
                  {formatInr(lrNetOpt)} Loss
                </p>
              </div>
            </div>
          )}

          <div className="mt-3 flex items-start gap-2.5 rounded-[10px] border border-[var(--border-hairline)] bg-[var(--surface-card)] p-3 text-xs text-[var(--ink-secondary)]">
            {driftView === "val" ? (
              <TrendingUp
                className="mt-0.5 h-4 w-4 shrink-0 text-[var(--signal-low)]"
                aria-hidden="true"
              />
            ) : (
              <ShieldAlert
                className="mt-0.5 h-4 w-4 shrink-0 text-[var(--signal-medium)]"
                aria-hidden="true"
              />
            )}
            <p className="max-w-[65ch] leading-relaxed">
              {driftView === "val"
                ? "During stable delivery windows, smart risk targeting saved +₹24,750 while a basic rule approach lost -₹1,05,250 by over-upgrading safe orders."
                : isTech
                  ? modelCard.regime_drift_note ??
                    "On Jun–Aug 2018 Holdout, promised SLAs tightened from 24.6 to 18.5 days. Calibrated LightGBM avoided over-triggering ₹120 upgrades (-₹1,288 net vs -₹2,13,893 for Logistic Regression)."
                  : "When delivery promises suddenly tightened, conservative risk scores stopped teams from wasting ₹2.12L+ on unnecessary express upgrades."}
            </p>
          </div>
        </WaybillCard>
      </div>
    </div>
  );
}
