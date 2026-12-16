import { formatNumber } from "@/lib/format";
import type { Count } from "@/lib/types";

/** Horizontal bars, one row per key. Plain HTML so it reads well on any screen. */
export function BarChart({ data, label }: { data: Count[]; label: string }) {
  if (data.length === 0) return <p className="empty">Nothing to show.</p>;
  const max = Math.max(...data.map((d) => d.count), 1);
  return (
    <ul className="bars" aria-label={label}>
      {data.map((d) => (
        <li key={d.key}>
          <span className="bar-key">{d.key}</span>
          <span className="bar-track">
            <span className="bar-fill" style={{ width: `${(100 * d.count) / max}%` }} />
          </span>
          <span className="bar-value">{formatNumber(d.count)}</span>
        </li>
      ))}
    </ul>
  );
}
