import { Scale } from "lucide-react";
import { TactileButton } from "../components/primitives/TactileButton";
import { WaybillCard } from "../components/primitives/WaybillCard";
import type { AppRoute } from "../lib/router";

interface TermsPageProps {
  onNavigate: (route: AppRoute) => void;
}

export function TermsPage({ onNavigate }: TermsPageProps) {
  return (
    <div className="mx-auto flex max-w-3xl flex-col gap-6">
      <header>
        <p className="font-mono-telemetry text-[11px] font-semibold uppercase tracking-[0.1em] text-[var(--ink-muted)]">
          Legal &amp; Governance
        </p>
        <h1 className="mt-1 text-2xl sm:text-3xl font-bold text-[var(--ink-primary)]">
          Terms of Service
        </h1>
        <p className="mt-1 text-sm text-[var(--ink-secondary)]">
          Effective December 3, 2026 · Operational usage guidelines for TriageFlow.
        </p>
      </header>

      <WaybillCard accentTone="neutral" title="1. Decision-Support Scope & Human Oversight">
        <div className="space-y-3 text-sm leading-relaxed text-[var(--ink-secondary)] max-w-[65ch]">
          <p>
            TriageFlow provides calibrated delay risk estimates and INR unit-economics
            recommendations based on historical carrier performance. Warehouse supervisors retain
            full responsibility for courier upgrades, packing priority, and customer communications.
          </p>
          <p>
            Estimated ROI savings and delay probabilities reflect historical calibration windows
            and may shift if carrier transit rules or promised delivery SLAs change abruptly.
          </p>
        </div>
      </WaybillCard>

      <WaybillCard title="2. API Security & Acceptable Use">
        <div className="space-y-3 text-sm leading-relaxed text-[var(--ink-secondary)] max-w-[65ch]">
          <p>
            Automated abuse, scripted form flooding, or attempts to bypass API rate limits (HTTP
            429) or pre-dispatch validation guardrails (HTTP 422) are prohibited. Keep deployment
            secrets and webhook URLs strictly inside environment configuration files.
          </p>
          <div className="flex flex-wrap gap-3 pt-2">
            <TactileButton variant="secondary" size="sm" onClick={() => onNavigate("privacy")}>
              <Scale className="h-4 w-4" aria-hidden="true" />
              Read Privacy Policy
            </TactileButton>
            <TactileButton variant="ghost" size="sm" onClick={() => onNavigate("command")}>
              Return to Command Center
            </TactileButton>
          </div>
        </div>
      </WaybillCard>
    </div>
  );
}
