import { extent, linear, ticks } from "@/lib/scale";

export interface ScatterPoint {
  x: number;
  y: number;
  /** CSS class suffix used for the point colour, e.g. a location confidence. */
  tone: string;
  label: string;
  id?: string;
}

interface Props {
  points: ScatterPoint[];
  label: string;
  xLabel: string;
  yLabel: string;
  width?: number;
  height?: number;
  /** Keep one unit of x the same length as one unit of y (for maps). */
  equalAspect?: boolean;
  /** Horizontal reference line, e.g. the threshold. */
  referenceY?: number;
  formatTick?: (value: number) => string;
  empty?: string;
}

/** A dependency-free SVG scatter plot. Used for the GPS route map and score along the route. */
export function ScatterPlot({
  points,
  label,
  xLabel,
  yLabel,
  width = 760,
  height = 300,
  equalAspect = false,
  referenceY,
  formatTick = (v) => String(v),
  empty = "Nothing to plot.",
}: Props) {
  if (points.length === 0) return <p className="empty">{empty}</p>;
  const pad = { top: 14, right: 14, bottom: 36, left: 64 };
  let xs = extent(points.map((p) => p.x));
  let ys = extent([...points.map((p) => p.y), ...(referenceY === undefined ? [] : [referenceY])]);
  const plotW = width - pad.left - pad.right;
  const plotH = height - pad.top - pad.bottom;
  if (equalAspect) {
    // Grow the shorter span so the map is not stretched.
    const perPixel = Math.max((xs.max - xs.min) / plotW, (ys.max - ys.min) / plotH);
    const cx = (xs.min + xs.max) / 2;
    const cy = (ys.min + ys.max) / 2;
    xs = { min: cx - (perPixel * plotW) / 2, max: cx + (perPixel * plotW) / 2 };
    ys = { min: cy - (perPixel * plotH) / 2, max: cy + (perPixel * plotH) / 2 };
  }
  const x = linear(xs, [pad.left, width - pad.right]);
  const y = linear(ys, [height - pad.bottom, pad.top]);
  return (
    <svg className="chart" viewBox={`0 0 ${width} ${height}`} role="img" aria-label={label}>
      {ticks(ys, 4).map((t) => (
        <g key={`y${t}`}>
          <line className="chart-grid" x1={pad.left} x2={width - pad.right} y1={y(t)} y2={y(t)} />
          <text className="chart-tick" x={pad.left - 6} y={y(t) + 4} textAnchor="end">
            {formatTick(t)}
          </text>
        </g>
      ))}
      {ticks(xs, 5).map((t) => (
        <text key={`x${t}`} className="chart-tick" x={x(t)} y={height - 20} textAnchor="middle">
          {formatTick(t)}
        </text>
      ))}
      <text className="chart-tick" x={(pad.left + width - pad.right) / 2} y={height - 4} textAnchor="middle">
        {xLabel}
      </text>
      <text
        className="chart-tick"
        x={12}
        y={(pad.top + height - pad.bottom) / 2}
        textAnchor="middle"
        transform={`rotate(-90 12 ${(pad.top + height - pad.bottom) / 2})`}
      >
        {yLabel}
      </text>
      {referenceY !== undefined && (
        <line
          data-testid="reference"
          className="chart-reference"
          x1={pad.left}
          x2={width - pad.right}
          y1={y(referenceY)}
          y2={y(referenceY)}
        />
      )}
      {points.map((p, i) => (
        <circle
          key={p.id ?? i}
          data-testid="point"
          className={`chart-point tone-${p.tone}`}
          cx={x(p.x)}
          cy={y(p.y)}
          r={5}
        >
          <title>{p.label}</title>
        </circle>
      ))}
    </svg>
  );
}
