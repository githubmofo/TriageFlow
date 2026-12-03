import { MotionConfig } from "framer-motion";
import { CheckCircle2, X } from "lucide-react";
import { Suspense, lazy, useCallback, useEffect, useState } from "react";
import { AppShell } from "./components/workspace/AppShell";
import { CommandPalette } from "./components/workspace/CommandPalette";
import { CookieConsentBanner } from "./components/workspace/CookieConsentBanner";
import { OfflineBanner } from "./components/workspace/OfflineBanner";
import {
  getConsentChoice,
  setConsentChoice,
  trackAnalyticsEvent,
  type ConsentChoice,
} from "./lib/analytics";
import { apiClient } from "./lib/apiClient";
import {
  resolveRoute,
  routeToPath,
  updateDocumentMeta,
  type AppRoute,
} from "./lib/router";
import { CommandCenterPage } from "./pages/CommandCenterPage";
import type { DashboardSummaryResponse, ViewMode } from "./types/api";

const LiveTriagePage = lazy(() =>
  import("./pages/LiveTriagePage").then((m) => ({ default: m.LiveTriagePage }))
);
const ScorecardsPage = lazy(() =>
  import("./pages/ScorecardsPage").then((m) => ({ default: m.ScorecardsPage }))
);
const PolicySimulatorPage = lazy(() =>
  import("./pages/PolicySimulatorPage").then((m) => ({
    default: m.PolicySimulatorPage,
  }))
);
const PrivacyPolicyPage = lazy(() =>
  import("./pages/PrivacyPolicyPage").then((m) => ({
    default: m.PrivacyPolicyPage,
  }))
);
const TermsPage = lazy(() =>
  import("./pages/TermsPage").then((m) => ({ default: m.TermsPage }))
);
const NotFoundPage = lazy(() =>
  import("./pages/NotFoundPage").then((m) => ({ default: m.NotFoundPage }))
);

function RouteSkeleton() {
  return (
    <div className="grid grid-cols-1 lg:grid-cols-12 gap-5" aria-busy="true">
      <div className="lg:col-span-5 h-56 animate-pulse rounded-[14px] border border-[var(--border-hairline)] bg-[var(--surface-card)]" />
      <div className="lg:col-span-7 h-56 animate-pulse rounded-[14px] border border-[var(--border-hairline)] bg-[var(--surface-card)]" />
    </div>
  );
}

