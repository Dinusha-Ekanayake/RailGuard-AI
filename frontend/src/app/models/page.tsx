"use client";

import { DataLabelBadge } from "@/components/Badges";
import { BarChart } from "@/components/BarChart";
import { Async } from "@/components/States";
import { api } from "@/lib/api";
import { formatDateTime, formatNumber } from "@/lib/format";
import type { ModelVersion } from "@/lib/types";
import { useApi } from "@/lib/useApi";

function MetricsBlock({ metrics }: { metrics: Record<string, unknown> }) {
  const threshold = metrics.threshold;
  const splits = metrics.splits as
    | Record<string, { detected: number; events: number; alert_episodes: number; outside_per_hour: number }>
    | undefined;
  return (
    <>
      {typeof threshold === "number" && <p>Frozen threshold: {formatNumber(threshold, 4)}</p>}
      {splits && (
        <table className="table">
          <thead>
            <tr>
              <th>Split</th>
              <th className="num">Events with an alert</th>
              <th className="num">Alert episodes</th>
              <th className="num">Alerts outside windows per hour</th>
            </tr>
          </thead>
          <tbody>
            {Object.entries(splits).map(([name, s]) => (
              <tr key={name}>
                <td>{name}</td>
                <td className="num">
                  {s.detected} of {s.events}
                </td>
                <td className="num">{s.alert_episodes}</td>
                <td className="num">{formatNumber(s.outside_per_hour, 3)}</td>
              </tr>
            ))}
          </tbody>
        </table>
      )}
    </>
  );
}

function ScoreBlock({ modelId }: { modelId: number }) {
  const scores = useApi(() => api.modelScores(modelId), [modelId]);
  return (
    <Async state={scores} what="the score distribution">
      {(d) =>
        d.episodes === 0 ? (
          <p className="empty">No stored episodes, so no score distribution yet.</p>
        ) : (
          <>
            <h3>Score distribution</h3>
            <p className="muted">{d.notice}</p>
            <BarChart
              label={`Score distribution for model ${modelId}`}
              data={d.bins.map((b) => ({
                key: `${formatNumber(b.lower, 2)} to ${formatNumber(b.upper, 2)} x threshold`,
                count: b.count,
              }))}
            />
            <table className="table">
              <thead>
                <tr>
                  <th>{d.period === "week" ? "Week" : "Month"}</th>
                  <th className="num">Episodes</th>
                  <th className="num">Median score / threshold</th>
                  <th className="num">Highest</th>
                </tr>
              </thead>
              <tbody>
                {d.by_period.map((p) => (
                  <tr key={p.period}>
                    <td>{p.period}</td>
                    <td className="num">{formatNumber(p.episodes)}</td>
                    <td className="num">{formatNumber(p.median_ratio, 2)}</td>
                    <td className="num">{formatNumber(p.max_ratio, 2)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </>
        )
      }
    </Async>
  );
}

function ModelCard({ model }: { model: ModelVersion }) {
  return (
    <article className="card">
      <h2>
        {model.model_name} <span className="muted">{model.version}</span>{" "}
        <DataLabelBadge label={model.data_label} />
      </h2>
      <p>
        {model.task}. Status: {model.status}. Created {formatDateTime(model.created_at)}.{" "}
        {formatNumber(model.predictions)} anomaly episodes stored.
      </p>
      <MetricsBlock metrics={model.metrics_json} />
      <ScoreBlock modelId={model.id} />
      {model.limitations && (
        <p>
          <strong>Limitations:</strong> {model.limitations}
        </p>
      )}
    </article>
  );
}

export default function ModelsPage() {
  const models = useApi(api.models);
  return (
    <>
      <h1>Model intelligence</h1>
      <p className="lead">
        Every model version with its frozen threshold, its evaluation as event counts, how its
        scores are spread and its
        limitations. Scores are anomaly indicators, not safety decisions.
      </p>
      <Async state={models} what="models">
        {(list) =>
          list.length === 0 ? (
            <p className="empty">No model versions yet. Seed the database first.</p>
          ) : (
            <div className="two-col">
              {list.map((m) => (
                <ModelCard key={m.id} model={m} />
              ))}
            </div>
          )
        }
      </Async>
    </>
  );
}
