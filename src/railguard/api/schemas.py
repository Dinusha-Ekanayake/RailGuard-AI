"""Response and request bodies. Every record that can come from either source carries
``data_label`` (``real`` or ``synthetic``) so the dashboard can label it."""

from datetime import datetime
from typing import Any

from pydantic import BaseModel, ConfigDict, Field


class _Out(BaseModel):
    model_config = ConfigDict(from_attributes=True)


class Page[T](BaseModel):
    items: list[T]
    total: int
    limit: int
    offset: int


class HealthOut(BaseModel):
    status: str
    database: str
    version: str
    notice: str


class CountOut(BaseModel):
    key: str
    count: int


class OverviewOut(BaseModel):
    equipment: int
    equipment_anomalies: int
    track_anomalies: int
    historical_incidents: int
    simulation_runs: int
    open_alerts: int
    open_alerts_by_severity: dict[str, int]
    open_alerts_by_source: dict[str, int]
    latest_alerts: list["AlertOut"]
    data_labels: dict[str, list[str]]
    notice: str


class DatasetOut(_Out):
    id: int
    name: str
    source_uri: str
    version: str | None
    checksum: str | None
    licence: str | None
    notes: str | None
    data_label: str


class EquipmentOut(_Out):
    id: int
    code: str
    name: str
    type: str
    description: str | None
    data_label: str
    dataset_name: str | None = None
    signals: list[str] = Field(default_factory=list)
    anomaly_count: int = 0
    latest_anomaly_at: datetime | None = None
    reading_start: datetime | None = None
    reading_end: datetime | None = None


class ReadingPoint(BaseModel):
    timestamp: datetime
    value: float
    quality_flag: str


class ReadingSeries(BaseModel):
    equipment_id: int
    signal_name: str
    unit: str | None
    points: list[ReadingPoint]
    truncated: bool


class PredictionOut(_Out):
    id: int
    model_version_id: int
    model_name: str | None = None
    entity_type: str
    entity_id: int
    timestamp_start: datetime
    timestamp_end: datetime
    score: float
    threshold: float
    label: str
    explanation_json: dict[str, Any]
    data_label: str


class TrackAnomalyOut(_Out):
    id: int
    timestamp_start: datetime
    timestamp_end: datetime
    score: float
    threshold: float
    lat: float | None
    lon: float | None
    chainage_m: float | None
    location_confidence: str
    model_version_id: int
    segment_id: int | None = None
    data_label: str


class TrackSegmentOut(BaseModel):
    id: int
    route_id: str
    segment_key: str
    start_chainage_m: float
    end_chainage_m: float
    lat: float | None
    lon: float | None
    location_note: str | None
    data_label: str
    anomalies: int
    max_score_ratio: float


class TrackSummaryOut(BaseModel):
    total: int
    by_confidence: dict[str, int]
    located: int
    chainage_min_m: float | None
    chainage_max_m: float | None
    notice: str


class IncidentOut(_Out):
    id: int
    source_record_id: str
    event_date: datetime
    year: int
    event_type: str | None
    state: str | None
    railroads: str | None
    reports: int
    total_damage: float | None
    killed: float | None
    injured: float | None
    cause_code: str | None
    cause_group: str | None
    train_speed: float | None
    data_label: str


class IncidentSummaryOut(BaseModel):
    accidents: int
    reports: int
    year_min: int | None
    year_max: int | None
    by_year: list[CountOut]
    by_type: list[CountOut]
    by_state_top: list[CountOut]
    by_cause_group: list[CountOut]
    damage_usd_nominal_total: float
    killed_total: float
    injured_total: float
    data_labels: list[str]
    caveats: list[str]


class ScenarioOut(BaseModel):
    scenario_id: str
    name: str
    scenario_type: str
    description: str
    duration_s: float
    trains: int
    expected_rules: list[str]
    latest_run_id: int | None = None
    data_label: str = "synthetic"


class RunOut(_Out):
    id: int
    scenario_id: str
    name: str
    seed: int
    simulator_version: str
    created_at: datetime
    steps: int
    passed: bool
    line_json: dict[str, Any]
    data_label: str
    events: int = 0
    rules_fired: list[str] = Field(default_factory=list)


class TrainOut(_Out):
    id: int
    run_id: int
    scenario_id: str
    train_code: str
    length_m: float
    direction: str
    state: dict[str, Any]
    data_label: str


class SnapshotOut(_Out):
    t_s: float
    state_json: dict[str, Any]


class SafetyEventOut(_Out):
    id: int
    run_id: int
    event_key: str
    scenario_id: str
    rule_id: str
    severity: str
    message: str
    train_ids: list[Any]
    section_id: str | None
    signal_id: str | None
    detected_at_s: float
    last_seen_at_s: float
    resolved_at_s: float | None
    status: str
    evidence_json: dict[str, Any]
    data_label: str


class AlertOut(_Out):
    id: int
    source_type: str
    source_id: str
    severity: str
    title: str
    detail: dict[str, Any]
    status: str
    created_at: datetime
    acknowledged_at: datetime | None
    resolved_at: datetime | None
    data_label: str


class ModelVersionOut(_Out):
    id: int
    model_name: str
    version: str
    task: str
    artifact_uri: str | None
    created_at: datetime
    metrics_json: dict[str, Any]
    status: str
    limitations: str | None
    data_label: str
    predictions: int = 0


class ScoreBinOut(BaseModel):
    lower: float
    upper: float
    count: int


class ScorePeriodOut(BaseModel):
    period: str
    episodes: int
    median_ratio: float
    max_ratio: float


class ScoreDistributionOut(BaseModel):
    model_version_id: int
    episodes: int
    period: str
    bins: list[ScoreBinOut]
    by_period: list[ScorePeriodOut]
    notice: str


class RunRequest(BaseModel):
    seed: int | None = Field(default=None, description="override the scenario seed")
