import { motion } from "framer-motion";
import {
  ArrowRight,
  Download,
  FileSpreadsheet,
  FlaskConical,
  Search,
  ShieldAlert,
  Sparkles,
  UploadCloud,
} from "lucide-react";
import { useCallback, useEffect, useState } from "react";
import { RiskGaugeDial } from "../components/charts/RiskGaugeDial";
import {
  ActionStamp,
  SignalBadge,
  humanizeActionCode,
} from "../components/primitives/SignalBadge";
import { TactileButton } from "../components/primitives/TactileButton";
import { WaybillCard } from "../components/primitives/WaybillCard";
import { OrderInspectorDrawer } from "../components/workspace/OrderInspectorDrawer";
import { ShapDriverList } from "../components/workspace/ShapDriverList";
import { trackAnalyticsEvent } from "../lib/analytics";
import { apiClient } from "../lib/apiClient";
import { formatInr } from "../lib/formatters";
import type {
  ActionCode,
  BatchAuditResponse,
  ModelCard,
  OrderScoreRequest,
  OrderScoreResponse,
  TriageQueueItem,
  ViewMode,
} from "../types/api";

interface LiveTriagePageProps {
  modelCard?: ModelCard;
  viewMode: ViewMode;
  totalActionedCount: number;
  onDatabaseChanged: () => void;
}

type TriageTab = "queue" | "batch" | "single";

const OUTCOME_FILTERS: Array<{ key: string; label: string }> = [
  { key: "ALL", label: "ALL" },
  { key: "PENDING_REVIEW", label: "PENDING_REVIEW" },
  { key: "PRIORITY_PACKED", label: "PRIORITY_PACKED" },
  { key: "COURIER_UPGRADED", label: "COURIER_UPGRADED" },
  { key: "CUSTOMER_NOTIFIED", label: "CUSTOMER_NOTIFIED" },
  { key: "NO_INTERVENTION_NEEDED", label: "NO_INTERVENTION_NEEDED" },
];

const QUICK_BUTTONS: Array<{
  code: ActionCode;
  label: string;
  note: string;
  variant: "primary" | "secondary";
}> = [
  {
    code: "PRIORITY_PACKED",
    label: "⚡ Priority Packed",
    note: "1-click priority packing",
    variant: "secondary",
  },
  {
    code: "COURIER_UPGRADED",
    label: "🚀 Courier Upgraded",
    note: "1-click express upgrade",
    variant: "primary",
  },
  {
    code: "CUSTOMER_NOTIFIED",
    label: "💬 Customer Notified",
    note: "1-click ETA notification",
    variant: "secondary",
  },
  {
    code: "NO_INTERVENTION_NEEDED",
    label: "➖ No Intervention Needed",
    note: "1-click monitor only",
    variant: "secondary",
  },
];

const DEFAULT_SINGLE_FORM: OrderScoreRequest = {
  order_id: "lab_ord_7741",
  order_purchase_timestamp: "2026-11-18T14:30:00",
  order_estimated_delivery_date: "2026-11-23T14:30:00",
  item_count: 2,
  total_price: 2800,
  total_freight: 85,
  total_weight_g: 4500,
  total_volume_cm3: 18000,
  seller_id: "unseen_seller_lab",
  primary_category: "electronics",
  seller_state: "SP",
  customer_state: "AM",
  seller_lat: -23.5505,
  seller_lng: -46.6333,
  cust_lat: -3.119,
  cust_lng: -60.0217,
};

