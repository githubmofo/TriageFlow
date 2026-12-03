import { Sparkles } from "lucide-react";
import { useEffect, useState } from "react";
import { WaterfallRoiChart } from "../components/charts/WaterfallRoiChart";
import { RollingInrCounter } from "../components/primitives/RollingInrCounter";
import { TactileButton } from "../components/primitives/TactileButton";
import { WaybillCard } from "../components/primitives/WaybillCard";
import { trackAnalyticsEvent } from "../lib/analytics";
import { apiClient } from "../lib/apiClient";
import { formatInr } from "../lib/formatters";
import type { ModelCard, PolicySimulationResponse } from "../types/api";

interface PolicySimulatorPageProps {
  modelCard?: ModelCard;
}

const PRESETS = [
  {
    label: "Balanced Guard",
    distance: 800,
    weight: 5000,
    cost: 120,
    loss: 450,
    desc: "Tests upgrading parcels shipping >=800 km or >=5 kg at ₹120 express cost vs ₹450 loss.",
  },
  {
    label: "Long-Haul Only",
    distance: 1500,
    weight: 12000,
    cost: 120,
    loss: 450,
    desc: "Restricts blanket upgrades to ultra-long routes (>=1,500 km) or heavy >=12 kg cargo.",
  },
  {
    label: "High-Value Protection",
    distance: 600,
    weight: 3000,
    cost: 100,
    loss: 750,
    desc: "Simulates high-value orders (₹750 RTO loss) under discounted ₹100 express upgrades.",
  },
];

