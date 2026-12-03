import { Shield } from "lucide-react";
import { TactileButton } from "../primitives/TactileButton";
import type { AppRoute } from "../../lib/router";

interface CookieConsentBannerProps {
  visible: boolean;
  onAccept: () => void;
  onEssentialOnly: () => void;
  onNavigate: (route: AppRoute) => void;
}

export function CookieConsentBanner({
  visible,
  onAccept,
  onEssentialOnly,
  onNavigate,
}: CookieConsentBannerProps) {
  if (!visible) return null;

  return (
    <section
      role="region"
      aria-label="Cookie and analytics preferences"
      className="fixed bottom-4 left-4 right-4 z-50 mx-auto max-w-3xl rounded-[14px] border border-[var(--border-strong)] bg-[var(--surface-card)] p-4 shadow-[var(--shadow-lift)]"
    >
      <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
        <div className="flex items-start gap-2.5 text-xs leading-relaxed text-[var(--ink-secondary)]">
          <Shield
            className="mt-0.5 h-4 w-4 shrink-0 text-[var(--signal-info)]"
            aria-hidden="true"
          />
          <p>
            TriageFlow stores your display preference locally and optionally records anonymous
            session traffic and triage conversions. Review our{" "}
            <a
              href="/privacy"
              onClick={(e) => {
                e.preventDefault();
                onNavigate("privacy");
              }}
              className="font-semibold text-[var(--ink-primary)] underline underline-offset-2"
            >
              Privacy Policy
            </a>{" "}
            for details.
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2 shrink-0">
          <TactileButton variant="secondary" size="sm" onClick={onEssentialOnly}>
            Essential Only
          </TactileButton>
          <TactileButton size="sm" onClick={onAccept}>
            Accept Analytics
          </TactileButton>
        </div>
      </div>
    </section>
  );
}
