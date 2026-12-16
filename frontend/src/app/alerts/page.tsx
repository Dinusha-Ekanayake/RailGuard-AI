"use client";

import { useState } from "react";

import { AlertTable } from "@/components/AlertTable";
import { Async } from "@/components/States";
import { api } from "@/lib/api";
import { SOURCE_LABELS } from "@/lib/format";
import { useApi } from "@/lib/useApi";

const PAGE_SIZE = 25;

function Filter({
  label,
  value,
  options,
  onChange,
}: {
  label: string;
  value: string;
  options: [string, string][];
  onChange: (value: string) => void;
}) {
  return (
    <label>
      {label}{" "}
      <select aria-label={label} value={value} onChange={(e) => onChange(e.target.value)}>
        <option value="">any</option>
        {options.map(([v, text]) => (
          <option key={v} value={v}>
            {text}
          </option>
        ))}
      </select>
    </label>
  );
}

export default function AlertsPage() {
  const [source, setSource] = useState("");
  const [severity, setSeverity] = useState("");
  const [status, setStatus] = useState("open");
  const [label, setLabel] = useState("");
  const [offset, setOffset] = useState(0);
  const alerts = useApi(
    () =>
      api.alerts({
        source_type: source,
        severity,
        status,
        data_label: label,
        limit: PAGE_SIZE,
        offset,
      }),
    [source, severity, status, label, offset],
  );
  const reset = <T,>(set: (v: T) => void) => (v: T) => {
    set(v);
    setOffset(0);
  };

  return (
    <>
      <h1>Alert investigation</h1>
      <p className="lead">
        One list for anomaly detected alerts (equipment and track) and simulated rule conflicts.
        Acknowledge an alert when you have looked at it; resolve it when no action is left.
      </p>
      <div className="toolbar">
        <Filter
          label="Source"
          value={source}
          onChange={reset(setSource)}
          options={Object.entries(SOURCE_LABELS)}
        />
        <Filter
          label="Severity"
          value={severity}
          onChange={reset(setSeverity)}
          options={[["critical", "critical"], ["high", "high"], ["medium", "medium"]]}
        />
        <Filter
          label="Status"
          value={status}
          onChange={reset(setStatus)}
          options={[["open", "open"], ["acknowledged", "acknowledged"], ["resolved", "resolved"]]}
        />
        <Filter
          label="Data"
          value={label}
          onChange={reset(setLabel)}
          options={[["real", "real data"], ["synthetic", "synthetic"]]}
        />
      </div>
      <Async state={alerts} what="alerts">
        {(page) => (
          <>
            <AlertTable alerts={page.items} onChange={() => alerts.reload()} />
            <div className="toolbar">
              <button type="button" disabled={offset === 0} onClick={() => setOffset(Math.max(offset - PAGE_SIZE, 0))}>
                Previous
              </button>
              <span>
                {page.total === 0
                  ? "0 alerts"
                  : `${offset + 1}–${Math.min(offset + PAGE_SIZE, page.total)} of ${page.total}`}
              </span>
              <button
                type="button"
                disabled={offset + PAGE_SIZE >= page.total}
                onClick={() => setOffset(offset + PAGE_SIZE)}
              >
                Next
              </button>
            </div>
          </>
        )}
      </Async>
    </>
  );
}
