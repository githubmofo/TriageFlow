export function formatInr(amount: number): string {
  const safe = Number.isFinite(amount) ? amount : 0;
  const sign = safe < 0 ? "-" : "";
  const digits = String(Math.round(Math.abs(safe)));
  if (digits.length <= 3) {
    return `${sign}₹${digits}`;
  }
  const lastThree = digits.slice(-3);
  let leading = digits.slice(0, -3);
  const groups: string[] = [];
  while (leading.length > 2) {
    groups.push(leading.slice(-2));
    leading = leading.slice(0, -2);
  }
  if (leading) {
    groups.push(leading);
  }
  return `${sign}₹${groups.reverse().join(",")},${lastThree}`;
}

export function formatPct(ratio: number, digits = 1): string {
  const safe = Number.isFinite(ratio) ? ratio : 0;
  return `${(safe * 100).toFixed(digits)}%`;
}

export function shortId(id: string, head = 10): string {
  if (id.length <= head) return id;
  return `${id.slice(0, head)}…`;
}
