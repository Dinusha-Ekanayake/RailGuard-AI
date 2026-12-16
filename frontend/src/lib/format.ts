export function formatNumber(value: number | null | undefined, digits = 0): string {
  if (value === null || value === undefined || Number.isNaN(value)) return "n/a";
  return value.toLocaleString("en-US", {
    minimumFractionDigits: digits,
    maximumFractionDigits: digits,
  });
}

export function formatDateTime(value: string | null | undefined): string {
  if (!value) return "n/a";
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return value;
  return date.toISOString().replace("T", " ").slice(0, 16);
}

export function formatUsd(value: number): string {
  if (Math.abs(value) >= 1e9) return `$${(value / 1e9).toFixed(2)}B`;
  if (Math.abs(value) >= 1e6) return `$${(value / 1e6).toFixed(1)}M`;
  if (Math.abs(value) >= 1e3) return `$${(value / 1e3).toFixed(0)}k`;
  return `$${value.toFixed(0)}`;
}

/** Score as a multiple of its threshold, e.g. "2.4x threshold". */
export function scoreRatio(score: number, threshold: number): string {
  if (!threshold) return formatNumber(score, 2);
  return `${(score / threshold).toFixed(1)}x threshold`;
}

export function titleCase(value: string): string {
  return value.replace(/_/g, " ").replace(/\b\w/g, (c) => c.toUpperCase());
}

export const SOURCE_LABELS: Record<string, string> = {
  equipment_anomaly: "Equipment anomaly",
  track_anomaly: "Track anomaly",
  safety_rule: "Simulated rule conflict",
};

export const SEVERITY_ORDER = ["critical", "high", "medium", "low"];
