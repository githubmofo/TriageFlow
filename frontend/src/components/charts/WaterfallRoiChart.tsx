import { motion } from "framer-motion";
import { formatInr } from "../../lib/formatters";

interface WaterfallRoiChartProps {
  grossLossAvoidedInr: number;
  addedFreightSpendInr: number;
  netSavingsInr: number;
}

export function WaterfallRoiChart({
  grossLossAvoidedInr,
  addedFreightSpendInr,
  netSavingsInr,
}: WaterfallRoiChartProps) {
  const maxMag = Math.max(
    grossLossAvoidedInr,
    addedFreightSpendInr,
    Math.abs(netSavingsInr),
    100
  );

  // Scale helper inside y=[28..185] where baseline yZero=185 (or centered if negative)
  const plotTop = 28;
  const plotHeight = 148;
  const scaleH = (val: number) =>
    Math.max(4, (Math.abs(val) / maxMag) * plotHeight);

  const grossH = scaleH(grossLossAvoidedInr);
  const spendH = scaleH(addedFreightSpendInr);
  const netH = scaleH(netSavingsInr);
  const yBaseline = 186;

  // Bar 1: Gross Avoided (0 -> +gross)
  const b1Y = yBaseline - grossH;
  // Bar 2: Freight Spend deducted from top of Bar 1 downward
  const b2Y = b1Y;
  // Bar 3: Net ROI anchored at yBaseline
  const b3Y = netSavingsInr >= 0 ? yBaseline - netH : yBaseline;

  return (
    <figure className="w-full">
      <svg
        viewBox="0 0 540 245"
        className="w-full"
        role="img"
        aria-label="Courier policy INR waterfall chart"
      >
        <line
          x1="36"
          y1={yBaseline}
          x2="508"
          y2={yBaseline}
          stroke="var(--border-strong)"
          strokeWidth="1.2"
        />

        {/* Bar 1: Gross Loss Avoided */}
        <motion.rect
          x="74"
          width="96"
          rx="6"
          initial={{ y: yBaseline, height: 0 }}
          animate={{ y: b1Y, height: grossH }}
          transition={{ type: "spring", stiffness: 220, damping: 24 }}
          fill="var(--signal-low)"
          opacity="0.92"
        />
        <text
          x="122"
          y={Math.max(plotTop - 6, b1Y - 8)}
          textAnchor="middle"
          fontSize="12"
          fontWeight="700"
          fontFamily="var(--font-mono)"
          fill="var(--signal-low)"
        >
          +{formatInr(grossLossAvoidedInr)}
        </text>
        <text
          x="122"
          y="224"
          textAnchor="middle"
          fontSize="11"
          fill="var(--ink-secondary)"
        >
          Gross Loss Avoided
        </text>

        {/* Connector line from Bar 1 top to Bar 2 top */}
        <line
          x1="170"
          y1={b1Y}
          x2="222"
          y2={b1Y}
          stroke="var(--border-strong)"
          strokeDasharray="3 3"
        />

        {/* Bar 2: Added Express Freight Spend */}
        <motion.rect
          x="222"
          width="96"
          rx="6"
          initial={{ y: b2Y, height: 0 }}
          animate={{ y: b2Y, height: spendH }}
          transition={{ type: "spring", stiffness: 220, damping: 24, delay: 0.06 }}
          fill="var(--signal-high)"
          opacity="0.88"
        />
        <text
          x="270"
          y={Math.max(plotTop - 6, b2Y - 8)}
          textAnchor="middle"
          fontSize="12"
          fontWeight="700"
          fontFamily="var(--font-mono)"
          fill="var(--signal-high)"
        >
          -{formatInr(addedFreightSpendInr)}
        </text>
        <text
          x="270"
          y="224"
          textAnchor="middle"
          fontSize="11"
          fill="var(--ink-secondary)"
        >
          Express Freight Cost
        </text>

        {/* Bar 3: Net Financial Impact */}
        <motion.rect
          x="370"
          width="96"
          rx="6"
          initial={{ y: yBaseline, height: 0 }}
          animate={{
            y: netSavingsInr >= 0 ? b3Y : yBaseline - Math.min(netH, 36),
            height: Math.min(netH, plotHeight),
          }}
          transition={{ type: "spring", stiffness: 220, damping: 24, delay: 0.12 }}
          fill={netSavingsInr >= 0 ? "var(--signal-info)" : "var(--signal-high)"}
        />
        <text
          x="418"
          y={
            netSavingsInr >= 0
              ? Math.max(plotTop - 6, b3Y - 8)
              : yBaseline - Math.min(netH, 36) - 8
          }
          textAnchor="middle"
          fontSize="12"
          fontWeight="700"
          fontFamily="var(--font-mono)"
          fill={netSavingsInr >= 0 ? "var(--signal-info)" : "var(--signal-high)"}
        >
          {formatInr(netSavingsInr)}
        </text>
        <text
          x="418"
          y="224"
          textAnchor="middle"
          fontSize="11"
          fontWeight="600"
          fill="var(--ink-primary)"
        >
          Net INR Savings
        </text>
      </svg>
    </figure>
  );
}
