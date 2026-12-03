import { motion } from "framer-motion";
import { formatInr } from "../../lib/formatters";
import type { CorridorScorecardRow } from "../../types/api";

interface CorridorTrajectoryMapProps {
  corridors: CorridorScorecardRow[];
  activeCorridor: string | null;
  onSelectCorridor: (corridor: string | null) => void;
}

const STATE_COORDS: Record<string, [number, number]> = {
  AM: [120, 62],
  PA: [220, 66],
  MA: [285, 76],
  CE: [345, 78],
  RN: [372, 92],
  PB: [378, 108],
  PE: [365, 122],
  AL: [366, 138],
  SE: [358, 150],
  BA: [315, 155],
  GO: [232, 165],
  DF: [248, 156],
  MT: [165, 145],
  MS: [175, 198],
  MG: [288, 198],
  ES: [326, 204],
  RJ: [305, 228],
  SP: [252, 232],
  PR: [222, 255],
  SC: [230, 278],
  RS: [204, 304],
};

function parseRoute(corridor: string): [string, string] {
  const parts = corridor.split("->").map((s) => s.trim().toUpperCase());
  return [parts[0] ?? "SP", parts[1] ?? "RJ"];
}

export function CorridorTrajectoryMap({
  corridors,
  activeCorridor,
  onSelectCorridor,
}: CorridorTrajectoryMapProps) {
  const visible = corridors.slice(0, 12);

  return (
    <div className="relative flex flex-col gap-3">
      <svg
        viewBox="0 0 440 330"
        className="w-full rounded-[12px] border border-[var(--border-hairline)] bg-[var(--surface-elevated)]"
        role="img"
        aria-label="Schematic state-to-state bottleneck freight corridors"
      >
        <defs>
          <pattern
            id="map-grid"
            width="20"
            height="20"
            patternUnits="userSpaceOnUse"
          >
            <path
              d="M 20 0 L 0 0 0 20"
              fill="none"
              stroke="var(--border-hairline)"
              strokeWidth="0.6"
            />
          </pattern>
        </defs>
        <rect width="440" height="330" fill="url(#map-grid)" />

        {/* Schematic state anchor dots */}
        {Object.entries(STATE_COORDS).map(([code, [x, y]]) => (
          <g key={code}>
            <circle cx={x} cy={y} r="3" fill="var(--border-strong)" />
            <text
              x={x + 5}
              y={y + 3}
              fontSize="9"
              fontFamily="var(--font-mono)"
              fill="var(--ink-muted)"
            >
              {code}
            </text>
          </g>
        ))}

        {/* Curved freight route trajectories */}
        {visible.map((row, idx) => {
          const [orig, dest] = parseRoute(row.corridor);
          const p1 = STATE_COORDS[orig] ?? [252, 232];
          const p2 = STATE_COORDS[dest] ?? [305, 228];
          const mx = (p1[0] + p2[0]) / 2 + (idx % 2 === 0 ? -24 : 24);
          const my = Math.min(p1[1], p2[1]) - 22 - (idx % 4) * 6;
          const pathD = `M ${p1[0]} ${p1[1]} Q ${mx} ${my} ${p2[0]} ${p2[1]}`;

          const isSelected = activeCorridor === row.corridor;
          const isSevere = row.late_rate >= 0.14;
          const strokeColor = isSevere
            ? "var(--signal-high)"
            : "var(--signal-medium)";

          return (
            <g
              key={row.corridor}
              className="cursor-pointer"
              onMouseEnter={() => onSelectCorridor(row.corridor)}
              onMouseLeave={() => onSelectCorridor(null)}
              onClick={() =>
                onSelectCorridor(isSelected ? null : row.corridor)
              }
            >
              <motion.path
                d={pathD}
                fill="none"
                stroke={strokeColor}
                strokeWidth={isSelected ? 3.5 : 2}
                strokeDasharray="5 4"
                opacity={
                  activeCorridor === null || isSelected ? 0.92 : 0.22
                }
                animate={{ strokeDashoffset: [0, -18] }}
                transition={{
                  repeat: Infinity,
                  duration: isSevere ? 1.4 : 2.1,
                  ease: "linear",
                }}
              />
              <circle
                cx={p2[0]}
                cy={p2[1]}
                r={isSelected ? 6 : 4}
                fill={strokeColor}
                opacity={activeCorridor === null || isSelected ? 1 : 0.3}
              />
            </g>
          );
        })}
      </svg>

      {/* Active route readout */}
      <div className="flex flex-wrap items-center justify-between gap-2 rounded-[10px] border border-[var(--border-hairline)] bg-[var(--surface-card)] px-3 py-2 text-xs">
        {activeCorridor ? (
          (() => {
            const match = visible.find((c) => c.corridor === activeCorridor);
            if (!match) return null;
            return (
              <>
                <span className="font-mono-telemetry font-semibold text-[var(--ink-primary)]">
                  Lane: {match.corridor}
                </span>
                <span className="font-mono-telemetry text-[var(--signal-high)] font-semibold">
                  {(match.late_rate * 100).toFixed(1)}% late ·{" "}
                  {match.late_orders}/{match.orders} orders · Est. Loss{" "}
                  {formatInr(match.estimated_loss_inr)}
                </span>
              </>
            );
          })()
        ) : (
          <span className="text-[var(--ink-muted)]">
            Hover or click any corridor arc above to inspect lane delay rate &amp; INR exposure.
          </span>
        )}
      </div>
    </div>
  );
}
