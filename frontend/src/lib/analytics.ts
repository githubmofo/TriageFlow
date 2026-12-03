import type { TelemetryEventName } from "../types/api";
import { apiClient } from "./apiClient";

export type ConsentChoice = "accepted" | "essential" | null;

const CONSENT_KEY = "triageflow_consent_v1";
const SESSION_KEY = "triageflow_session_v1";

declare global {
  interface Window {
    gtag?: (...args: unknown[]) => void;
    plausible?: (eventName: string, options?: { props?: Record<string, unknown> }) => void;
  }
}

export function getConsentChoice(): ConsentChoice {
  try {
    const raw = window.localStorage.getItem(CONSENT_KEY);
    return raw === "accepted" || raw === "essential" ? raw : null;
  } catch {
    return null;
  }
}

export function setConsentChoice(choice: Exclude<ConsentChoice, null>): void {
  try {
    window.localStorage.setItem(CONSENT_KEY, choice);
  } catch {
    // Ignore storage quota / restricted iframe contexts
  }
}

export function clearConsentChoice(): void {
  try {
    window.localStorage.removeItem(CONSENT_KEY);
  } catch {
    // Ignore storage errors
  }
}

function getOrCreateSessionId(): string {
  try {
    const existing = window.sessionStorage.getItem(SESSION_KEY);
    if (existing) return existing;
    const nextId =
      typeof crypto !== "undefined" && typeof crypto.randomUUID === "function"
        ? crypto.randomUUID().slice(0, 16)
        : `sess_${Math.random().toString(36).slice(2, 12)}`;
    window.sessionStorage.setItem(SESSION_KEY, nextId);
    return nextId;
  } catch {
    return "sess_ephemeral";
  }
}

export function trackAnalyticsEvent(
  eventName: TelemetryEventName,
  pagePath: string,
  metadata: Record<string, string | number | boolean> = {}
): void {
  if (getConsentChoice() !== "accepted") {
    return;
  }

  const sessionId = getOrCreateSessionId();
  void apiClient
    .trackTelemetryEvent({
      event_name: eventName,
      page_path: pagePath,
      session_id: sessionId,
      metadata,
    })
    .catch(() => {
      // Analytics never interrupts warehouse operations
    });

  if (typeof window.plausible === "function") {
    window.plausible(eventName, { props: { pagePath, ...metadata } });
  }
  if (typeof window.gtag === "function") {
    window.gtag("event", eventName, { page_path: pagePath, ...metadata });
  }
}
