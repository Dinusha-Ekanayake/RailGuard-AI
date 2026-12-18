"use client";

import { useEffect, useState } from "react";

import { ConfidenceBadge, DataLabelBadge } from "@/components/Badges";
import { BarChart } from "@/components/BarChart";
import { ScatterPlot } from "@/components/ScatterPlot";
import { StatCard } from "@/components/StatCard";
import { Async } from "@/components/States";
import { api } from "@/lib/api";
import { formatDateTime, formatNumber, scoreRatio } from "@/lib/format";
import { routePoints, scorePoints } from "@/lib/track";
import type { TrackSegment } from "@/lib/types";
import { useApi } from "@/lib/useApi";

const CONFIDENCE = ["high", "medium", "low", "none"];
function segmentBars(segments: TrackSegment[]) {
  return [...segments]
    .sort((a, b) => b.anomalies - a.anomalies || a.start_chainage_m - b.start_chainage_m)
    .slice(0, 10)
    .map((s) => ({
      key: `${formatNumber(s.start_chainage_m / 1000)} to ${formatNumber(s.end_chainage_m / 1000)} km`,
      count: s.anomalies,
    }));
}

function Legend() {
  return (
    <div className="legend" aria-label="Location confidence colours">
      {CONFIDENCE.map((c) => (
        <span key={c}>
          <span className={`legend-dot tone-${c}`} />
          {c}
        </span>
      ))}
    </div>
  );
}

export default function TrackPage() {
  const [confidence, setConfidence] = useState<string[]>(CONFIDENCE);
  const summary = useApi(api.trackSummary);
  const list = useApi(() => api.trackAnomalies({ confidence, limit: 200 }), [confidence.join()]);
  const segments = useApi(api.trackSegments);

  const [target, setTarget] = useState<string>();
  useEffect(() => {
    setTarget(window.location.hash.replace(/^#/, "") || undefined);
  }, []);
  useEffect(() => {
    if (target && list.data) document.getElementById(target)?.scrollIntoView?.({ block: "center" });
  }, [target, list.data]);

  function toggle(level: string) {
    setConfidence((current) =>
      current.includes(level) ? current.filter((c) => c !== level) : [...current, level],
    );
  }

  return (
    <>
      <h1>Track intelligence</h1>
      <p className="lead">
        Unusual vibration patterns from unlabelled data. They are leads for inspection, not
        inspected defects, and each one carries a location confidence from GPS.
      </p>
      <Async state={summary} what="the summary">
        {(s) => (
          <div className="grid">
            <StatCard label="Anomaly episodes" value={formatNumber(s.total)} note="unlabelled data" />
            <StatCard label="With a location" value={formatNumber(s.located)} />
            {CONFIDENCE.map((c) => (
              <StatCard key={c} label={`Location confidence: ${c}`} value={formatNumber(s.by_confidence[c] ?? 0)} />
            ))}
          </div>
        )}
      </Async>
      <div className="toolbar" role="group" aria-label="Location confidence filter">
        {CONFIDENCE.map((c) => (
          <label key={c}>
            <input type="checkbox" checked={confidence.includes(c)} onChange={() => toggle(c)} /> {c}
          </label>
        ))}
      </div>
      <Async state={list} what="the route map">
        {(page) => {
          const route = routePoints(page.items);
          const along = scorePoints(page.items);
          const unplaced = page.items.length - route.length;
          return (
            <div className="two-col">
              <section>
                <h2>Route map</h2>
                <Legend />
                <ScatterPlot
                  points={route}
                  label="Anomaly positions from GPS"
                  xLabel="km east of the first point"
                  yLabel="km north"
                  equalAspect
                  formatTick={(v) => formatNumber(v, 1)}
                  empty="No anomaly in this filter has a GPS position."
                />
                {unplaced > 0 && (
                  <p className="muted">
                    {formatNumber(unplaced)} of {formatNumber(page.items.length)} anomalies have no
                    GPS position and are not drawn.
                  </p>
                )}
              </section>
              <section>
                <h2>Score along the route</h2>
                <Legend />
                <ScatterPlot
                  points={along}
                  label="Score against threshold along the route"
                  xLabel="chainage (km)"
                  yLabel="score / threshold"
                  referenceY={1}
                  formatTick={(v) => formatNumber(v, 1)}
                  empty="No anomaly in this filter has a chainage."
                />
                <p className="muted">The dashed line is the frozen threshold.</p>
              </section>
            </div>
          );
        }}
      </Async>
      <h2>Anomalies per 1 km segment</h2>
      <p className="muted">
        A segment groups anomalies by place. It is not an inspection result.
      </p>
      <Async state={segments} what="track segments">
        {(rows) => <BarChart data={segmentBars(rows)} label="Anomalies per segment" />}
      </Async>
      <h2>Anomaly list</h2>
      <Async state={list} what="track anomalies">
        {(page) =>
          page.items.length === 0 ? (
            <p className="empty">No track anomaly matches these filters.</p>
          ) : (
            <table className="table">
              <thead>
                <tr>
                  <th>When</th>
                  <th className="num">Chainage (m)</th>
                  <th>Position</th>
                  <th>Location</th>
                  <th>Against threshold</th>
                  <th>Data</th>
                </tr>
              </thead>
              <tbody>
                {page.items.map((a) => (
                  <tr
                    key={a.id}
                    id={`anomaly-${a.id}`}
                    className={target === `anomaly-${a.id}` ? "selected" : undefined}
                  >
                    <td>{formatDateTime(a.timestamp_start)}</td>
                    <td className="num">{formatNumber(a.chainage_m)}</td>
                    <td>
                      {a.lat !== null && a.lon !== null
                        ? `${a.lat.toFixed(5)}, ${a.lon.toFixed(5)}`
                        : "unknown"}
                    </td>
                    <td>
                      <ConfidenceBadge confidence={a.location_confidence} />
                    </td>
                    <td>{scoreRatio(a.score, a.threshold)}</td>
                    <td>
                      <DataLabelBadge label={a.data_label} />
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          )
        }
      </Async>
    </>
  );
}