export function App() {
  const [activeRoute, setActiveRoute] = useState<AppRoute>(() =>
    resolveRoute(window.location.pathname)
  );
  const [attemptedPath, setAttemptedPath] = useState(() => window.location.pathname);
  const [viewMode, setViewMode] = useState<ViewMode>("business");
  const [paletteOpen, setPaletteOpen] = useState(false);
  const [apiOnline, setApiOnline] = useState(false);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);
  const [toastMsg, setToastMsg] = useState<string | null>(null);
  const [summary, setSummary] = useState<DashboardSummaryResponse | null>(null);
  const [seeding, setSeeding] = useState(false);
  const [consentChoice, setConsentState] = useState<ConsentChoice>(() =>
    getConsentChoice()
  );
  const [consentBannerOpen, setConsentBannerOpen] = useState(false);

  const navigateTo = useCallback((route: AppRoute) => {
    const nextPath = routeToPath(route);
    if (window.location.pathname !== nextPath && route !== "not_found") {
      window.history.pushState({}, "", nextPath);
    }
    setAttemptedPath(nextPath);
    setActiveRoute(route);
  }, []);

  useEffect(() => {
    const onPopState = () => {
      setAttemptedPath(window.location.pathname);
      setActiveRoute(resolveRoute(window.location.pathname));
    };
    window.addEventListener("popstate", onPopState);
    return () => window.removeEventListener("popstate", onPopState);
  }, []);

  useEffect(() => {
    updateDocumentMeta(activeRoute);
    if (activeRoute === "not_found") {
      trackAnalyticsEvent("not_found_hit", attemptedPath);
    } else {
      trackAnalyticsEvent("page_view", routeToPath(activeRoute));
    }
  }, [activeRoute, attemptedPath, consentChoice]);

  const refreshSummary = useCallback(async () => {
    try {
      await apiClient.healthCheck();
      const data = await apiClient.getDashboardSummary();
      setSummary(data);
      setApiOnline(true);
      setErrorMsg(null);
    } catch (err) {
      setApiOnline(false);
      setErrorMsg(
        err instanceof Error ? err.message : "Backend API unreachable."
      );
    }
  }, []);

  useEffect(() => {
    void refreshSummary();
  }, [refreshSummary]);

  useEffect(() => {
    const onKeyDown = (e: KeyboardEvent) => {
      if ((e.metaKey || e.ctrlKey) && e.key.toLowerCase() === "k") {
        e.preventDefault();
        setPaletteOpen((prev) => !prev);
      }
    };
    window.addEventListener("keydown", onKeyDown);
    return () => window.removeEventListener("keydown", onKeyDown);
  }, []);

  async function handleSeedDemo() {
    setSeeding(true);
    setToastMsg(null);
    try {
      const res = await apiClient.resetDemoSeed();
      await refreshSummary();
      trackAnalyticsEvent("demo_seeded", routeToPath(activeRoute), {
        seeded_count: res.seeded_count,
      });
      setToastMsg(
        `Reset & seeded ${res.seeded_count} clean demo orders (${res.high_risk_count} High, ${res.medium_risk_count} Medium).`
      );
    } catch (err) {
      setErrorMsg(
        err instanceof Error ? err.message : "Failed to reset demo orders."
      );
    } finally {
      setSeeding(false);
    }
  }

  function handleConsent(choice: Exclude<ConsentChoice, null>) {
    setConsentChoice(choice);
    setConsentState(choice);
    setConsentBannerOpen(false);
  }

  const isStaticPublicRoute =
    activeRoute === "privacy" ||
    activeRoute === "terms" ||
    activeRoute === "not_found";

  return (
    <MotionConfig reducedMotion="user">
      <AppShell
        activePage={activeRoute}
        onNavigate={navigateTo}
        viewMode={viewMode}
        onViewModeChange={setViewMode}
        apiOnline={apiOnline}
        seeding={seeding}
        onSeedDemo={handleSeedDemo}
        onOpenCommand={() => setPaletteOpen(true)}
        onOpenConsent={() => setConsentBannerOpen(true)}
      >
        {toastMsg && (
          <div
            role="status"
            className="mb-4 flex items-center justify-between gap-3 rounded-[10px] border border-[var(--signal-low-border)] bg-[var(--signal-low-bg)] px-4 py-2.5 text-xs font-medium text-[var(--signal-low)]"
          >
            <span className="flex items-center gap-2">
              <CheckCircle2 className="h-4 w-4 shrink-0" aria-hidden="true" />
              {toastMsg}
            </span>
            <button
              type="button"
              onClick={() => setToastMsg(null)}
              aria-label="Dismiss notification"
              className="cursor-pointer rounded p-0.5 hover:opacity-75"
            >
              <X className="h-3.5 w-3.5" aria-hidden="true" />
            </button>
          </div>
        )}

        <Suspense fallback={<RouteSkeleton />}>
          {isStaticPublicRoute ? (
            <>
              {activeRoute === "privacy" && (
                <PrivacyPolicyPage
                  onNavigate={navigateTo}
                  onOpenConsent={() => setConsentBannerOpen(true)}
                />
              )}
              {activeRoute === "terms" && <TermsPage onNavigate={navigateTo} />}
              {activeRoute === "not_found" && (
                <NotFoundPage
                  attemptedPath={attemptedPath}
                  onNavigate={navigateTo}
                />
              )}
            </>
          ) : !apiOnline && errorMsg ? (
            <OfflineBanner message={errorMsg} onRetry={() => void refreshSummary()} />
          ) : !summary ? (
            <RouteSkeleton />
          ) : (
            <>
              {activeRoute === "command" && (
                <CommandCenterPage
                  summary={summary}
                  viewMode={viewMode}
                  seeding={seeding}
                  onSeedDemo={handleSeedDemo}
                  onNavigate={navigateTo}
                />
              )}
              {activeRoute === "triage" && (
                <LiveTriagePage
                  modelCard={summary.model_card}
                  viewMode={viewMode}
                  totalActionedCount={summary.actioned_count}
                  onDatabaseChanged={() => void refreshSummary()}
                />
              )}
              {activeRoute === "scorecards" && <ScorecardsPage />}
              {activeRoute === "simulator" && (
                <PolicySimulatorPage modelCard={summary.model_card} />
              )}
            </>
          )}
        </Suspense>
      </AppShell>

      <CommandPalette
        open={paletteOpen}
        onClose={() => setPaletteOpen(false)}
        onNavigate={navigateTo}
        onSeedDemo={handleSeedDemo}
      />

      <CookieConsentBanner
        visible={consentChoice === null || consentBannerOpen}
        onAccept={() => handleConsent("accepted")}
        onEssentialOnly={() => handleConsent("essential")}
        onNavigate={navigateTo}
      />
    </MotionConfig>
  );
}

export default App;
