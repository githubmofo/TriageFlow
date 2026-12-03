import { animate } from "framer-motion";
import { useEffect, useRef, useState } from "react";
import { formatInr } from "../../lib/formatters";

interface RollingInrCounterProps {
  value: number;
  className?: string;
}

export function RollingInrCounter({
  value,
  className = "",
}: RollingInrCounterProps) {
  const prevValueRef = useRef(value);
  const [displayValue, setDisplayValue] = useState(value);

  useEffect(() => {
    const start = prevValueRef.current;
    const controls = animate(start, value, {
      duration: 0.45,
      ease: [0.22, 1, 0.36, 1],
      onUpdate: (latest) => setDisplayValue(latest),
      onComplete: () => {
        prevValueRef.current = value;
      },
    });
    return () => {
      controls.stop();
      prevValueRef.current = value;
    };
  }, [value]);

  return (
    <span className={`font-mono-telemetry ${className}`}>
      {formatInr(displayValue)}
    </span>
  );
}
