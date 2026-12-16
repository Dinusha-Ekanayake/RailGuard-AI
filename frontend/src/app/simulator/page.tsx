"use client";

import { useEffect, useMemo, useState } from "react";

import { DataLabelBadge, SeverityBadge, StatusBadge } from "@/components/Badges";
import { Async } from "@/components/States";
import { TrackDiagram } from "@/components/TrackDiagram";
import { api } from "@/lib/api";
import { queryParam } from "@/lib/evidence";
import type { SafetyEvent, Snapshot } from "@/lib/types";
import { useApi } from "@/lib/useApi";

export default function SimulatorPage() {
  const scenarios = useApi(api.scenarios);
  const [selected, setSelected] = useState<string>();
  const [runId, setRunId] = useState<number>();
  const [running, setRunning] = useState(false);
  const [error, setError] = useState<string>();
  const [startAt, setStartAt] = useState<number>();

  // An alert's evidence link opens a stored run at the time its rule fired.
  useEffect(() => {
    const fromAlert = queryParam("scenario");
    const run = Number(queryParam("run"));
    const t = Number(queryParam("t"));
    if (fromAlert) setSelected(fromAlert);
    if (Number.isInteger(run) && run > 0) setRunId(run);
    if (Number.isFinite(t)) setStartAt(t);
  }, []);

  const scenario = scenarios.data?.find((s) => s.scenario_id === selected) ?? scenarios.data?.[0];
  const activeRun = runId ?? scenario?.latest_run_id ?? undefined;

  async function runScenario() {
    if (!scenario) return;
    setRunning(true);
    setError(undefined);
    try {
      const run = await api.runScenario(scenario.scenario_id);
      setRunId(run.id);
      scenarios.reload();
    } catch (err) {
      setError(err instanceof Error ? err.message : String(err));
    } finally {
      setRunning(false);
    }
  }

  return (
    <>
      <h1>Collision-risk simulator</h1>
      <p className="lead">
        A synthetic line with simulated trains, signals and movement authorities. Deterministic
        rules raise simulated rule conflicts; nothing here connects to a real railway.
      </p>
      <Async state={scenarios} what="scenarios">
        {(list) => (
          <>
            <div className="toolbar">
              <label>
                Scenario{" "}
                <select
                  value={scenario?.scenario_id ?? ""}
                  onChange={(e) => {
                    setSelected(e.target.value);
                    setRunId(undefined);
                    setStartAt(undefined);
                  }}
                >
                  {list.map((s) => (
                    <option key={s.scenario_id} value={s.scenario_id}>
                      {s.scenario_id} {s.name}
                    </option>
                  ))}
                </select>
              </label>
              <button type="button" className="primary" onClick={runScenario} disabled={running || !scenario}>
                {running ? "Running…" : "Run scenario"}
              </button>
              <DataLabelBadge label="synthetic" />
            </div>
            {error && (
              <p className="error" role="alert">
                {error}
              </p>
            )}
            {scenario && (
              <p>
                {scenario.description} Expected rules:{" "}
                {scenario.expected_rules.length ? scenario.expected_rules.join(", ") : "none"}.
              </p>
            )}
            {activeRun ? (
              <Replay key={activeRun} runId={activeRun} startAt={startAt} />
            ) : (
              <p className="empty">This scenario has not been run yet. Press Run scenario.</p>
            )}
          </>
        )}
      </Async>
    </>
  );
}

