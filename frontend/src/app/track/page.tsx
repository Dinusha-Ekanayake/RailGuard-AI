"use client";

import { useEffect, useState } from "react";

import { ConfidenceBadge, DataLabelBadge } from "@/components/Badges";
import { StatCard } from "@/components/StatCard";
import { Async } from "@/components/States";
import { api } from "@/lib/api";
import { formatDateTime, formatNumber, scoreRatio } from "@/lib/format";
import { useApi } from "@/lib/useApi";

const CONFIDENCE = ["high", "medium", "low", "none"];

export default function TrackPage() {
  const [confidence, setConfidence] = useState<string[]>(CONFIDENCE);
  const summary = useApi(api.trackSummary);
  const list = useApi(() => api.trackAnomalies({ confidence, limit: 200 }), [confidence.join()]);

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
