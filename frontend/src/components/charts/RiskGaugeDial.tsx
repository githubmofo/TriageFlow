import { motion } from "framer-motion";

interface RiskGaugeDialProps {
  score: number; // 0..1 calibrated probability
  mediumThreshold?: number;
  highThreshold?: number;
}

export function RiskGaugeDial({
  score,
  mediumThreshold = 0.063,
  highThreshold = 0.127,
}: RiskGaugeDialProps) {
  const clamped = Math.max(0, Math.min(1, score));
  const needleAngleDeg = -90 + clamped * 180;

  // Polar helper on semi-circle centered at (110, 104), radius 82
  const toXY = (pct: number, r = 82) => {
    const rad = Math.PI - pct * Math.PI;
    return {
      x: 110 + r * Math.cos(rad),
      y: 104 - r * Math.sin(rad),
    };
  };

  const arcSegment = (fromPct: number, toPct: number) => {
    const p1 = toXY(fromPct);
    const p2 = toXY(toPct);
    return `M ${p1.x.toFixed(1)} ${p1.y.toFixed(1)} A 82 82 0 0 1 ${p2.x.toFixed(1)} ${p2.y.toFixed(1)}`;
  };

  const medStop = Math.min(0.45, Math.max(0.08, mediumThreshold));
  const highStop = Math.min(0.8, Math.max(medStop + 0.08, highThreshold));
  const tierColor =
    clamped >= highThreshold
      ? "var(--signal-high)"
      : clamped >= mediumThreshold
        ? "var(--signal-medium)"
        : "var(--signal-low)";

  return (
    <figure className="flex flex-col items-center">
      <svg
        viewBox="0 0 220 124"
        className="w-full max-w-[240px]"
        role="img"
        aria-label={`Calibrated late risk gauge ${(clamped * 100).toFixed(1)} percent`}
      >
        {/* Subtle background track */}
        <path
          d={arcSegment(0, 1)}
          fill="none"
          stroke="var(--surface-elevated)"
          strokeWidth="12"
          strokeLinecap="round"
        />
        {/* LOW band */}
        <path
          d={arcSegment(0, medStop)}
          fill="none"
          stroke="var(--signal-low)"
          strokeWidth="12"
          strokeLinecap="round"
          opacity="0.85"
        />
        {/* MEDIUM band */}
        <path
          d={arcSegment(medStop, highStop)}
          fill="none"
          stroke="var(--signal-medium)"
          strokeWidth="12"
          opacity="0.9"
        />
        {/* HIGH band */}
        <path
          d={arcSegment(highStop, 1)}
          fill="none"
          stroke="var(--signal-high)"
          strokeWidth="12"
          strokeLinecap="round"
          opacity="0.9"
        />

        {/* Animated Needle */}
        <motion.g
          initial={{ rotate: -90 }}
          animate={{ rotate: needleAngleDeg }}
          transition={{ type: "spring", stiffness: 200, damping: 24, mass: 0.9 }}
          style={{ originX: "110px", originY: "104px" }}
        >
          <line
            x1="110"
            y1="104"
            x2="110"
            y2="34"
            stroke="var(--ink-primary)"
            strokeWidth="3"
            strokeLinecap="round"
          />
          <circle cx="110" cy="104" r="6" fill="var(--ink-primary)" />
          <circle cx="110" cy="104" r="2.5" fill={tierColor} />
        </motion.g>

        <text
          x="18"
          y="119"
          fontSize="10"
          fill="var(--ink-muted)"
          fontFamily="var(--font-mono)"
        >
          0%
        </text>
        <text
          x="184"
          y="119"
          fontSize="10"
          fill="var(--ink-muted)"
          fontFamily="var(--font-mono)"
        >
          100%
        </text>
      </svg>

      <figcaption className="-mt-2 text-center">
        <span
          className="font-mono-telemetry text-2xl font-bold"
          style={{ color: tierColor }}
        >
          {(clamped * 100).toFixed(1)}%
        </span>
        <span className="ml-2 text-xs text-[var(--ink-muted)]">
          Calibrated P(Late)
        </span>
      </figcaption>
    </figure>
  );
}
