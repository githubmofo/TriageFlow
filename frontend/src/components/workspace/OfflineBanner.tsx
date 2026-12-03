import { AlertTriangle, RefreshCw } from "lucide-react";
import { TactileButton } from "../primitives/TactileButton";

interface OfflineBannerProps {
  message: string;
  onRetry: () => void;
}

export function OfflineBanner({ message, onRetry }: OfflineBannerProps) {
  return (
    <section
      role="alert"
      className="waybill-surface border-[var(--signal-high-border)] bg-[var(--signal-high-bg)] p-6"
    >
      <div className="flex flex-col gap-4 sm:flex-row sm:items-center sm:justify-between">
        <div className="flex items-start gap-3">
          <AlertTriangle
            className="mt-0.5 h-5 w-5 shrink-0 text-[var(--signal-high)]"
            aria-hidden="true"
          />
          <div>
            <h2 className="text-base font-semibold text-[var(--ink-primary)]">
              FastAPI Scoring Service Unreachable
            </h2>
            <p className="mt-1 max-w-[65ch] text-sm text-[var(--ink-secondary)]">
              {message}
            </p>
            <p className="mt-2 font-mono-telemetry text-xs text-[var(--ink-primary)]">
              uvicorn api.main:app --reload --port 8000
            </p>
          </div>
        </div>
        <TactileButton variant="secondary" onClick={onRetry}>
          <RefreshCw className="h-4 w-4" aria-hidden="true" />
          Retry Connection
        </TactileButton>
      </div>
    </section>
  );
}
