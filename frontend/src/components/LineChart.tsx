import { downsample, extent, linear, ticks } from "@/lib/scale";

export interface Band {
  start: number;
  end: number;
  label?: string;
}

interface Props {
  points: { x: number; y: number }[];
  bands?: Band[];
  width?: number;
  height?: number;
  yLabel?: string;
  formatX?: (x: number) => string;
  maxPoints?: number;
}

/** A dependency-free SVG line chart with optional shaded bands (anomaly episodes). */
export function LineChart({
  points,
  bands = [],
  width = 760,
  height = 240,
  yLabel,
  formatX = (x) => new Date(x).toISOString().slice(0, 10),
  maxPoints = 1500,
}: Props) {
  if (points.length === 0) return <p className="empty">No readings to plot.</p>;
  const pad = { top: 12, right: 12, bottom: 28, left: 56 };
  const shown = downsample(points, maxPoints);
  const xs = extent(shown.map((p) => p.x));
  const ys = extent(shown.map((p) => p.y));
  const x = linear(xs, [pad.left, width - pad.right]);
  const y = linear(ys, [height - pad.bottom, pad.top]);
  const path = shown
    .map((p, i) => `${i === 0 ? "M" : "L"}${x(p.x).toFixed(1)},${y(p.y).toFixed(1)}`)
    .join("");
  const xTicks = [xs.min, xs.min + (xs.max - xs.min) / 2, xs.max];
  return (
    <svg
      className="chart"
      viewBox={`0 0 ${width} ${height}`}
      role="img"
      aria-label={yLabel ? `${yLabel} over time` : "series over time"}
    >
      {bands.map((band, i) => {
        const left = Math.max(x(band.start), pad.left);
        const right = Math.min(x(band.end), width - pad.right);
        return (
          <rect
            key={i}
            data-testid="band"
            className="chart-band"
            x={left}
            y={pad.top}
            width={Math.max(right - left, 2)}
            height={height - pad.top - pad.bottom}
          >
            {band.label && <title>{band.label}</title>}
          </rect>
        );
      })}
      {ticks(ys, 4).map((t) => (
        <g key={t}>
          <line className="chart-grid" x1={pad.left} x2={width - pad.right} y1={y(t)} y2={y(t)} />
          <text className="chart-tick" x={pad.left - 6} y={y(t) + 4} textAnchor="end">
            {t}
          </text>
        </g>
      ))}
      {xTicks.map((t, i) => (
        <text
          key={i}
          className="chart-tick"
          x={x(t)}
          y={height - 8}
          textAnchor={i === 0 ? "start" : i === 2 ? "end" : "middle"}
        >
          {formatX(t)}
        </text>
      ))}
      <path className="chart-line" d={path} />
      {yLabel && (
        <text className="chart-tick" x={pad.left} y={pad.top - 2}>
          {yLabel}
        </text>
      )}
    </svg>
  );
}
