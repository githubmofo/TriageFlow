import { ShieldCheck } from "lucide-react";
import { TactileButton } from "../components/primitives/TactileButton";
import { WaybillCard } from "../components/primitives/WaybillCard";
import type { AppRoute } from "../lib/router";

interface PrivacyPolicyPageProps {
  onNavigate: (route: AppRoute) => void;
  onOpenConsent: () => void;
}

export function PrivacyPolicyPage({
  onNavigate,
  onOpenConsent,
}: PrivacyPolicyPageProps) {
  return (
    <div className="mx-auto flex max-w-3xl flex-col gap-6">
      <header>
        <p className="font-mono-telemetry text-[11px] font-semibold uppercase tracking-[0.1em] text-[var(--ink-muted)]">
          Legal &amp; Governance
        </p>
        <h1 className="mt-1 text-2xl sm:text-3xl font-bold text-[var(--ink-primary)]">
          Privacy Policy
        </h1>
        <p className="mt-1 text-sm text-[var(--ink-secondary)]">
          Effective December 3, 2026 · Applies to TriageFlow Cockpit and Scoring API.
        </p>
      </header>

      <WaybillCard accentTone="info" title="1. Data Processed for Pre-Dispatch Scoring">
        <div className="space-y-3 text-sm leading-relaxed text-[var(--ink-secondary)] max-w-[65ch]">
          <p>
            TriageFlow scores shipments strictly before warehouse dispatch using non-sensitive
            operational attributes: order IDs, timestamps, promised SLA dates, item counts, parcel
            weight and dimensions, product category, state codes, and generalized geolocation
            coordinates.
          </p>
          <p>
            Do not upload customer names, phone numbers, email addresses, or street addresses into
            CSV manifests or single-order scoring requests. Post-purchase review comments and
            delivery outcome fields are automatically rejected with HTTP 422.
          </p>
        </div>
      </WaybillCard>

      <WaybillCard title="2. Operational Logs, Storage & Consent Controls">
        <div className="space-y-3 text-sm leading-relaxed text-[var(--ink-secondary)] max-w-[65ch]">
          <p>
            Scored orders and operator intervention actions (such as Priority Packed or Courier
            Upgraded) are written to the configured local or managed database (`ops_logs.db` by
            default) for warehouse audit history.
          </p>
          <p>
            Optional Day-1 product analytics (`page_view`, `order_scored`, `action_logged`) remain
            disabled until you select <strong>Accept Analytics</strong> in the cookie preferences
            banner. Analytics records use an anonymous session token with zero raw IP addresses or
            personally identifiable information.
          </p>
          <div className="flex flex-wrap gap-3 pt-2">
            <TactileButton variant="secondary" size="sm" onClick={onOpenConsent}>
              <ShieldCheck className="h-4 w-4" aria-hidden="true" />
              Update Cookie &amp; Analytics Choice
            </TactileButton>
            <TactileButton variant="ghost" size="sm" onClick={() => onNavigate("command")}>
              Back to Command Center
            </TactileButton>
          </div>
        </div>
      </WaybillCard>
    </div>
  );
}