export function PolicySimulatorPage({ modelCard }: PolicySimulatorPageProps) {
  const [activePreset, setActivePreset] = useState(PRESETS[0].label);
  const [distanceCutoff, setDistanceCutoff] = useState(800);
  const [weightCutoff, setWeightCutoff] = useState(5000);
  const [expressCost, setExpressCost] = useState(120);
  const [avgLateLoss, setAvgLateLoss] = useState(450);
  const [sim, setSim] = useState<PolicySimulationResponse | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    const timer = window.setTimeout(() => {
      apiClient
        .simulatePolicy({
          distance_cutoff_km: distanceCutoff,
          weight_cutoff_g: weightCutoff,
          express_upgrade_cost_inr: expressCost,
          avg_late_loss_inr: avgLateLoss,
        })
        .then((res) => {
          setSim(res);
          setError(null);
          trackAnalyticsEvent("simulation_run", "/simulator", {
            orders_impacted: res.orders_impacted,
          });
        })
        .catch((err) => {
          setError(
            err instanceof Error ? err.message : "Failed to run simulation."
          );
        });
    }, 100);
    return () => window.clearTimeout(timer);
  }, [avgLateLoss, distanceCutoff, expressCost, weightCutoff]);

  const breakEvenCaptureRate =
    avgLateLoss > 0 ? expressCost / (avgLateLoss * 0.65) : 1;

  const aiBenchmarkNetInr =
    modelCard?.validation_metrics?.calibrated_lightgbm?.inr_impact_cost_optimal
      ?.net_savings_inr ?? 24750;

  const presetDescription =
    PRESETS.find((p) => p.label === activePreset)?.desc ?? PRESETS[0].desc;

  return (
    <div className="flex flex-col gap-6">
      <header className="flex flex-col gap-3 sm:flex-row sm:items-end sm:justify-between">
        <div>
          <p className="font-mono-telemetry text-[11px] font-semibold uppercase tracking-[0.1em] text-[var(--ink-muted)]">
            04 · Financial Rule Comparison
          </p>
          <h1 className="mt-1 text-2xl sm:text-3xl font-bold text-[var(--ink-primary)]">
            What-If Courier Policy Simulator
          </h1>
          <p className="mt-1 max-w-[65ch] text-sm text-[var(--ink-secondary)]">
            Test manual distance and weight shipping rules on past orders to see whether they save
            or lose money.
          </p>
        </div>

        <div className="flex flex-col items-end gap-1.5">
          <div className="flex flex-wrap gap-2">
            {PRESETS.map((p) => (
              <TactileButton
                key={p.label}
                variant={activePreset === p.label ? "primary" : "secondary"}
                size="sm"
                onClick={() => {
                  setActivePreset(p.label);
                  setDistanceCutoff(p.distance);
                  setWeightCutoff(p.weight);
                  setExpressCost(p.cost);
                  setAvgLateLoss(p.loss);
                }}
              >
                {p.label}
              </TactileButton>
            ))}
          </div>
          <p className="text-[11px] text-[var(--ink-muted)]">{presetDescription}</p>
        </div>
      </header>

      {/* Command-Center Grade 4-Card KPI Strip */}
      {sim && (
        <div className="grid grid-cols-2 lg:grid-cols-4 gap-4">
          <WaybillCard accentTone="neutral" eyebrow="Orders Affected">
            <p className="font-mono-telemetry text-2xl font-bold text-[var(--ink-primary)]">
              {sim.orders_impacted.toLocaleString()}
            </p>
            <p className="mt-1 font-mono-telemetry text-xs text-[var(--ink-muted)]">
              of {sim.holdout_orders.toLocaleString()} holdout orders
            </p>
          </WaybillCard>
          <WaybillCard accentTone="info" eyebrow="Late Deliveries Prevented">
            <p className="font-mono-telemetry text-2xl font-bold text-[var(--signal-info)]">
              {sim.late_deliveries_prevented.toFixed(1)}
            </p>
            <p className="mt-1 font-mono-telemetry text-xs text-[var(--ink-muted)]">
              {sim.true_late_captured} late shipments caught
            </p>
          </WaybillCard>
          <WaybillCard accentTone="medium" eyebrow="Added Shipping Cost (₹)">
            <p className="font-mono-telemetry text-2xl font-bold text-[var(--signal-high)]">
              {formatInr(sim.added_freight_spend_inr)}
            </p>
            <p className="mt-1 font-mono-telemetry text-xs text-[var(--ink-muted)]">
              At {formatInr(expressCost)} per parcel
            </p>
          </WaybillCard>
          <WaybillCard
            accentTone={sim.net_inr_savings >= 0 ? "low" : "high"}
            eyebrow="Net Profit / Loss (₹)"
          >
            <RollingInrCounter
              value={sim.net_inr_savings}
              className={`text-2xl font-bold ${
                sim.net_inr_savings >= 0
                  ? "text-[var(--signal-low)]"
                  : "text-[var(--signal-high)]"
              }`}
            />
            <p className="mt-1 font-mono-telemetry text-xs text-[var(--ink-muted)]">
              Gross avoided {formatInr(sim.gross_loss_prevented_inr)}
            </p>
          </WaybillCard>
        </div>
      )}

      <div className="grid grid-cols-1 lg:grid-cols-12 gap-5">
        <WaybillCard
          accentTone="neutral"
          eyebrow="Manual Rule Controls"
          title="Shipping Cutoffs & Unit Costs"
          className="lg:col-span-4"
          footer={
            <span>
              To break even on a ₹{expressCost} upgrade, at least{" "}
              <strong className="font-mono-telemetry text-[var(--ink-primary)]">
                {(breakEvenCaptureRate * 100).toFixed(1)}%
              </strong>{" "}
              of upgraded orders would have been late.
            </span>
          }
        >
          <div className="flex flex-col gap-5 text-xs">
            <label className="flex flex-col gap-1.5">
              <div className="flex justify-between font-medium">
                <span>Distance Cutoff</span>
                <span className="font-mono-telemetry font-bold">{distanceCutoff} km</span>
              </div>
              <input
                type="range"
                min={200}
                max={2500}
                step={50}
                value={distanceCutoff}
                onChange={(e) => setDistanceCutoff(Number(e.target.value))}
                className="cargo-slider"
              />
            </label>

            <label className="flex flex-col gap-1.5">
              <div className="flex justify-between font-medium">
                <span>Parcel Weight Cutoff</span>
                <span className="font-mono-telemetry font-bold">{weightCutoff} g</span>
              </div>
              <input
                type="range"
                min={500}
                max={20000}
                step={500}
                value={weightCutoff}
                onChange={(e) => setWeightCutoff(Number(e.target.value))}
                className="cargo-slider"
              />
            </label>

            <label className="flex flex-col gap-1.5">
              <div className="flex justify-between font-medium">
                <span>Express Courier Cost</span>
                <span className="font-mono-telemetry font-bold">
                  {formatInr(expressCost)}
                </span>
              </div>
              <input
                type="range"
                min={50}
                max={300}
                step={10}
                value={expressCost}
                onChange={(e) => setExpressCost(Number(e.target.value))}
                className="cargo-slider"
              />
            </label>

            <label className="flex flex-col gap-1.5">
              <div className="flex justify-between font-medium">
                <span>Average Late / Return Loss</span>
                <span className="font-mono-telemetry font-bold">
                  {formatInr(avgLateLoss)}
                </span>
              </div>
              <input
                type="range"
                min={200}
                max={1000}
                step={25}
                value={avgLateLoss}
                onChange={(e) => setAvgLateLoss(Number(e.target.value))}
                className="cargo-slider"
              />
            </label>
          </div>
        </WaybillCard>

        <WaybillCard
          accentTone={sim && sim.net_inr_savings >= 0 ? "low" : "high"}
          eyebrow="Manual Rule vs. AI Targeting"
          title="Financial Impact Comparison"
          className="lg:col-span-8"
        >
          {error ? (
            <p className="text-sm text-[var(--signal-high)]">{error}</p>
          ) : !sim ? (
            <div className="h-64 animate-pulse rounded-[10px] bg-[var(--surface-elevated)]" />
          ) : (
            <div className="grid grid-cols-1 xl:grid-cols-12 gap-5 items-center">
              <div className="xl:col-span-7">
                <WaterfallRoiChart
                  grossLossAvoidedInr={sim.gross_loss_prevented_inr}
                  addedFreightSpendInr={sim.added_freight_spend_inr}
                  netSavingsInr={sim.net_inr_savings}
                />
              </div>

              <div className="xl:col-span-5 flex flex-col gap-3">
                <div
                  className={`rounded-[12px] border p-4 text-xs leading-relaxed ${
                    sim.net_inr_savings >= 0
                      ? "border-[var(--signal-low-border)] bg-[var(--signal-low-bg)] text-[var(--ink-primary)]"
                      : "border-[var(--signal-high-border)] bg-[var(--signal-high-bg)] text-[var(--ink-primary)]"
                  }`}
                >
                  <p className="font-mono-telemetry text-[10px] font-bold uppercase tracking-wider mb-1.5">
                    Plain-English Financial Takeaway
                  </p>
                  {sim.net_inr_savings >= 0 ? (
                    <p>
                      Upgrading shipments over <strong>{distanceCutoff} km</strong> or{" "}
                      <strong>{weightCutoff.toLocaleString()} g</strong> saves{" "}
                      <strong>{formatInr(sim.net_inr_savings)}</strong> net across{" "}
                      {sim.orders_impacted.toLocaleString()} orders.
                    </p>
                  ) : (
                    <p>
                      <strong>Warning:</strong> Upgrading every parcel over{" "}
                      <strong>{distanceCutoff} km</strong> or{" "}
                      <strong>{weightCutoff.toLocaleString()} g</strong> upgrades{" "}
                      <strong>{sim.orders_impacted.toLocaleString()}</strong> mostly safe orders,
                      losing <strong>{formatInr(Math.abs(sim.net_inr_savings))}</strong>.
                    </p>
                  )}
                </div>

                <div className="rounded-[12px] border border-[var(--signal-low-border)] bg-[var(--signal-low-bg)] p-4 text-xs">
                  <p className="flex items-center gap-1 font-mono-telemetry text-[10px] font-bold uppercase tracking-wider text-[var(--signal-low)]">
                    <Sparkles className="h-3.5 w-3.5" aria-hidden="true" />
                    AI Smart Risk Targeting ROI
                  </p>
                  <p className="mt-1 font-mono-telemetry text-xl font-bold text-[var(--signal-low)]">
                    +{formatInr(aiBenchmarkNetInr)} Saved
                  </p>
                  <p className="mt-1 text-[11px] text-[var(--ink-secondary)]">
                    Selective AI scoring upgrades only truly risky shipments where loss avoided
                    beats freight cost.
                  </p>
                </div>
              </div>
            </div>
          )}
        </WaybillCard>
      </div>
    </div>
  );
}
