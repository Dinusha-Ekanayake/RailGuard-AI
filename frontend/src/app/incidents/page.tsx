"use client";

import { useState } from "react";

import { DataLabelBadge } from "@/components/Badges";
import { BarChart } from "@/components/BarChart";
import { StatCard } from "@/components/StatCard";
import { Async } from "@/components/States";
import { api } from "@/lib/api";
import { formatNumber, formatUsd } from "@/lib/format";
import { useApi } from "@/lib/useApi";

export default function IncidentsPage() {
  const [yearFrom, setYearFrom] = useState("");
  const [yearTo, setYearTo] = useState("");
  const [state, setState] = useState("");
  const summary = useApi(
    () => api.incidentSummary({ year_from: yearFrom, year_to: yearTo, state }),
    [yearFrom, yearTo, state],
  );
  return (
    <>
      <h1>Historical incidents</h1>
      <p className="lead">
        Historical incident statistics from FRA Form 54, one row per accident. These are counts,
        not risk rates: there is no traffic denominator.
      </p>
      <div className="toolbar">
        <label>
          From year <input aria-label="From year" size={6} value={yearFrom} onChange={(e) => setYearFrom(e.target.value)} />
        </label>
        <label>
          To year <input aria-label="To year" size={6} value={yearTo} onChange={(e) => setYearTo(e.target.value)} />
        </label>
        <label>
          State <input aria-label="State" size={4} value={state} onChange={(e) => setState(e.target.value)} />
        </label>
      </div>
      <Async state={summary} what="incident statistics">
        {(s) => (
          <>
            <div className="grid">
              <StatCard
                label="Accidents"
                value={formatNumber(s.accidents)}
                note={`${formatNumber(s.reports)} reports, ${s.year_min ?? "?"} to ${s.year_max ?? "?"}`}
              />
              <StatCard label="Reported damage" value={formatUsd(s.damage_usd_nominal_total)} note="nominal US dollars" />
              <StatCard label="Deaths" value={formatNumber(s.killed_total)} />
              <StatCard label="Injuries" value={formatNumber(s.injured_total)} />
              <StatCard
                label="Data"
                value={s.data_labels.map((l) => <DataLabelBadge key={l} label={l} />)}
              />
            </div>
            <div className="two-col">
              <section>
                <h2>Accidents by year</h2>
                <BarChart label="Accidents by year" data={s.by_year} />
              </section>
              <section>
                <h2>By accident type</h2>
                <BarChart label="Accidents by type" data={s.by_type} />
                <h2>By cause group</h2>
                <BarChart label="Accidents by cause group" data={s.by_cause_group} />
                <h2>Top states</h2>
                <BarChart label="Accidents by state" data={s.by_state_top} />
              </section>
            </div>
            <h2>Read these numbers with care</h2>
            <ul className="caveats">
              {s.caveats.map((c) => (
                <li key={c}>{c}</li>
              ))}
            </ul>
          </>
        )}
      </Async>
    </>
  );
}
