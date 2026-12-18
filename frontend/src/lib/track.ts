import type { ScatterPoint } from "@/components/ScatterPlot";

import { formatNumber, scoreRatio } from "./format";
import type { TrackAnomaly } from "./types";

const KM_PER_DEG_LAT = 110.57;
const KM_PER_DEG_LON_EQUATOR = 111.32;

/** GPS points as km east and north of the first located point (a local flat projection). */
export function routePoints(items: TrackAnomaly[]): ScatterPoint[] {
  const located = items.filter((a) => a.lat !== null && a.lon !== null);
  if (located.length === 0) return [];
  const lat0 = located[0]!.lat!;
  const lon0 = located[0]!.lon!;
  const cos = Math.cos((lat0 * Math.PI) / 180);
  return located.map((a) => ({
    id: String(a.id),
    x: (a.lon! - lon0) * KM_PER_DEG_LON_EQUATOR * cos,
    y: (a.lat! - lat0) * KM_PER_DEG_LAT,
    tone: a.location_confidence,
    label: `${a.lat!.toFixed(5)}, ${a.lon!.toFixed(5)}: ${scoreRatio(a.score, a.threshold)}, location confidence ${a.location_confidence}`,
  }));
}

/** Score divided by threshold against chainage, for anomalies with a chainage. */
export function scorePoints(items: TrackAnomaly[]): ScatterPoint[] {
  return items
    .filter((a) => a.chainage_m !== null && a.threshold > 0)
    .map((a) => ({
      id: String(a.id),
      x: a.chainage_m! / 1000,
      y: a.score / a.threshold,
      tone: a.location_confidence,
      label: `${formatNumber(a.chainage_m!)} m: ${scoreRatio(a.score, a.threshold)}`,
    }));
}
