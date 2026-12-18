import type {
  Alert,
  Equipment,
  Health,
  IncidentSummary,
  ModelVersion,
  Overview,
  Page,
  Prediction,
  ReadingSeries,
  ScoreDistribution,
  Run,
  SafetyEvent,
  Scenario,
  Snapshot,
  TrackAnomaly,
  TrackSegment,
  TrackSummary,
} from "./types";

export const API_URL = (process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000").replace(
  /\/$/,
  "",
);

export class ApiError extends Error {
  constructor(
    readonly status: number,
    message: string,
  ) {
    super(message);
    this.name = "ApiError";
  }
}

type Params = Record<string, string | number | boolean | string[] | null | undefined>;

export function buildUrl(path: string, params: Params = {}, base: string = API_URL): string {
  const url = new URL(`${base}/api${path}`);
  for (const [key, value] of Object.entries(params)) {
    if (value === undefined || value === null || value === "") continue;
    if (Array.isArray(value)) value.forEach((v) => url.searchParams.append(key, v));
    else url.searchParams.set(key, String(value));
  }
  return url.toString();
}

async function request<T>(path: string, params?: Params, init?: RequestInit): Promise<T> {
  const response = await fetch(buildUrl(path, params), {
    ...init,
    headers: { Accept: "application/json", ...(init?.headers ?? {}) },
  });
  if (!response.ok) {
    let detail = response.statusText;
    try {
      const body = (await response.json()) as { detail?: unknown };
      if (typeof body.detail === "string") detail = body.detail;
    } catch {
      // keep the status text
    }
    throw new ApiError(response.status, detail || `request failed (${response.status})`);
  }
  return (await response.json()) as T;
}

export const api = {
  health: () => request<Health>("/health"),
  overview: () => request<Overview>("/overview"),
  equipment: () => request<Equipment[]>("/equipment"),
  equipmentDetail: (id: number) => request<Equipment>(`/equipment/${id}`),
  readings: (id: number, signal: string, limit = 5000) =>
    request<ReadingSeries>(`/equipment/${id}/readings`, { signal, limit }),
  anomalies: (id: number) => request<Prediction[]>(`/equipment/${id}/anomalies`),
  trackAnomalies: (params: Params = {}) => request<Page<TrackAnomaly>>("/track/anomalies", params),
  trackSummary: () => request<TrackSummary>("/track/summary"),
  trackSegments: () => request<TrackSegment[]>("/track/segments"),
  incidentSummary: (params: Params = {}) => request<IncidentSummary>("/incidents/summary", params),
  scenarios: () => request<Scenario[]>("/simulator/scenarios"),
  run: (id: number) => request<Run>(`/simulator/runs/${id}`),
  runScenario: (scenarioId: string) =>
    request<Run>(`/simulator/scenarios/${scenarioId}/run`, undefined, { method: "POST" }),
  snapshots: (runId: number) => request<Snapshot[]>(`/simulator/runs/${runId}/snapshots`),
  safetyEvents: (params: Params = {}) => request<Page<SafetyEvent>>("/safety/events", params),
  alerts: (params: Params = {}) => request<Page<Alert>>("/alerts", params),
  acknowledge: (id: number) =>
    request<Alert>(`/alerts/${id}/acknowledge`, undefined, { method: "POST" }),
  resolve: (id: number) => request<Alert>(`/alerts/${id}/resolve`, undefined, { method: "POST" }),
  models: () => request<ModelVersion[]>("/models"),
  modelScores: (id: number) => request<ScoreDistribution>(`/models/${id}/scores`),
};
