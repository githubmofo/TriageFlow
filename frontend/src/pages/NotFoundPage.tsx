import { Compass, Home, ListChecks } from "lucide-react";
import { TactileButton } from "../components/primitives/TactileButton";
import { WaybillCard } from "../components/primitives/WaybillCard";
import type { AppRoute } from "../lib/router";

interface NotFoundPageProps {
  attemptedPath: string;
  onNavigate: (route: AppRoute) => void;
}

export function NotFoundPage({ attemptedPath, onNavigate }: NotFoundPageProps) {
  return (
    <div className="mx-auto flex max-w-2xl flex-col gap-6 py-8">
      <WaybillCard accentTone="high" eyebrow="HTTP 404" title="Route Not Found">
        <div className="flex flex-col gap-4">
          <div className="flex items-center gap-3 text-[var(--ink-secondary)]">
            <Compass className="h-6 w-6 text-[var(--signal-high)] shrink-0" aria-hidden="true" />
            <p className="text-sm leading-relaxed">
              The path{" "}
              <code className="font-mono-telemetry rounded bg-[var(--surface-elevated)] px-1.5 py-0.5 text-xs text-[var(--ink-primary)]">
                {attemptedPath}
              </code>{" "}
              does not match an active TriageFlow dispatch workspace.
            </p>
          </div>

          <div className="flex flex-wrap gap-3 pt-1">
            <TactileButton onClick={() => onNavigate("command")}>
              <Home className="h-4 w-4" aria-hidden="true" />
              Go to Command Center
            </TactileButton>
            <TactileButton variant="secondary" onClick={() => onNavigate("triage")}>
              <ListChecks className="h-4 w-4" aria-hidden="true" />
              Open Live Order Triage
            </TactileButton>
          </div>
        </div>
      </WaybillCard>
    </div>
  );
}
