// Mirrors railguard/api/schemas.py. Keep both in step.

export type DataLabel = "real" | "synthetic";

export interface Page<T> {
  items: T[];
  total: number;
  limit: number;
  offset: number;
}

export interface Health {
  status: string;
  database: string;
  version: string;
  notice: string;
}

export interface Alert {
  id: number;
  source_type: string;
  source_id: string;
  severity: string;
  title: string;
  detail: Record<string, unknown>;
  status: string;
  created_at: string;
  acknowledged_at: string | null;
  resolved_at: string | null;
  data_label: DataLabel;
}

export interface Overview {
  equipment: number;
  equipment_anomalies: number;
  track_anomalies: number;
  historical_incidents: number;
  simulation_runs: number;
  open_alerts: number;
  open_alerts_by_severity: Record<string, number>;
  open_alerts_by_source: Record<string, number>;
  latest_alerts: Alert[];
  data_labels: Record<string, string[]>;
  notice: string;
}

export interface Equipment {
  id: number;
  code: string;
  name: string;
  type: string;
  description: string | null;
  data_label: DataLabel;
  dataset_name: string | null;
  signals: string[];
  anomaly_count: number;
  latest_anomaly_at: string | null;
  reading_start: string | null;
  reading_end: string | null;
}

export interface ReadingSeries {
  equipment_id: number;
  signal_name: string;
  unit: string | null;
  points: { timestamp: string; value: number; quality_flag: string }[];
  truncated: boolean;
}

export interface Prediction {
  id: number;
  model_version_id: number;
  model_name: string | null;
  entity_type: string;
  entity_id: number;
  timestamp_start: string;
  timestamp_end: string;
  score: number;
  threshold: number;
  label: string;
  explanation_json: Record<string, unknown>;
  data_label: DataLabel;
}

export interface TrackAnomaly {
  id: number;
  timestamp_start: string;
  timestamp_end: string;
  score: number;
  threshold: number;
  lat: number | null;
  lon: number | null;
  chainage_m: number | null;
  location_confidence: string;
  model_version_id: number;
  segment_id?: number | null;
  data_label: DataLabel;
}

export interface TrackSegment {
  id: number;
  route_id: string;
  segment_key: string;
  start_chainage_m: number;
  end_chainage_m: number;
  lat: number | null;
  lon: number | null;
  location_note: string | null;
  data_label: DataLabel;
  anomalies: number;
  max_score_ratio: number;
}

export interface TrackSummary {
  total: number;
  by_confidence: Record<string, number>;
  located: number;
  chainage_min_m: number | null;
  chainage_max_m: number | null;
  notice: string;
}

export interface Count {
  key: string;
  count: number;
}

export interface IncidentSummary {
  accidents: number;
  reports: number;
  year_min: number | null;
  year_max: number | null;
  by_year: Count[];
  by_type: Count[];
  by_state_top: Count[];
  by_cause_group: Count[];
  damage_usd_nominal_total: number;
  killed_total: number;
  injured_total: number;
  data_labels: string[];
  caveats: string[];
}

export interface Scenario {
  scenario_id: string;
  name: string;
  scenario_type: string;
  description: string;
  duration_s: number;
  trains: number;
  expected_rules: string[];
  latest_run_id: number | null;
  data_label: DataLabel;
}

export interface LineSection {
  section_id: string;
  start_m: number;
  end_m: number;
  permitted_speed_mps: number;
}

export interface LineSignal {
  signal_id: string;
  position_m: number;
  direction: "up" | "down";
  protects_section_id: string;
}

export interface LineGeometry {
  length_m: number;
  sections: LineSection[];
  signals: LineSignal[];
}

export interface Run {
  id: number;
  scenario_id: string;
  name: string;
  seed: number;
  simulator_version: string;
  created_at: string;
  steps: number;
  passed: boolean;
  line_json: LineGeometry;
  data_label: DataLabel;
  events: number;
  rules_fired: string[];
}

export interface TrainState {
  train_id: string;
  route_id: string;
  position_m: number | null;
  speed_mps: number | null;
  acceleration_mps2: number | null;
  direction: "up" | "down";
  train_length_m: number;
  status: string;
  reported_at_s: number;
  true_position_m: number | null;
}

export interface SnapshotState {
  t_s: number;
  trains: TrainState[];
  occupied_sections: string[];
  aspects: Record<string, string>;
  authorities: Record<string, number | null>;
  data_label: DataLabel;
}

export interface Snapshot {
  t_s: number;
  state_json: SnapshotState;
}

export interface SafetyEvent {
  id: number;
  run_id: number;
  event_key: string;
  scenario_id: string;
  rule_id: string;
  severity: string;
  message: string;
  train_ids: string[];
  section_id: string | null;
  signal_id: string | null;
  detected_at_s: number;
  last_seen_at_s: number;
  resolved_at_s: number | null;
  status: string;
  evidence_json: Record<string, unknown>;
  data_label: DataLabel;
}

export interface ModelVersion {
  id: number;
  model_name: string;
  version: string;
  task: string;
  artifact_uri: string | null;
  created_at: string;
  metrics_json: Record<string, unknown>;
  status: string;
  limitations: string | null;
  data_label: DataLabel;
  predictions: number;
}

export interface ScoreDistribution {
  model_version_id: number;
  episodes: number;
  period: string;
  bins: { lower: number; upper: number; count: number }[];
  by_period: { period: string; episodes: number; median_ratio: number; max_ratio: number }[];
  notice: string;
}
