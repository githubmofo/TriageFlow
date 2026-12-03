import type { PageKey } from "../components/workspace/CommandPalette";

export type AppRoute = PageKey | "privacy" | "terms" | "not_found";

interface RouteMeta {
  path: string;
  title: string;
  description: string;
}

export const ROUTE_META: Record<AppRoute, RouteMeta> = {
  command: {
    path: "/",
    title: "TriageFlow · Pre-Dispatch Delivery Risk Cockpit",
    description:
      "Spot shipments likely to miss delivery promises before dispatch, allocate warehouse review capacity, and protect return margins in INR.",
  },
  triage: {
    path: "/triage",
    title: "Live Order Triage · TriageFlow",
    description:
      "Review flagged high-risk orders, see plain-English delay drivers, audit batch CSV manifests, and record courier interventions.",
  },
  scorecards: {
    path: "/scorecards",
    title: "Seller & Route Delay Report · TriageFlow",
    description:
      "Inspect high-delay sellers and congested interstate corridors contributing to SLA breaches and return losses.",
  },
  simulator: {
    path: "/simulator",
    title: "What-If Policy Simulator · TriageFlow",
    description:
      "Simulate manual distance and weight dispatch cutoffs against AI smart targeting ROI across historical holdout orders.",
  },
  privacy: {
    path: "/privacy",
    title: "Privacy Policy · TriageFlow",
    description:
      "How TriageFlow processes pre-dispatch shipment telemetry, audit logs, and opt-in Day-1 product analytics.",
  },
  terms: {
    path: "/terms",
    title: "Terms of Service · TriageFlow",
    description:
      "Operational terms, risk-score advisory boundaries, and acceptable use rules for TriageFlow.",
  },
  not_found: {
    path: "/404",
    title: "Page Not Found (404) · TriageFlow",
    description: "The requested TriageFlow page does not exist.",
  },
};

const PATH_TO_ROUTE: Record<string, AppRoute> = {
  "/": "command",
  "/triage": "triage",
  "/scorecards": "scorecards",
  "/simulator": "simulator",
  "/privacy": "privacy",
  "/terms": "terms",
};

export function resolveRoute(pathname: string): AppRoute {
  const clean = pathname.length > 1 ? pathname.replace(/\/+$/, "") : pathname;
  return PATH_TO_ROUTE[clean] ?? "not_found";
}

export function routeToPath(route: AppRoute): string {
  return ROUTE_META[route].path;
}

export function updateDocumentMeta(route: AppRoute): void {
  const meta = ROUTE_META[route];
  document.title = meta.title;

  const descTag = document.querySelector('meta[name="description"]');
  if (descTag) {
    descTag.setAttribute("content", meta.description);
  }

  const canonical = document.querySelector('link[rel="canonical"]');
  if (canonical && route !== "not_found") {
    const origin = window.location.origin.startsWith("http")
      ? window.location.origin
      : "https://triageflow.example.com";
    canonical.setAttribute("href", `${origin}${meta.path}`);
  }
}
