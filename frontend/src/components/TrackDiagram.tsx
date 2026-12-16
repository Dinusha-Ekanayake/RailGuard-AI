import { linear } from "@/lib/scale";
import type { LineGeometry, SnapshotState } from "@/lib/types";

const ASPECT_CLASS: Record<string, string> = {
  proceed: "aspect-proceed",
  caution: "aspect-caution",
  stop: "aspect-stop",
};

/** Schematic of the simulated line: blocks, occupied blocks, signals and trains. */
export function TrackDiagram({
  line,
  state,
  width = 900,
}: {
  line: LineGeometry;
  state: SnapshotState;
  width?: number;
}) {
  const pad = 20;
  const height = 150;
  const x = linear({ min: 0, max: line.length_m }, [pad, width - pad]);
  const occupied = new Set(state.occupied_sections);
  const trackY = 75;
  return (
    <svg
      className="diagram"
      viewBox={`0 0 ${width} ${height}`}
      role="img"
      aria-label={`Simulated line at t = ${state.t_s} s`}
    >
      {line.sections.map((s) => (
        <g key={s.section_id}>
          <rect
            data-testid={`section-${s.section_id}`}
            className={occupied.has(s.section_id) ? "block block-occupied" : "block"}
            x={x(s.start_m)}
            y={trackY - 6}
            width={Math.max(x(s.end_m) - x(s.start_m) - 1, 1)}
            height={12}
          >
            <title>
              {s.section_id}: {s.start_m}–{s.end_m} m, permitted {s.permitted_speed_mps} m/s
            </title>
          </rect>
        </g>
      ))}
      {line.signals.map((sig) => {
        const aspect = state.aspects[sig.signal_id] ?? "proceed";
        const y = sig.direction === "up" ? trackY - 22 : trackY + 22;
        return (
          <circle
            key={sig.signal_id}
            data-testid={`signal-${sig.signal_id}`}
            className={`signal ${ASPECT_CLASS[aspect] ?? ""}`}
            cx={x(sig.position_m)}
            cy={y}
            r={4}
          >
            <title>
              {sig.signal_id} ({sig.direction}): {aspect}
            </title>
          </circle>
        );
      })}
      {state.trains.map((t, i) => {
        const head = t.position_m ?? t.true_position_m;
        if (head === null) return null;
        const tail = head - (t.direction === "up" ? 1 : -1) * t.train_length_m;
        const left = x(Math.min(head, tail));
        const right = x(Math.max(head, tail));
        const y = t.direction === "up" ? trackY - 48 : trackY + 32;
        const stale = t.position_m === null || t.reported_at_s < state.t_s;
        return (
          <g key={t.train_id} data-testid={`train-${t.train_id}`}>
            <rect
              className={`train train-${i % 4} ${stale ? "train-uncertain" : ""}`}
              x={left}
              y={y}
              width={Math.max(right - left, 4)}
              height={14}
              rx={3}
            />
            <text className="train-label" x={(left + right) / 2} y={y - 3} textAnchor="middle">
              {t.train_id} {t.direction === "up" ? "→" : "←"}{" "}
              {t.speed_mps === null ? "speed unknown" : `${t.speed_mps.toFixed(1)} m/s`}
            </text>
          </g>
        );
      })}
      <text className="chart-tick" x={pad} y={height - 4}>
        0 m
      </text>
      <text className="chart-tick" x={width - pad} y={height - 4} textAnchor="end">
        {line.length_m.toLocaleString("en-US")} m
      </text>
    </svg>
  );
}
