"use client";

import Link from "next/link";

import { AlertTable } from "@/components/AlertTable";
import { DataLabelBadge } from "@/components/Badges";
import { StatCard } from "@/components/StatCard";
import { Async } from "@/components/States";
import { api } from "@/lib/api";
import { formatNumber, SEVERITY_ORDER, SOURCE_LABELS } from "@/lib/format";
import { useApi } from "@/lib/useApi";

export default function OverviewPage() {
  const state = useApi(api.overview);
  return (
    <>
      <h1>Operations overview</h1>
      <p className="lead">What the prototype holds right now, and the alerts still open.</p>
      <Async state={state} what="the overview">
        {(o) => (
          <>
            <div className="grid">
              <StatCard
                label="Open alerts"
                value={formatNumber(o.open_alerts)}
                note={SEVERITY_ORDER.filter((s) => o.open_alerts_by_severity[s])
                  .map((s) => `${o.open_alerts_by_severity[s]} ${s}`)
                  .join(", ") || "none"}
              />
              <StatCard
                label="Equipment monitored"
                value={formatNumber(o.equipment)}
                note={`${formatNumber(o.equipment_anomalies)} anomaly episodes`}
              />
              <StatCard label="Track anomaly episodes" value={formatNumber(o.track_anomalies)} note="unlabelled data" />
              <StatCard
                label="Historical incidents"
                value={formatNumber(o.historical_incidents)}
                note="historical incident statistic"
              />
              <StatCard label="Simulator runs" value={formatNumber(o.simulation_runs)} note="synthetic" />
            </div>

            <h2>Open alerts by source</h2>
            <div className="grid">
              {Object.entries(o.open_alerts_by_source).map(([source, count]) => (
                <StatCard key={source} label={SOURCE_LABELS[source] ?? source} value={formatNumber(count)} />
              ))}
              {Object.keys(o.open_alerts_by_source).length === 0 && <p className="empty">No open alerts.</p>}
            </div>

            <h2>Latest open alerts</h2>
            <AlertTable alerts={o.latest_alerts} actions={false} />
            <p>
              <Link href="/alerts">Investigate all alerts</Link>
            </p>

            <h2>Where the data comes from</h2>
            <table className="table">
              <thead>
                <tr>
                  <th>Table</th>
                  <th>Data labels</th>
                </tr>
              </thead>
              <tbody>
                {Object.entries(o.data_labels).map(([table, labels]) => (
                  <tr key={table}>
                    <td>{table.replace(/_/g, " ")}</td>
                    <td>
                      {labels.length === 0 ? (
                        <span className="muted">empty</span>
                      ) : (
                        labels.map((l) => <DataLabelBadge key={l} label={l} />)
                      )}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </>
        )}
      </Async>
    </>
  );
}
