import { Download, Search } from "lucide-react";
import { useEffect, useState } from "react";
import { CorridorTrajectoryMap } from "../components/charts/CorridorTrajectoryMap";
import { TactileButton } from "../components/primitives/TactileButton";
import { WaybillCard } from "../components/primitives/WaybillCard";
import { apiClient } from "../lib/apiClient";
import { formatInr } from "../lib/formatters";
import type { ScorecardsResponse, SellerScorecardRow } from "../types/api";

function formatSellerHeading(row: SellerScorecardRow): string {
  const shortHex = row.seller_id.slice(0, 6);
  const statePart = row.seller_state ? ` · ${row.seller_state}` : "";
  return `Seller #${shortHex}${statePart} · ${row.orders} orders`;
}

export function ScorecardsPage() {
  const [data, setData] = useState<ScorecardsResponse | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [activeCorridor, setActiveCorridor] = useState<string | null>(null);
  const [sellerSearch, setSellerSearch] = useState("");

  useEffect(() => {
    let active = true;
    apiClient
      .getScorecards()
      .then((res) => {
        if (active) setData(res);
      })
      .catch((err) => {
        if (active) {
          setError(
            err instanceof Error ? err.message : "Failed to load scorecards."
          );
        }
      });
    return () => {
      active = false;
    };
  }, []);

  function downloadSellersCsv() {
    if (!data) return;
    const headers = [
      "seller_id",
      "seller_state",
      "orders",
      "late_orders",
      "late_rate",
      "estimated_loss_inr",
    ];
    const rows = data.top_risky_sellers.map((s) =>
      [
        s.seller_id,
        s.seller_state ?? "",
        s.orders,
        s.late_orders,
        s.late_rate,
        s.estimated_loss_inr,
      ].join(",")
    );
    const blob = new Blob([[headers.join(","), ...rows].join("\n")], {
      type: "text/csv;charset=utf-8",
    });
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = "underperforming_sellers.csv";
    a.click();
    URL.revokeObjectURL(url);
  }

  if (error) {
    return (
      <WaybillCard accentTone="high" title="Scorecards Unavailable">
        <p className="text-sm text-[var(--signal-high)]">{error}</p>
      </WaybillCard>
    );
  }

  if (!data) {
    return (
      <div className="h-64 animate-pulse rounded-[14px] border border-[var(--border-hairline)] bg-[var(--surface-card)]" />
    );
  }

  const worstSeller = data.top_risky_sellers[0];
  const worstCorridor = data.top_risky_corridors[0];
  const totalExposureInr =
    data.top_risky_sellers.reduce((acc, s) => acc + s.estimated_loss_inr, 0) +
    data.top_risky_corridors.reduce((acc, c) => acc + c.estimated_loss_inr, 0);

  const filteredSellers = data.top_risky_sellers.filter(
    (s) =>
      s.seller_id.toLowerCase().includes(sellerSearch.toLowerCase()) ||
      (s.seller_state ?? "").toLowerCase().includes(sellerSearch.toLowerCase())
  );

  return (
    <div className="flex flex-col gap-6">
      <header className="flex flex-col gap-3 sm:flex-row sm:items-end sm:justify-between">
        <div>
          <p className="font-mono-telemetry text-[11px] font-semibold uppercase tracking-[0.1em] text-[var(--ink-muted)]">
            03 · Seller &amp; Route Delay Report
          </p>
          <h1 className="mt-1 text-2xl sm:text-3xl font-bold text-[var(--ink-primary)]">
            Seller &amp; Route Delay Report
          </h1>
          <p className="mt-1 max-w-[65ch] text-sm text-[var(--ink-secondary)]">
            Spot vendors with repeat dispatch delays and interstate shipping lanes losing the most
            delivery time and money.
          </p>
        </div>

        <TactileButton variant="secondary" size="sm" onClick={downloadSellersCsv}>
          <Download className="h-4 w-4" aria-hidden="true" />
          Export Seller CSV
        </TactileButton>
      </header>

      {/* Command-Center Grade 4-Card KPI Strip */}
      <div className="grid grid-cols-2 lg:grid-cols-4 gap-4">
        <WaybillCard accentTone="neutral" eyebrow="Storewide Late Rate">
          <p className="font-mono-telemetry text-2xl font-bold text-[var(--ink-primary)]">
            {(data.global_late_rate * 100).toFixed(2)}%
          </p>
          <p className="mt-1 text-xs text-[var(--ink-muted)]">
            Average late rate across all shipments
          </p>
        </WaybillCard>
        <WaybillCard accentTone="high" eyebrow="Highest-Delay Seller">
          <p className="font-mono-telemetry text-2xl font-bold text-[var(--signal-high)]">
            {worstSeller ? `${(worstSeller.late_rate * 100).toFixed(1)}%` : "—"}
          </p>
          <p className="mt-1 font-mono-telemetry text-xs text-[var(--ink-muted)]">
            {worstSeller ? formatSellerHeading(worstSeller) : "—"}
          </p>
        </WaybillCard>
        <WaybillCard accentTone="medium" eyebrow="Most Delayed Route">
          <p className="font-mono-telemetry text-2xl font-bold text-[var(--signal-medium)]">
            {worstCorridor?.corridor ?? "—"}
          </p>
          <p className="mt-1 font-mono-telemetry text-xs text-[var(--ink-muted)]">
            {worstCorridor
              ? `${(worstCorridor.late_rate * 100).toFixed(1)}% late · ${formatInr(worstCorridor.estimated_loss_inr)}`
              : ""}
          </p>
        </WaybillCard>
        <WaybillCard accentTone="high" eyebrow="Total Delay Exposure (₹)">
          <p className="font-mono-telemetry text-2xl font-bold text-[var(--signal-high)]">
            {formatInr(totalExposureInr)}
          </p>
          <p className="mt-1 text-xs text-[var(--ink-muted)]">
            Top 15 slow sellers + top 15 routes
          </p>
        </WaybillCard>
      </div>

      {/* How to Use This Report */}
      <WaybillCard accentTone="info" eyebrow="Operational Playbook" title="How to Use This Report">
        <p className="max-w-[65ch] text-xs text-[var(--ink-secondary)] leading-relaxed">
          Review vendors flagged as <strong>Needs SLA Review</strong> (&gt;=25% late deliveries)
          for tighter pickup cutoffs, and prioritize express air lanes for the top congested
          interstate routes below.
        </p>
      </WaybillCard>

      {/* Main Split: Trajectory Map + Ranked Sellers */}
      <div className="grid grid-cols-1 lg:grid-cols-12 gap-5">
        <WaybillCard
          accentTone="medium"
          eyebrow="Shipping Lane Map"
          title="Top Delayed State-to-State Routes"
          className="lg:col-span-6"
        >
          <CorridorTrajectoryMap
            corridors={data.top_risky_corridors}
            activeCorridor={activeCorridor}
            onSelectCorridor={setActiveCorridor}
          />

          <ul className="mt-4 flex flex-col gap-2">
            {data.top_risky_corridors.slice(0, 8).map((c) => {
              const highlighted = activeCorridor === c.corridor;
              return (
                <li
                  key={c.corridor}
                  onMouseEnter={() => setActiveCorridor(c.corridor)}
                  onMouseLeave={() => setActiveCorridor(null)}
                  className={`flex items-center justify-between gap-3 rounded-[8px] border px-3 py-2 text-xs transition-colors cursor-pointer ${
                    highlighted
                      ? "border-[var(--signal-high-border)] bg-[var(--signal-high-bg)]"
                      : "border-[var(--border-hairline)] bg-[var(--surface-card)]"
                  }`}
                >
                  <span className="font-mono-telemetry font-bold text-[var(--ink-primary)]">
                    {c.corridor}
                  </span>
                  <div className="flex items-center gap-3 font-mono-telemetry">
                    <span className="text-[var(--ink-muted)]">{c.orders} orders</span>
                    <span className="font-semibold text-[var(--signal-high)]">
                      {(c.late_rate * 100).toFixed(1)}%
                    </span>
                    <span className="font-semibold text-[var(--ink-primary)]">
                      {formatInr(c.estimated_loss_inr)}
                    </span>
                  </div>
                </li>
              );
            })}
          </ul>
        </WaybillCard>

        <WaybillCard
          accentTone="high"
          eyebrow="Vendor Dispatch Audit"
          title="Top 15 High-Delay Sellers"
          headerRight={
            <div className="relative w-44">
              <Search
                className="absolute left-2.5 top-1/2 -translate-y-1/2 h-3.5 w-3.5 text-[var(--ink-muted)]"
                aria-hidden="true"
              />
              <input
                type="search"
                placeholder="Filter seller or state…"
                value={sellerSearch}
                onChange={(e) => setSellerSearch(e.target.value)}
                className="w-full rounded-[8px] border border-[var(--border-hairline)] bg-[var(--surface-canvas)] py-1 pl-7 pr-2 text-xs"
              />
            </div>
          }
          className="lg:col-span-6"
        >
          <div className="flex flex-col gap-2.5">
            {filteredSellers.map((s) => {
              const needsReview = s.late_rate >= 0.25;
              return (
                <div
                  key={s.seller_id}
                  title={`Full Seller ID: ${s.seller_id}`}
                  className="rounded-[10px] border border-[var(--border-hairline)] bg-[var(--surface-elevated)] p-3 text-xs"
                >
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <span className="font-mono-telemetry font-bold text-[var(--ink-primary)]">
                      {formatSellerHeading(s)}
                    </span>
                    <span
                      className={`rounded-full border px-2 py-0.5 font-mono-telemetry text-[10px] font-bold ${
                        needsReview
                          ? "border-[var(--signal-high-border)] bg-[var(--signal-high-bg)] text-[var(--signal-high)]"
                          : "border-[var(--signal-medium-border)] bg-[var(--signal-medium-bg)] text-[var(--signal-medium)]"
                      }`}
                    >
                      {needsReview ? "Needs SLA Review" : "Monitor"}
                    </span>
                  </div>
                  <div className="mt-2 h-1.5 w-full overflow-hidden rounded-full bg-[var(--surface-card)]">
                    <div
                      style={{ width: `${Math.min(100, s.late_rate * 100)}%` }}
                      className="h-full rounded-full bg-[var(--signal-high)]"
                    />
                  </div>
                  <div className="mt-1.5 flex items-center justify-between font-mono-telemetry text-[11px] text-[var(--ink-secondary)]">
                    <span>
                      {(s.late_rate * 100).toFixed(1)}% late ({s.late_orders} missed)
                    </span>
                    <span>Exposure: {formatInr(s.estimated_loss_inr)}</span>
                  </div>
                </div>
              );
            })}
          </div>
        </WaybillCard>
      </div>
    </div>
  );
}