export function LiveTriagePage({
  modelCard,
  viewMode,
  totalActionedCount,
  onDatabaseChanged,
}: LiveTriagePageProps) {
  const [activeTab, setActiveTab] = useState<TriageTab>("queue");

  // Queue state
  const [tierFilter, setTierFilter] = useState<string>("HIGH");
  const [outcomeFilter, setOutcomeFilter] = useState<string>("PENDING_REVIEW");
  const [searchQuery, setSearchQuery] = useState("");
  const [queueItems, setQueueItems] = useState<TriageQueueItem[]>([]);
  const [allSnapshot, setAllSnapshot] = useState<TriageQueueItem[]>([]);
  const [queueLoading, setQueueLoading] = useState(false);
  const [queueError, setQueueError] = useState<string | null>(null);
  const [quickBusyOrderId, setQuickBusyOrderId] = useState<string | null>(null);
  const [selectedOrder, setSelectedOrder] = useState<TriageQueueItem | null>(null);

  // Batch CSV state
  const [scanning, setScanning] = useState(false);
  const [batchResult, setBatchResult] = useState<BatchAuditResponse | null>(null);
  const [batchError, setBatchError] = useState<string | null>(null);

  // Single-order tester state
  const [singleForm, setSingleForm] = useState<OrderScoreRequest>(DEFAULT_SINGLE_FORM);
  const [honeypotWebsite, setHoneypotWebsite] = useState("");
  const [injectLeakage, setInjectLeakage] = useState(false);
  const [singleLoading, setSingleLoading] = useState(false);
  const [singleResult, setSingleResult] = useState<OrderScoreResponse | null>(null);
  const [singleError, setSingleError] = useState<string | null>(null);

  const isTech = viewMode === "technical";

  const loadQueue = useCallback(async () => {
    setQueueLoading(true);
    setQueueError(null);
    try {
      const [filteredRes, allRes] = await Promise.all([
        apiClient.getTriageQueue(tierFilter, "ALL", outcomeFilter),
        apiClient.getTriageQueue("ALL", "ALL", "ALL"),
      ]);
      setQueueItems(filteredRes.items);
      setAllSnapshot(allRes.items);
    } catch (err) {
      setQueueError(
        err instanceof Error ? err.message : "Failed to load triage queue."
      );
    } finally {
      setQueueLoading(false);
    }
  }, [outcomeFilter, tierFilter]);

  useEffect(() => {
    void loadQueue();
  }, [loadQueue]);

  function handleActionLogged(
    orderId: string,
    newStatus: string,
    actionTaken: string,
    operatorName: string,
    notes: string | null
  ) {
    const patch = (row: TriageQueueItem): TriageQueueItem =>
      row.order_id === orderId
        ? {
            ...row,
            status: newStatus,
            last_action_taken: actionTaken,
            last_action_by: operatorName,
            last_action_notes: notes,
          }
        : row;
    setQueueItems((prev) => prev.map(patch));
    setAllSnapshot((prev) => prev.map(patch));
    setSelectedOrder((prev) => (prev ? patch(prev) : null));
    onDatabaseChanged();
    void loadQueue();
  }

  async function handleQuickCardAction(
    orderId: string,
    actionTaken: ActionCode,
    note: string
  ) {
    setQuickBusyOrderId(orderId);
    setQueueError(null);
    try {
      const res = await apiClient.logAction({
        order_id: orderId,
        action_taken: actionTaken,
        operator_name: "Ops_Manager",
        notes: note,
      });
      trackAnalyticsEvent("action_logged", "/triage", { action_taken: actionTaken });
      handleActionLogged(
        orderId,
        res.order_status,
        res.action_taken,
        res.operator_name,
        res.notes
      );
    } catch (err) {
      setQueueError(
        err instanceof Error ? err.message : "Failed to log quick action."
      );
    } finally {
      setQuickBusyOrderId(null);
    }
  }

  async function runManifestAudit(file: File | Blob, filename: string) {
    setScanning(true);
    setBatchError(null);
    try {
      const res = await apiClient.auditManifest(file, filename);
      setBatchResult(res);
      trackAnalyticsEvent("manifest_audited", "/triage", { total_orders: res.total_orders });
      onDatabaseChanged();
      await loadQueue();
    } catch (err) {
      setBatchError(
        err instanceof Error ? err.message : "CSV manifest audit failed."
      );
    } finally {
      setScanning(false);
    }
  }

  async function handleAuditSample() {
    setScanning(true);
    setBatchError(null);
    try {
      const resp = await fetch("/sample_manifest_100.csv");
      if (!resp.ok) throw new Error("Sample manifest file not bundled.");
      const blob = await resp.blob();
      await runManifestAudit(blob, "sample_manifest_100.csv");
    } catch (err) {
      setBatchError(
        err instanceof Error ? err.message : "Failed to audit sample CSV."
      );
      setScanning(false);
    }
  }

  function downloadBatchCsv() {
    if (!batchResult) return;
    const headers = [
      "order_id",
      "risk_pct",
      "risk_tier",
      "action_code",
      "expected_loss_inr",
      "expected_net_savings_inr",
    ];
    const rows = batchResult.orders.map((o) =>
      [
        o.order_id,
        o.risk_pct,
        o.risk_tier,
        o.action_code,
        o.expected_loss_inr,
        o.expected_net_savings_inr,
      ].join(",")
    );
    const csv = [headers.join(","), ...rows].join("\n");
    const blob = new Blob([csv], { type: "text/csv;charset=utf-8" });
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = "scored_manifest.csv";
    a.click();
    URL.revokeObjectURL(url);
  }

  function fillHighRiskSample() {
    setInjectLeakage(false);
    setSingleForm({
      order_id: `urgent_ord_${Math.floor(1000 + Math.random() * 9000)}`,
      order_purchase_timestamp: "2026-11-24T17:45:00",
      order_estimated_delivery_date: "2026-11-27T17:45:00",
      item_count: 3,
      total_price: 4200,
      total_freight: 110,
      total_weight_g: 9800,
      total_volume_cm3: 32000,
      seller_id: "unseen_heavy_seller",
      primary_category: "electronics",
      seller_state: "SP",
      customer_state: "AM",
      seller_lat: -23.5505,
      seller_lng: -46.6333,
      cust_lat: -3.119,
      cust_lng: -60.0217,
    });
  }

  async function handleScoreSingle(e: React.FormEvent) {
    e.preventDefault();
    if (honeypotWebsite.trim()) {
      setSingleError("Automated spam submission blocked.");
      return;
    }
    setSingleLoading(true);
    setSingleError(null);
    setSingleResult(null);
    try {
      const payload: OrderScoreRequest = { ...singleForm };
      if (injectLeakage) {
        payload.order_delivered_customer_date = "2026-11-28T10:00:00";
      }
      const res = await apiClient.scoreOrder(payload);
      setSingleResult(res);
      trackAnalyticsEvent("order_scored", "/triage", { risk_tier: res.risk_tier });
      onDatabaseChanged();
      await loadQueue();
    } catch (err) {
      setSingleError(
        err instanceof Error ? err.message : "Scoring request failed."
      );
    } finally {
      setSingleLoading(false);
    }
  }

  // Top 4-Card KPI calculations
  const highRiskPending = allSnapshot.filter(
    (r) => r.risk_tier === "HIGH" && r.status === "PENDING_REVIEW"
  ).length;
  const upgradedOrPacked = allSnapshot.filter(
    (r) =>
      r.last_action_taken === "COURIER_UPGRADED" ||
      r.last_action_taken === "PRIORITY_PACKED"
  ).length;
  const protectedValueInr = allSnapshot
    .filter(
      (r) =>
        r.status === "ACTIONED" &&
        r.last_action_taken !== "NO_INTERVENTION_NEEDED"
    )
    .reduce((acc, r) => acc + r.expected_net_savings_inr, 0);

  const visibleItems = queueItems.filter((item) => {
    if (!searchQuery.trim()) return true;
    const q = searchQuery.toLowerCase();
    return (
      item.order_id.toLowerCase().includes(q) ||
      item.seller_state.toLowerCase().includes(q) ||
      item.customer_state.toLowerCase().includes(q)
    );
  });

  const TABS: Array<{ key: TriageTab; label: string }> = [
    { key: "queue", label: "Warehouse Action Queue" },
    { key: "batch", label: "Batch CSV Scanner" },
    { key: "single", label: "Test Single Order" },
  ];

  return (
    <div className="flex flex-col gap-6">
      <header className="flex flex-col gap-3 sm:flex-row sm:items-end sm:justify-between">
        <div>
          <p className="font-mono-telemetry text-[11px] font-semibold uppercase tracking-[0.1em] text-[var(--ink-muted)]">
            02 · Warehouse Operations Queue
          </p>
          <h1 className="mt-1 text-2xl sm:text-3xl font-bold text-[var(--ink-primary)]">
            Live Order Triage &amp; Manifest Scanner
          </h1>
          <p className="mt-1 text-sm text-[var(--ink-secondary)]">
            Step 1: Filter High-Risk orders → Step 2: Check plain-English delay reasons → Step 3:
            Stamp the exact warehouse action taken
          </p>
        </div>

        <div
          role="tablist"
          aria-label="Triage workspace modes"
          className="inline-flex rounded-[12px] border border-[var(--border-hairline)] bg-[var(--surface-card)] p-1 shrink-0"
        >
          {TABS.map((tab) => {
            const active = activeTab === tab.key;
            return (
              <button
                key={tab.key}
                type="button"
                role="tab"
                aria-selected={active}
                onClick={() => setActiveTab(tab.key)}
                className={`relative rounded-[9px] px-3.5 py-2 text-xs font-semibold cursor-pointer transition-colors focus-visible:outline-2 focus-visible:outline-[var(--signal-info)] ${
                  active
                    ? "text-[var(--ink-primary)]"
                    : "text-[var(--ink-muted)] hover:text-[var(--ink-primary)]"
                }`}
              >
                {active && (
                  <motion.span
                    layoutId="triage-tab-pill"
                    transition={{ type: "spring", stiffness: 360, damping: 26 }}
                    className="absolute inset-0 rounded-[9px] bg-[var(--surface-elevated)] border border-[var(--border-hairline)]"
                    aria-hidden="true"
                  />
                )}
                <span className="relative z-10">{tab.label}</span>
              </button>
            );
          })}
        </div>
      </header>

      {/* Command-Center Grade 4-Card KPI Strip */}
      <div className="grid grid-cols-2 lg:grid-cols-4 gap-4">
        <WaybillCard accentTone="high" eyebrow="High-Risk Pending">
          <p className="font-mono-telemetry text-2xl font-bold text-[var(--signal-high)]">
            {highRiskPending}
          </p>
          <p className="mt-1 text-xs text-[var(--ink-muted)]">
            Urgent orders awaiting floor action
          </p>
        </WaybillCard>
        <WaybillCard accentTone="low" eyebrow="Total Actioned">
          <p className="font-mono-telemetry text-2xl font-bold text-[var(--signal-low)]">
            {totalActionedCount}
          </p>
          <p className="mt-1 text-xs text-[var(--ink-muted)]">
            Stamped with parcel intervention
          </p>
        </WaybillCard>
        <WaybillCard accentTone="info" eyebrow="Upgraded / Priority Packed">
          <p className="font-mono-telemetry text-2xl font-bold text-[var(--signal-info)]">
            {upgradedOrPacked}
          </p>
          <p className="mt-1 text-xs text-[var(--ink-muted)]">
            Physical dispatch interventions
          </p>
        </WaybillCard>
        <WaybillCard accentTone="low" eyebrow="Protected Value (₹)">
          <p className="font-mono-telemetry text-2xl font-bold text-[var(--signal-low)]">
            {formatInr(protectedValueInr)}
          </p>
          <p className="mt-1 text-xs text-[var(--ink-muted)]">
            Net savings on actioned shipments
          </p>
        </WaybillCard>
      </div>

      {/* TAB 1: QUEUE */}
      {activeTab === "queue" && (
        <section className="flex flex-col gap-4">
          <div className="flex flex-col gap-3 rounded-[14px] border border-[var(--border-hairline)] bg-[var(--surface-card)] p-3.5">
            <div className="flex flex-wrap items-center justify-between gap-3">
              <div className="flex flex-wrap items-center gap-2">
                <span className="font-mono-telemetry text-[10px] font-semibold uppercase tracking-wider text-[var(--ink-muted)]">
                  Risk Tier:
                </span>
                {["HIGH", "MEDIUM", "ALL"].map((tier) => (
                  <button
                    key={tier}
                    type="button"
                    onClick={() => setTierFilter(tier)}
                    className={`rounded-full border px-3 py-1 font-mono-telemetry text-xs font-semibold cursor-pointer ${
                      tierFilter === tier
                        ? "border-[var(--ink-primary)] bg-[var(--ink-primary)] text-[var(--ink-on-dark)]"
                        : "border-[var(--border-hairline)] bg-[var(--surface-elevated)] text-[var(--ink-secondary)]"
                    }`}
                  >
                    {tier}
                  </button>
                ))}
              </div>

              <div className="relative w-full sm:w-[240px]">
                <Search
                  className="absolute left-3 top-1/2 -translate-y-1/2 h-3.5 w-3.5 text-[var(--ink-muted)]"
                  aria-hidden="true"
                />
                <input
                  type="search"
                  placeholder="Search order ID or state…"
                  value={searchQuery}
                  onChange={(e) => setSearchQuery(e.target.value)}
                  className="w-full rounded-[8px] border border-[var(--border-hairline)] bg-[var(--surface-canvas)] py-1.5 pl-8 pr-3 text-xs text-[var(--ink-primary)] focus-visible:outline-2 focus-visible:outline-[var(--signal-info)]"
                />
              </div>
            </div>

            {/* Outcome Filter Pills */}
            <div className="flex flex-wrap items-center gap-1.5 border-t border-[var(--border-hairline)] pt-2.5">
              <span className="font-mono-telemetry text-[10px] font-semibold uppercase tracking-wider text-[var(--ink-muted)] mr-1">
                Outcome:
              </span>
              {OUTCOME_FILTERS.map((opt) => (
                <button
                  key={opt.key}
                  type="button"
                  onClick={() => setOutcomeFilter(opt.key)}
                  className={`rounded-full border px-2.5 py-1 font-mono-telemetry text-[11px] font-semibold cursor-pointer ${
                    outcomeFilter === opt.key
                      ? "border-[var(--signal-info)] bg-[var(--signal-info-bg)] text-[var(--signal-info)]"
                      : "border-[var(--border-hairline)] bg-[var(--surface-elevated)] text-[var(--ink-secondary)]"
                  }`}
                >
                  {opt.label}
                </button>
              ))}
            </div>
          </div>

          {queueError && (
            <p className="rounded-[10px] border border-[var(--signal-high-border)] bg-[var(--signal-high-bg)] p-3 text-xs text-[var(--signal-high)]">
              {queueError}
            </p>
          )}

          {queueLoading ? (
            <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
              {[0, 1, 2, 3].map((k) => (
                <div
                  key={k}
                  className="h-36 animate-pulse rounded-[14px] border border-[var(--border-hairline)] bg-[var(--surface-card)]"
                />
              ))}
            </div>
          ) : visibleItems.length === 0 ? (
            <WaybillCard accentTone="neutral" title="No Orders Match Active Filters">
              <p className="text-sm text-[var(--ink-secondary)]">
                Switch Outcome/Tier filters to ALL or click Reset &amp; Seed 100 Demo Orders.
              </p>
            </WaybillCard>
          ) : (
            <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
              {visibleItems.slice(0, 30).map((item) => {
                const tone =
                  item.risk_tier === "HIGH"
                    ? "high"
                    : item.risk_tier === "MEDIUM"
                      ? "medium"
                      : "low";
                const isPending = item.status === "PENDING_REVIEW";
                const isActioned =
                  item.status === "ACTIONED" && Boolean(item.last_action_taken);
                const busy = quickBusyOrderId === item.order_id;
                return (
                  <WaybillCard
                    key={item.order_id}
                    interactive
                    accentTone={tone}
                    onClick={() => setSelectedOrder(item)}
                    eyebrow={`${item.seller_state} → ${item.customer_state} · ${item.distance_km?.toFixed(0) ?? "—"} km`}
                    title={item.order_id}
                    headerRight={
                      <div className="flex flex-col items-end gap-1">
                        <SignalBadge
                          tier={item.risk_tier}
                          pctLabel={`${(item.risk_score * 100).toFixed(1)}%`}
                        />
                        <ActionStamp
                          status={item.status}
                          lastActionTaken={item.last_action_taken}
                        />
                      </div>
                    }
                    footer={
                      <div className="flex flex-col gap-2.5">
                        {isActioned ? (
                          <div className="flex flex-wrap items-center justify-between gap-2 text-xs">
                            <span className="font-medium text-[var(--signal-low)]">
                              <strong>Executed:</strong>{" "}
                              {humanizeActionCode(item.last_action_taken)} · by{" "}
                              <strong>{item.last_action_by || "Ops_Manager"}</strong>
                              {item.last_action_notes ? ` (${item.last_action_notes})` : ""}
                            </span>
                            <span className="font-mono-telemetry font-bold text-[var(--signal-low)] shrink-0">
                              {formatInr(item.expected_net_savings_inr)}
                            </span>
                          </div>
                        ) : (
                          <div className="flex items-center justify-between gap-2">
                            <span className="truncate font-medium text-[var(--ink-primary)]">
                              Recommended: {item.action_label}
                            </span>
                            <span className="font-mono-telemetry font-bold text-[var(--signal-low)] shrink-0">
                              Net {formatInr(item.expected_net_savings_inr)}
                            </span>
                          </div>
                        )}

                        {isPending && (
                          <div
                            className="grid grid-cols-2 gap-1.5"
                            onClick={(e) => e.stopPropagation()}
                          >
                            {QUICK_BUTTONS.map((btn) => (
                              <TactileButton
                                key={btn.code}
                                size="sm"
                                variant={btn.variant}
                                disabled={busy}
                                onClick={() =>
                                  void handleQuickCardAction(
                                    item.order_id,
                                    btn.code,
                                    btn.note
                                  )
                                }
                              >
                                {btn.label}
                              </TactileButton>
                            ))}
                          </div>
                        )}
                      </div>
                    }
                  >
                    <ShapDriverList
                      reasons={item.reasons}
                      compact
                      technicalMode={isTech}
                    />
                  </WaybillCard>
                );
              })}
            </div>
          )}
        </section>
      )}

      {/* TAB 2: BATCH CSV SCANNER */}
      {activeTab === "batch" && (
        <section className="flex flex-col gap-5">
          <WaybillCard
            accentTone="info"
            eyebrow="Bulk Warehouse Manifest Audit"
            title="Upload Pre-Dispatch CSV"
            headerRight={
              <TactileButton
                variant="secondary"
                size="sm"
                disabled={scanning}
                onClick={() => void handleAuditSample()}
              >
                <FileSpreadsheet className="h-4 w-4" aria-hidden="true" />
                Audit 100-Row Holdout Sample
              </TactileButton>
            }
          >
            <label className="relative flex cursor-pointer flex-col items-center justify-center overflow-hidden rounded-[12px] border-2 border-dashed border-[var(--border-strong)] bg-[var(--surface-elevated)] px-6 py-10 text-center hover:border-[var(--ink-primary)]">
              {scanning && (
                <div
                  aria-hidden="true"
                  className="manifest-scan-beam pointer-events-none absolute inset-x-0 top-0 h-12 bg-gradient-to-b from-transparent via-[oklch(0.49_0.14_242/0.25)] to-transparent"
                />
              )}
              <UploadCloud
                className="h-8 w-8 text-[var(--ink-secondary)]"
                aria-hidden="true"
              />
              <span className="mt-2 text-sm font-semibold text-[var(--ink-primary)]">
                {scanning
                  ? "Scoring orders & identifying risk reasons…"
                  : "Drop a CSV manifest here or click to browse"}
              </span>
              <span className="mt-1 text-xs text-[var(--ink-muted)]">
                Include order ID, timestamps, price, freight, seller, and state columns.
              </span>
              <input
                type="file"
                accept=".csv"
                className="sr-only"
                disabled={scanning}
                onChange={(e) => {
                  const f = e.target.files?.[0];
                  if (f) void runManifestAudit(f, f.name);
                }}
              />
            </label>

            {batchError && (
              <p className="mt-3 rounded-[8px] border border-[var(--signal-high-border)] bg-[var(--signal-high-bg)] p-3 text-xs text-[var(--signal-high)]">
                {batchError}
              </p>
            )}
          </WaybillCard>

          {batchResult && (
            <WaybillCard
              accentTone="low"
              eyebrow="Audit Complete"
              title={`Scored ${batchResult.total_orders} Pre-Dispatch Orders`}
              headerRight={
                <TactileButton
                  variant="secondary"
                  size="sm"
                  onClick={downloadBatchCsv}
                >
                  <Download className="h-4 w-4" aria-hidden="true" />
                  Export Sorted CSV
                </TactileButton>
              }
            >
              <div className="grid grid-cols-2 sm:grid-cols-4 gap-3 mb-4 text-xs">
                <div className="rounded-[10px] bg-[var(--signal-high-bg)] p-3">
                  <p className="text-[var(--signal-high)] font-semibold">HIGH RISK</p>
                  <p className="font-mono-telemetry text-xl font-bold">
                    {batchResult.high_risk_count}
                  </p>
                </div>
                <div className="rounded-[10px] bg-[var(--signal-medium-bg)] p-3">
                  <p className="text-[var(--signal-medium)] font-semibold">MEDIUM RISK</p>
                  <p className="font-mono-telemetry text-xl font-bold">
                    {batchResult.medium_risk_count}
                  </p>
                </div>
                <div className="rounded-[10px] bg-[var(--signal-low-bg)] p-3">
                  <p className="text-[var(--signal-low)] font-semibold">LOW RISK</p>
                  <p className="font-mono-telemetry text-xl font-bold">
                    {batchResult.low_risk_count}
                  </p>
                </div>
                <div className="rounded-[10px] bg-[var(--surface-elevated)] p-3">
                  <p className="text-[var(--ink-muted)] font-semibold">TOTAL NET SAVINGS</p>
                  <p className="font-mono-telemetry text-xl font-bold text-[var(--signal-low)]">
                    {formatInr(batchResult.total_expected_savings_inr)}
                  </p>
                </div>
              </div>

              <div className="overflow-x-auto">
                <table className="w-full text-left text-xs">
                  <thead className="border-b border-[var(--border-hairline)] font-mono-telemetry text-[10px] uppercase text-[var(--ink-muted)]">
                    <tr>
                      <th className="py-2 pr-3">Order ID</th>
                      <th className="py-2 pr-3">Risk</th>
                      <th className="py-2 pr-3">Tier</th>
                      <th className="py-2 pr-3">Action</th>
                      <th className="py-2 text-right">Net INR</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-[var(--border-hairline)]">
                    {batchResult.orders.slice(0, 12).map((row) => (
                      <tr key={row.order_id}>
                        <td className="py-2 pr-3 font-mono-telemetry font-semibold">
                          {row.order_id}
                        </td>
                        <td className="py-2 pr-3 font-mono-telemetry">{row.risk_pct}</td>
                        <td className="py-2 pr-3">
                          <SignalBadge tier={row.risk_tier} />
                        </td>
                        <td className="py-2 pr-3">{row.action_code}</td>
                        <td className="py-2 text-right font-mono-telemetry font-semibold text-[var(--signal-low)]">
                          {formatInr(row.expected_net_savings_inr)}
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </WaybillCard>
          )}
        </section>
      )}

      {/* TAB 3: TEST SINGLE ORDER */}
      {activeTab === "single" && (
        <section className="grid grid-cols-1 lg:grid-cols-12 gap-5">
          <WaybillCard
            accentTone="neutral"
            eyebrow="Pre-Dispatch Simulator"
            title="Test Single Order"
            headerRight={
              <TactileButton
                variant="secondary"
                size="sm"
                onClick={fillHighRiskSample}
              >
                <Sparkles className="h-3.5 w-3.5" aria-hidden="true" />
                Fill High-Risk Sample Order
              </TactileButton>
            }
            className="lg:col-span-6"
          >
            <form onSubmit={handleScoreSingle} className="grid grid-cols-1 sm:grid-cols-2 gap-3 text-xs">
              {/* Invisible anti-spam honeypot field for bots */}
              <div className="sr-only" aria-hidden="true">
                <label htmlFor="triage_hp_website">Website</label>
                <input
                  id="triage_hp_website"
                  name="website"
                  type="text"
                  tabIndex={-1}
                  autoComplete="off"
                  value={honeypotWebsite}
                  onChange={(e) => setHoneypotWebsite(e.target.value)}
                />
              </div>
              <label className="flex flex-col gap-1">
                Order ID
                <input
                  type="text"
                  value={singleForm.order_id}
                  onChange={(e) =>
                    setSingleForm({ ...singleForm, order_id: e.target.value })
                  }
                  className="min-h-[38px] rounded-[8px] border border-[var(--border-hairline)] bg-[var(--surface-canvas)] px-2.5 font-mono-telemetry text-xs"
                />
              </label>
              <label className="flex flex-col gap-1">
                Seller State
                <input
                  type="text"
                  value={singleForm.seller_state}
                  onChange={(e) =>
                    setSingleForm({ ...singleForm, seller_state: e.target.value })
                  }
                  className="min-h-[38px] rounded-[8px] border border-[var(--border-hairline)] bg-[var(--surface-canvas)] px-2.5 font-mono-telemetry text-xs"
                />
              </label>
              <label className="flex flex-col gap-1">
                Customer State
                <input
                  type="text"
                  value={singleForm.customer_state}
                  onChange={(e) =>
                    setSingleForm({ ...singleForm, customer_state: e.target.value })
                  }
                  className="min-h-[38px] rounded-[8px] border border-[var(--border-hairline)] bg-[var(--surface-canvas)] px-2.5 font-mono-telemetry text-xs"
                />
              </label>
              <label className="flex flex-col gap-1">
                Order Value (₹)
                <input
                  type="number"
                  value={singleForm.total_price}
                  onChange={(e) =>
                    setSingleForm({
                      ...singleForm,
                      total_price: Number(e.target.value),
                    })
                  }
                  className="min-h-[38px] rounded-[8px] border border-[var(--border-hairline)] bg-[var(--surface-canvas)] px-2.5 font-mono-telemetry text-xs"
                />
              </label>
              <label className="flex flex-col gap-1">
                Parcel Weight (g)
                <input
                  type="number"
                  value={singleForm.total_weight_g ?? 0}
                  onChange={(e) =>
                    setSingleForm({
                      ...singleForm,
                      total_weight_g: Number(e.target.value),
                    })
                  }
                  className="min-h-[38px] rounded-[8px] border border-[var(--border-hairline)] bg-[var(--surface-canvas)] px-2.5 font-mono-telemetry text-xs"
                />
              </label>
              <label className="flex flex-col gap-1">
                Freight Cost (₹)
                <input
                  type="number"
                  value={singleForm.total_freight}
                  onChange={(e) =>
                    setSingleForm({
                      ...singleForm,
                      total_freight: Number(e.target.value),
                    })
                  }
                  className="min-h-[38px] rounded-[8px] border border-[var(--border-hairline)] bg-[var(--surface-canvas)] px-2.5 font-mono-telemetry text-xs"
                />
              </label>

              <details
                open={isTech}
                className="sm:col-span-2 mt-1 rounded-[8px] border border-[var(--border-hairline)] bg-[var(--surface-elevated)] p-2.5 text-xs"
              >
                <summary className="cursor-pointer font-semibold text-[var(--ink-secondary)]">
                  Developer Guardrail Check
                </summary>
                <label className="mt-2 flex items-center gap-2 text-xs text-[var(--ink-primary)] cursor-pointer">
                  <input
                    type="checkbox"
                    checked={injectLeakage}
                    onChange={(e) => setInjectLeakage(e.target.checked)}
                  />
                  <span>
                    Inject forbidden post-delivery field (`order_delivered_customer_date`) to
                    verify HTTP 422 leakage guardrail
                  </span>
                </label>
              </details>

              <div className="sm:col-span-2 pt-1">
                <TactileButton type="submit" disabled={singleLoading} className="w-full">
                  <FlaskConical className="h-4 w-4" aria-hidden="true" />
                  {singleLoading ? "Checking Order Risk…" : "Check Order Delay Risk"}
                </TactileButton>
              </div>
            </form>
          </WaybillCard>

          <WaybillCard
            accentTone={singleError ? "high" : "low"}
            eyebrow="Instant Assessment"
            title="Dispatch Recommendation"
            className="lg:col-span-6"
          >
            {singleError ? (
              <div className="flex items-start gap-2.5 rounded-[10px] border border-[var(--signal-high-border)] bg-[var(--signal-high-bg)] p-4 text-xs text-[var(--signal-high)]">
                <ShieldAlert className="mt-0.5 h-4 w-4 shrink-0" aria-hidden="true" />
                <div>
                  <p className="font-bold">Validation Guardrail Triggered</p>
                  <p className="mt-1 font-mono-telemetry">{singleError}</p>
                </div>
              </div>
            ) : singleResult ? (
              <div className="flex flex-col gap-4">
                <div className="flex items-center justify-between gap-2">
                  <SignalBadge
                    tier={singleResult.risk_tier}
                    pctLabel={singleResult.risk_pct}
                  />
                  <span className="font-mono-telemetry text-xs text-[var(--signal-low)] font-semibold">
                    Est. Net Savings: {formatInr(singleResult.expected_net_savings_inr)}
                  </span>
                </div>
                <RiskGaugeDial
                  score={singleResult.risk_score}
                  mediumThreshold={modelCard?.thresholds?.medium_risk_threshold}
                  highThreshold={modelCard?.thresholds?.high_risk_threshold}
                />
                <div className="rounded-[10px] border border-[var(--border-hairline)] bg-[var(--surface-elevated)] p-3 text-xs">
                  <span className="text-[var(--ink-muted)]">Recommended Action: </span>
                  <strong className="text-[var(--ink-primary)]">
                    {singleResult.action_label}
                  </strong>
                  <ArrowRight className="inline ml-1 h-3 w-3" aria-hidden="true" />
                </div>
                <ShapDriverList reasons={singleResult.reasons} technicalMode={isTech} />
              </div>
            ) : (
              <p className="py-12 text-center text-sm text-[var(--ink-muted)]">
                Use <strong>Fill High-Risk Sample Order</strong> or edit fields to preview live
                delivery risk and plain-English delay factors.
              </p>
            )}
          </WaybillCard>
        </section>
      )}

      <OrderInspectorDrawer
        order={selectedOrder}
        modelCard={modelCard}
        technicalMode={isTech}
        onClose={() => setSelectedOrder(null)}
        onActionLogged={handleActionLogged}
      />
    </div>
  );
}