function Replay({ runId, startAt }: { runId: number; startAt?: number }) {
  const run = useApi(() => api.run(runId), [runId]);
  const frames = useApi(() => api.snapshots(runId), [runId]);
  const events = useApi(() => api.safetyEvents({ run_id: runId, limit: 500 }), [runId]);
  const [index, setIndex] = useState(0);
  const [playing, setPlaying] = useState(false);
  const total = frames.data?.length ?? 0;

  useEffect(() => {
    if (startAt === undefined || !frames.data?.length) return;
    const at = frames.data.findIndex((f) => f.t_s >= startAt);
    setIndex(at === -1 ? frames.data.length - 1 : at);
  }, [startAt, frames.data]);

  useEffect(() => {
    if (!playing || total === 0) return;
    const timer = setInterval(() => {
      setIndex((i) => {
        if (i >= total - 1) {
          setPlaying(false);
          return i;
        }
        return i + 1;
      });
    }, 250);
    return () => clearInterval(timer);
  }, [playing, total]);

  return (
    <Async state={run} what="the run">
      {(r) => (
        <Async state={frames} what="snapshots">
          {(snaps) => {
            const frame = snaps[Math.min(index, snaps.length - 1)];
            if (!frame) return <p className="empty">This run has no snapshots.</p>;
            return (
              <>
                <h2>
                  Run {r.id}: {r.name} (seed {r.seed}){" "}
                  <span className={`badge ${r.passed ? "status-resolved" : "sev-high"}`}>
                    {r.passed ? "matches expected rules" : "differs from expected rules"}
                  </span>
                </h2>
                <TrackDiagram line={r.line_json} state={frame.state_json} />
                <div className="toolbar">
                  <button type="button" onClick={() => setPlaying((p) => !p)}>
                    {playing ? "Pause" : "Play"}
                  </button>
                  <input
                    type="range"
                    aria-label="Simulation time"
                    min={0}
                    max={snaps.length - 1}
                    value={Math.min(index, snaps.length - 1)}
                    onChange={(e) => {
                      setPlaying(false);
                      setIndex(Number(e.target.value));
                    }}
                  />
                  <span>t = {frame.t_s} s</span>
                </div>
                <TrainTable frame={frame} />
                <EventsAt frame={frame} events={events.data?.items ?? []} />
              </>
            );
          }}
        </Async>
      )}
    </Async>
  );
}

function TrainTable({ frame }: { frame: Snapshot }) {
  return (
    <table className="table">
      <thead>
        <tr>
          <th>Train</th>
          <th>Direction</th>
          <th className="num">Reported position (m)</th>
          <th className="num">Speed (m/s)</th>
          <th>Last report</th>
          <th className="num">Authority limit (m)</th>
        </tr>
      </thead>
      <tbody>
        {frame.state_json.trains.map((t) => (
          <tr key={t.train_id}>
            <td>{t.train_id}</td>
            <td>{t.direction}</td>
            <td className="num">{t.position_m ?? "invalid"}</td>
            <td className="num">{t.speed_mps ?? "invalid"}</td>
            <td>{t.reported_at_s < frame.t_s ? `${frame.t_s - t.reported_at_s} s old` : "current"}</td>
            <td className="num">{frame.state_json.authorities[t.train_id] ?? "n/a"}</td>
          </tr>
        ))}
      </tbody>
    </table>
  );
}

function EventsAt({ frame, events }: { frame: Snapshot; events: SafetyEvent[] }) {
  const visible = useMemo(
    () => events.filter((e) => e.detected_at_s <= frame.t_s),
    [events, frame.t_s],
  );
  return (
    <>
      <h2>Simulated rule conflicts so far</h2>
      {visible.length === 0 ? (
        <p className="empty">No rule has fired by t = {frame.t_s} s.</p>
      ) : (
        <table className="table">
          <thead>
            <tr>
              <th>Severity</th>
              <th>Rule</th>
              <th>Message</th>
              <th>Detected</th>
              <th>Status at t</th>
            </tr>
          </thead>
          <tbody>
            {visible.map((e) => {
              const resolved = e.resolved_at_s !== null && e.resolved_at_s <= frame.t_s;
              return (
                <tr key={e.id}>
                  <td>
                    <SeverityBadge severity={e.severity} />
                  </td>
                  <td>{e.rule_id}</td>
                  <td>{e.message}</td>
                  <td>{e.detected_at_s} s</td>
                  <td>
                    <StatusBadge status={resolved ? "resolved" : "open"} />
                  </td>
                </tr>
              );
            })}
          </tbody>
        </table>
      )}
    </>
  );
}
