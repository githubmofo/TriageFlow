import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import App from "./App";
import { formatInr } from "./lib/formatters";

describe("formatInr", () => {
  it("formats Indian Rupee numbering cleanly", () => {
    expect(formatInr(0)).toBe("₹0");
    expect(formatInr(450)).toBe("₹450");
    expect(formatInr(124500)).toBe("₹1,24,500");
    expect(formatInr(-1287.5)).toBe("-₹1,288");
  });
});

function mockFetchOk() {
  return vi.fn(async (input: RequestInfo | URL) => {
    const url = String(input);
    if (url.endsWith("/health")) {
      return new Response(JSON.stringify({ status: "healthy" }), { status: 200 });
    }
    if (url.includes("/v1/dashboard-summary")) {
      return new Response(
        JSON.stringify({
          total_scored_orders: 100,
          high_risk_count: 14,
          medium_risk_count: 21,
          low_risk_count: 65,
          pending_review_count: 35,
          actioned_count: 5,
          action_completion_rate: 0.125,
          total_expected_loss_inr: 12450,
          total_expected_net_savings_inr: 24750,
          model_card: {
            thresholds: { high_risk_threshold: 0.127, medium_risk_threshold: 0.063 },
            validation_metrics: {
              calibrated_lightgbm: {
                pr_auc: 0.1789,
                brier_score: 0.0473,
                base_late_rate: 0.0534,
                recall_at_k: 0.3687,
                lift_at_k: 3.69,
                inr_impact_cost_optimal: { net_savings_inr: 24750 },
              },
              logistic_baseline: {
                inr_impact_cost_optimal: { net_savings_inr: -105250 },
              },
            },
          },
        }),
        { status: 200 }
      );
    }
    if (url.includes("/v1/demo/reset-seed")) {
      return new Response(
        JSON.stringify({
          status: "reset_complete",
          seeded_count: 100,
          high_risk_count: 14,
          medium_risk_count: 21,
        }),
        { status: 200 }
      );
    }
    if (url.includes("/v1/triage-queue")) {
      return new Response(
        JSON.stringify({
          total_items: 2,
          items: [
            {
              order_id: "ORD-9001",
              scored_at: "2026-12-02T10:00:00Z",
              seller_id: "SELL-01",
              seller_state: "SP",
              customer_state: "AM",
              primary_category: "electronics",
              distance_km: 2680,
              promised_sla_days: 5,
              order_value_inr: 2800,
              risk_score: 0.44,
              risk_tier: "HIGH",
              action_code: "UPGRADE_COURIER",
              action_label: "Upgrade to Express Courier",
              expected_loss_inr: 308,
              expected_net_savings_inr: 80.2,
              reasons: [
                {
                  feature: "distance_km",
                  label: "Long-haul transit distance",
                  shap_impact: 0.72,
                  feature_value: 2680,
                },
                {
                  feature: "promised_sla_days",
                  label: "Aggressive / tight promised delivery SLA",
                  shap_impact: 0.35,
                  feature_value: 5,
                },
              ],
              status: "PENDING_REVIEW",
              last_action_taken: null,
              last_action_by: null,
              last_action_notes: null,
              last_action_at: null,
            },
            {
              order_id: "ORD-9002",
              scored_at: "2026-12-02T10:05:00Z",
              seller_id: "SELL-02",
              seller_state: "RJ",
              customer_state: "BA",
              primary_category: "electronics",
              distance_km: 1420,
              promised_sla_days: 6,
              order_value_inr: 1900,
              risk_score: 0.51,
              risk_tier: "HIGH",
              action_code: "UPGRADE_COURIER",
              action_label: "Upgrade to Express Courier",
              expected_loss_inr: 260,
              expected_net_savings_inr: 49,
              reasons: [],
              status: "ACTIONED",
              last_action_taken: "PRIORITY_PACKED",
              last_action_by: "Ops_Lead",
              last_action_notes: "Staged early",
              last_action_at: "2026-12-02T10:15:00Z",
            },
          ],
        }),
        { status: 200 }
      );
    }
    if (url.includes("/v1/log-action")) {
      return new Response(
        JSON.stringify({
          action_id: 1,
          order_id: "ORD-9001",
          action_taken: "COURIER_UPGRADED",
          operator_name: "Ops_Floor",
          notes: null,
          order_status: "ACTIONED",
          created_at: "2026-12-03T10:00:00Z",
        }),
        { status: 200 }
      );
    }
    if (url.includes("/v1/scorecards")) {
      return new Response(
        JSON.stringify({
          global_late_rate: 0.0811,
          top_risky_sellers: [
            {
              seller_id: "ede0c0123456",
              seller_state: "SP",
              orders: 43,
              late_orders: 12,
              late_rate: 0.279,
              estimated_loss_inr: 5400,
            },
          ],
          top_risky_corridors: [
            {
              corridor: "SP -> AM",
              orders: 120,
              late_orders: 28,
              late_rate: 0.233,
              estimated_loss_inr: 12600,
            },
          ],
        }),
        { status: 200 }
      );
    }
    if (url.includes("/v1/simulate-policy")) {
      return new Response(
        JSON.stringify({
          holdout_orders: 14471,
          holdout_late_orders: 957,
          baseline_holdout_loss_inr: 430650,
          orders_impacted: 1200,
          true_late_captured: 320,
          late_deliveries_prevented: 208,
          added_freight_spend_inr: 144000,
          gross_loss_prevented_inr: 93600,
          net_inr_savings: -50400,
        }),
        { status: 200 }
      );
    }
    if (url.includes("/v1/telemetry/event")) {
      return new Response(
        JSON.stringify({ recorded: true }),
        { status: 200 }
      );
    }
    return new Response("{}", { status: 404 });
  });
}

