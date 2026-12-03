import type {
  BatchAuditResponse,
  DashboardSummaryResponse,
  DemoResetSeedResponse,
  HealthResponse,
  LogActionRequest,
  LogActionResponse,
  OrderScoreRequest,
  OrderScoreResponse,
  PolicySimulationRequest,
  PolicySimulationResponse,
  ScorecardsResponse,
  TelemetryEventRequest,
  TelemetryFunnelResponse,
  TriageQueueResponse,
} from "../types/api";

export class ApiClientError extends Error {
  statusCode?: number;

  constructor(message: string, statusCode?: number) {
    super(message);
    this.name = "ApiClientError";
    this.statusCode = statusCode;
  }
}

const DEFAULT_BASE_URL =
  import.meta.env.VITE_API_BASE_URL ?? "/api";

async function requestJson<T>(
  path: string,
  init: RequestInit = {},
  timeoutMs = 15000
): Promise<T> {
  const controller = new AbortController();
  const timer = window.setTimeout(() => controller.abort(), timeoutMs);

  try {
    const response = await fetch(`${DEFAULT_BASE_URL}${path}`, {
      ...init,
      signal: controller.signal,
    });

    if (!response.ok) {
      let detail = response.statusText;
      try {
        const body = (await response.json()) as { detail?: unknown };
        if (body.detail) {
          detail =
            typeof body.detail === "string"
              ? body.detail
              : JSON.stringify(body.detail);
        }
      } catch {
        // Ignore unparseable JSON error body
      }
      throw new ApiClientError(
        `API error ${response.status}: ${detail}`,
        response.status
      );
    }

    return (await response.json()) as T;
  } catch (err) {
    if (err instanceof ApiClientError) {
      throw err;
    }
    if (err instanceof DOMException && err.name === "AbortError") {
      throw new ApiClientError(
        "Request timed out waiting for FastAPI backend (:8000)."
      );
    }
    throw new ApiClientError(
      "FastAPI backend is offline. Start it with `uvicorn api.main:app --reload --port 8000`."
    );
  } finally {
    window.clearTimeout(timer);
  }
}

export const apiClient = {
  healthCheck: () => requestJson<HealthResponse>("/health"),

  getDashboardSummary: () =>
    requestJson<DashboardSummaryResponse>("/v1/dashboard-summary"),

  scoreOrder: (payload: OrderScoreRequest) =>
    requestJson<OrderScoreResponse>("/v1/score-order", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    }),

  auditManifest: (file: File | Blob, filename = "manifest.csv") => {
    const form = new FormData();
    form.append("file", file, filename);
    return requestJson<BatchAuditResponse>("/v1/audit-manifest", {
      method: "POST",
      body: form,
    });
  },

  resetDemoSeed: () =>
    requestJson<DemoResetSeedResponse>("/v1/demo/reset-seed", {
      method: "POST",
    }),

  getTriageQueue: (
    riskTier = "ALL",
    status = "ALL",
    actionTaken = "ALL"
  ) => {
    const params = new URLSearchParams({ risk_tier: riskTier });
    if (status && status !== "ALL") {
      params.set("status", status);
    }
    if (actionTaken && actionTaken !== "ALL") {
      params.set("action_taken", actionTaken);
    }
    return requestJson<TriageQueueResponse>(
      `/v1/triage-queue?${params.toString()}`
    );
  },

  logAction: (payload: LogActionRequest) =>
    requestJson<LogActionResponse>("/v1/log-action", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    }),

  getScorecards: () => requestJson<ScorecardsResponse>("/v1/scorecards"),

  simulatePolicy: (payload: PolicySimulationRequest) =>
    requestJson<PolicySimulationResponse>("/v1/simulate-policy", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    }),

  trackTelemetryEvent: (payload: TelemetryEventRequest) =>
    requestJson<{ recorded: boolean }>("/v1/telemetry/event", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    }),

  getTelemetryFunnel: () =>
    requestJson<TelemetryFunnelResponse>("/v1/telemetry/funnel"),
};
