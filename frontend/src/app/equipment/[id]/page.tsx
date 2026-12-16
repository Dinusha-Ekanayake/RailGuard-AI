"use client";

import { useParams } from "next/navigation";
import { useState } from "react";

import { DataLabelBadge } from "@/components/Badges";
import { LineChart } from "@/components/LineChart";
import { Async } from "@/components/States";
import { api } from "@/lib/api";
import { formatDateTime, formatNumber, scoreRatio } from "@/lib/format";
import { useApi } from "@/lib/useApi";

export default function EquipmentDetailPage() {
  const params = useParams<{ id: string }>();
  const id = Number(params?.id);
  const detail = useApi(() => api.equipmentDetail(id), [id]);
  const anomalies = useApi(() => api.anomalies(id), [id]);
  const [picked, setPicked] = useState<string>();
  const signal = picked ?? detail.data?.signals[0];
  const series = useApi(
    () => (signal ? api.readings(id, signal) : Promise.resolve(undefined)),
    [id, signal],
  );

  return (
    <Async state={detail} what="equipment">
      {(e) => (
        <>
          <h1>
            {e.code} {e.name} <DataLabelBadge label={e.data_label} />
          </h1>
          <p className="lead">
            {e.description} {e.dataset_name && <>Source: {e.dataset_name}.</>}
          </p>
          <div className="toolbar">
            <label>
              Signal{" "}
              <select value={signal ?? ""} onChange={(ev) => setPicked(ev.target.value)}>
                {e.signals.map((s) => (
                  <option key={s}>{s}</option>
                ))}
              </select>
            </label>
            <span className="muted">Shaded spans are anomaly episodes.</span>
          </div>
          <Async state={series} what="readings">
            {(s) =>
              s ? (
                <>
                  <LineChart
                    yLabel={`${s.signal_name}${s.unit ? ` (${s.unit})` : ""}`}
                    points={s.points.map((p) => ({ x: Date.parse(p.timestamp), y: p.value }))}
                    bands={(anomalies.data ?? []).map((a) => ({
                      start: Date.parse(a.timestamp_start),
                      end: Date.parse(a.timestamp_end),
                      label: `${a.model_name}: ${scoreRatio(a.score, a.threshold)}`,
                    }))}
                  />
                  {s.truncated && (
                    <p className="muted">Showing the first {s.points.length} readings.</p>
                  )}
                </>
              ) : (
                <p className="empty">This unit has no readings.</p>
              )
            }
          </Async>

          <h2>Anomaly episodes</h2>
          <Async state={anomalies} what="anomalies">
            {(rows) =>
              rows.length === 0 ? (
                <p className="empty">No anomaly detected for this unit.</p>
              ) : (
                <table className="table">
                  <thead>
                    <tr>
                      <th>From</th>
                      <th>To</th>
                      <th>Model</th>
                      <th className="num">Peak score</th>
                      <th>Against threshold</th>
                      <th>Status</th>
                    </tr>
                  </thead>
                  <tbody>
                    {rows.map((a) => (
                      <tr key={a.id}>
                        <td>{formatDateTime(a.timestamp_start)}</td>
                        <td>{formatDateTime(a.timestamp_end)}</td>
                        <td>{a.model_name}</td>
                        <td className="num">{formatNumber(a.score, 3)}</td>
                        <td>{scoreRatio(a.score, a.threshold)}</td>
                        <td>
                          {a.label} <DataLabelBadge label={a.data_label} />
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              )
            }
          </Async>
        </>
      )}
    </Async>
  );
}
