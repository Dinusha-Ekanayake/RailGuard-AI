"use client";

import Link from "next/link";
import { useState } from "react";

import { api } from "@/lib/api";
import { evidenceFor } from "@/lib/evidence";
import { formatDateTime, SOURCE_LABELS } from "@/lib/format";
import type { Alert } from "@/lib/types";

import { DataLabelBadge, SeverityBadge, StatusBadge } from "./Badges";

/** Alert rows with acknowledge and resolve actions. Calls `onChange` after an update. */
export function AlertTable({
  alerts,
  onChange,
  actions = true,
}: {
  alerts: Alert[];
  onChange?: (alert: Alert) => void;
  actions?: boolean;
}) {
  const [busy, setBusy] = useState<number>();
  const [error, setError] = useState<string>();

  async function act(alert: Alert, kind: "acknowledge" | "resolve") {
    setBusy(alert.id);
    setError(undefined);
    try {
      const updated = kind === "acknowledge" ? await api.acknowledge(alert.id) : await api.resolve(alert.id);
      onChange?.(updated);
    } catch (err) {
      setError(err instanceof Error ? err.message : String(err));
    } finally {
      setBusy(undefined);
    }
  }

  if (alerts.length === 0) return <p className="empty">No alerts match.</p>;
  return (
    <>
      {error && (
        <p className="error" role="alert">
          {error}
        </p>
      )}
      <table className="table">
        <thead>
          <tr>
            <th>Severity</th>
            <th>Alert</th>
            <th>Source</th>
            <th>Evidence</th>
            <th>Raised</th>
            <th>Status</th>
            {actions && <th aria-label="actions" />}
          </tr>
        </thead>
        <tbody>
          {alerts.map((a) => {
            const evidence = evidenceFor(a);
            return (
            <tr key={a.id}>
              <td>
                <SeverityBadge severity={a.severity} />
              </td>
              <td>
                {a.title} <DataLabelBadge label={a.data_label} />
              </td>
              <td>{SOURCE_LABELS[a.source_type] ?? a.source_type}</td>
              <td>
                {evidence ? (
                  <>
                    <span className="muted">{evidence.summary}</span>{" "}
                    <Link href={evidence.href} aria-label={`Evidence for alert ${a.id}`}>
                      View evidence
                    </Link>
                  </>
                ) : (
                  <span className="muted">no source record</span>
                )}
              </td>
              <td>{formatDateTime(a.created_at)}</td>
              <td>
                <StatusBadge status={a.status} />
              </td>
              {actions && (
                <td className="actions">
                  {a.status === "open" && (
                    <button
                      type="button"
                      disabled={busy === a.id}
                      onClick={() => act(a, "acknowledge")}
                    >
                      Acknowledge
                    </button>
                  )}
                  {a.status !== "resolved" && (
                    <button type="button" disabled={busy === a.id} onClick={() => act(a, "resolve")}>
                      Resolve
                    </button>
                  )}
                </td>
              )}
            </tr>
            );
          })}
        </tbody>
      </table>
    </>
  );
}
