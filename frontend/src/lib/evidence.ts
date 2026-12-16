import { formatDateTime, formatNumber, scoreRatio } from "./format";
import type { Alert } from "./types";

export interface Evidence {
  /** Dashboard page that shows the record behind the alert. */
  href: string;
  /** One line on what raised the alert. */
  summary: string;
}

const num = (v: unknown): number | undefined => (typeof v === "number" && Number.isFinite(v) ? v : undefined);
const str = (v: unknown): string | undefined => (typeof v === "string" && v !== "" ? v : undefined);

/** Where an alert came from, so it can be traced to its source record. */
export function evidenceFor(alert: Alert): Evidence | undefined {
  const d = alert.detail;
  const score = num(d.score);
  const threshold = num(d.threshold);
  const against = score !== undefined && threshold !== undefined ? scoreRatio(score, threshold) : undefined;

  if (alert.source_type === "equipment_anomaly") {
    const id = num(d.equipment_id);
    if (id === undefined) return undefined;
    const start = str(d.window_start);
    const end = str(d.window_end);
    const span = start && end ? `${formatDateTime(start)} to ${formatDateTime(end)}` : "anomaly episode";
    return { href: `/equipment/${id}`, summary: [span, against].filter(Boolean).join(", ") };
  }
  if (alert.source_type === "track_anomaly") {
    const id = num(d.track_anomaly_id);
    if (id === undefined) return undefined;
    return { href: `/track#anomaly-${id}`, summary: [against, "unlabelled data"].filter(Boolean).join(", ") };
  }
  if (alert.source_type === "safety_rule") {
    const run = num(d.run_id);
    const scenario = str(d.scenario_id);
    if (run === undefined || !scenario) return undefined;
    const t = num(d.detected_at_s);
    const query = new URLSearchParams({ scenario, run: String(run) });
    if (t !== undefined) query.set("t", String(t));
    const message = str(d.message);
    return {
      href: `/simulator?${query.toString()}`,
      summary: [message, t !== undefined ? `at t = ${formatNumber(t, 0)} s in run ${run}` : `run ${run}`]
        .filter(Boolean)
        .join(", "),
    };
  }
  return undefined;
}

/** Read `?key=value` from the address bar on the client (no Suspense boundary needed). */
export function queryParam(key: string): string | undefined {
  if (typeof window === "undefined") return undefined;
  return new URLSearchParams(window.location.search).get(key) ?? undefined;
}