describe("TriageFlow Cockpit App", () => {
  it("defaults to Business View, toggles Technical View, and renders all 4 workspaces", async () => {
    window.localStorage.clear();
    window.history.pushState({}, "", "/");
    vi.stubGlobal("fetch", mockFetchOk());
    render(<App />);

    await waitFor(() => {
      expect(screen.getByText("TriageFlow Command Center")).toBeInTheDocument();
      expect(screen.getByText("SMART DISPATCH ASSISTANT")).toBeInTheDocument();
      expect(screen.getByText("Today's Order Risk Breakdown")).toBeInTheDocument();
      expect(screen.getByText("Catch Rate Lift")).toBeInTheDocument();
    });

    // Switch to Technical View -> raw ML metrics appear
    fireEvent.click(screen.getByRole("radio", { name: "Technical View" }));
    await waitFor(() => {
      expect(screen.getByText("LGBM PR-AUC")).toBeInTheDocument();
    });

    // Switch back to Business View before checking plain-English triage pills
    fireEvent.click(screen.getByRole("radio", { name: "Business View" }));

    // Navigate to Live Order Triage & verify 4-card KPI strip, outcome badge & executed footer
    fireEvent.click(screen.getByRole("button", { name: /Live Order Triage/i }));
    await waitFor(() => {
      expect(screen.getByText("High-Risk Pending")).toBeInTheDocument();
      expect(screen.getByText("ORD-9001")).toBeInTheDocument();
      expect(screen.getByText("⚡ PRIORITY PACKED")).toBeInTheDocument();
      expect(screen.getByText(/Major Factor/)).toBeInTheDocument();
      expect(screen.getByText(/Contributing Factor/)).toBeInTheDocument();
      expect(screen.getByRole("button", { name: /Courier Upgraded/i })).toBeInTheDocument();
    });

    fireEvent.click(screen.getByText("ORD-9001"));
    await waitFor(() => {
      expect(screen.getByText(/WAYBILL INSPECTOR/i)).toBeInTheDocument();
    });
    fireEvent.click(screen.getByRole("button", { name: /Close order inspector/i }));

    // Navigate to Delay Report
    fireEvent.click(screen.getByRole("button", { name: /Delay Report/i }));
    await waitFor(() => {
      expect(screen.getAllByText("Seller & Route Delay Report").length).toBeGreaterThan(0);
      expect(screen.getByText("Total Delay Exposure (₹)")).toBeInTheDocument();
      expect(screen.getByText("How to Use This Report")).toBeInTheDocument();
      expect(screen.getAllByText("Needs SLA Review").length).toBeGreaterThanOrEqual(2);
      expect(screen.getAllByText("Seller #ede0c0 · SP · 43 orders").length).toBeGreaterThan(0);
    });

    // Navigate to Policy Simulator & verify 4-card KPI strip & AI takeaway
    fireEvent.click(screen.getByRole("button", { name: /Policy Simulator/i }));
    await waitFor(() => {
      expect(screen.getByText("Orders Affected")).toBeInTheDocument();
      expect(screen.getByText(/Plain-English Financial Takeaway/i)).toBeInTheDocument();
      expect(screen.getByText(/AI Smart Risk Targeting ROI/i)).toBeInTheDocument();
    });

    vi.unstubAllGlobals();
  });

  it("renders OfflineBanner when FastAPI healthcheck fails", async () => {
    window.history.pushState({}, "", "/");
    vi.stubGlobal(
      "fetch",
      vi.fn(async () => {
        throw new Error("Connection refused");
      })
    );
    render(<App />);
    await waitFor(() => {
      expect(
        screen.getByText("FastAPI Scoring Service Unreachable")
      ).toBeInTheDocument();
    });
    vi.unstubAllGlobals();
  });

  it("renders Privacy, Terms, Cookie Consent gating, and Custom 404 page", async () => {
    window.localStorage.clear();
    const fetchMock = mockFetchOk();
    vi.stubGlobal("fetch", fetchMock);
    window.history.pushState({}, "", "/non-existent-route");

    render(<App />);

    await waitFor(() => {
      expect(screen.getByText("Route Not Found")).toBeInTheDocument();
      expect(
        screen.getByRole("region", { name: /Cookie and analytics preferences/i })
      ).toBeInTheDocument();
    });

    // Consent not accepted yet -> no telemetry POSTs fired
    const telemetryBefore = fetchMock.mock.calls.filter(([u]) =>
      String(u).includes("/v1/telemetry/event")
    );
    expect(telemetryBefore.length).toBe(0);

    // Accept Analytics -> fires consented page_view/not_found telemetry
    fireEvent.click(screen.getByRole("button", { name: /Accept Analytics/i }));
    await waitFor(() => {
      const telemetryAfter = fetchMock.mock.calls.filter(([u]) =>
        String(u).includes("/v1/telemetry/event")
      );
      expect(telemetryAfter.length).toBeGreaterThanOrEqual(1);
    });

    // Footer links navigate cleanly to Privacy Policy & Terms of Service
    fireEvent.click(screen.getByRole("link", { name: "Privacy Policy" }));
    await waitFor(() => {
      expect(
        screen.getByText("1. Data Processed for Pre-Dispatch Scoring")
      ).toBeInTheDocument();
    });

    fireEvent.click(screen.getByRole("link", { name: "Terms of Service" }));
    await waitFor(() => {
      expect(
        screen.getByText("1. Decision-Support Scope & Human Oversight")
      ).toBeInTheDocument();
    });

    vi.unstubAllGlobals();
  });
});
