"""Database tables (master doc §9.3). Searchable fields are columns; nested simulator state
is JSON. ``data_label`` says whether a row comes from real data or a synthetic source."""

from datetime import datetime
from typing import Any

from sqlalchemy import (
    JSON,
    DateTime,
    Float,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column

REAL = "real"
SYNTHETIC = "synthetic"


class Base(DeclarativeBase):
    type_annotation_map = {dict[str, Any]: JSON, list[Any]: JSON}


class Dataset(Base):
    __tablename__ = "datasets"
    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(120), unique=True)
    source_uri: Mapped[str] = mapped_column(String(500))
    version: Mapped[str | None] = mapped_column(String(60))
    checksum: Mapped[str | None] = mapped_column(String(64))
    licence: Mapped[str | None] = mapped_column(String(120))
    notes: Mapped[str | None] = mapped_column(Text)
    data_label: Mapped[str] = mapped_column(String(16), default=REAL)


class Equipment(Base):
    __tablename__ = "equipment"
    id: Mapped[int] = mapped_column(primary_key=True)
    code: Mapped[str] = mapped_column(String(60), unique=True)
    name: Mapped[str] = mapped_column(String(200))
    type: Mapped[str] = mapped_column(String(60))
    dataset_id: Mapped[int | None] = mapped_column(ForeignKey("datasets.id"))
    description: Mapped[str | None] = mapped_column(Text)
    data_label: Mapped[str] = mapped_column(String(16), default=REAL)


class SensorReading(Base):
    __tablename__ = "sensor_readings"
    __table_args__ = (
        Index("ix_readings_equipment_signal_time", "equipment_id", "signal_name", "timestamp"),
    )
    id: Mapped[int] = mapped_column(primary_key=True)
    equipment_id: Mapped[int] = mapped_column(ForeignKey("equipment.id"))
    timestamp: Mapped[datetime] = mapped_column(DateTime)
    signal_name: Mapped[str] = mapped_column(String(60))
    value: Mapped[float] = mapped_column(Float)
    unit: Mapped[str | None] = mapped_column(String(20))
    quality_flag: Mapped[str] = mapped_column(String(20), default="ok")


class ModelVersion(Base):
    __tablename__ = "model_versions"
    __table_args__ = (UniqueConstraint("model_name", "version"),)
    id: Mapped[int] = mapped_column(primary_key=True)
    model_name: Mapped[str] = mapped_column(String(120))
    version: Mapped[str] = mapped_column(String(60))
    task: Mapped[str] = mapped_column(String(200))
    artifact_uri: Mapped[str | None] = mapped_column(String(500))
    created_at: Mapped[datetime] = mapped_column(DateTime)
    metrics_json: Mapped[dict[str, Any]] = mapped_column(default=dict)
    status: Mapped[str] = mapped_column(String(30))
    limitations: Mapped[str | None] = mapped_column(Text)
    data_label: Mapped[str] = mapped_column(String(16), default=REAL)


class ModelPrediction(Base):
    """An anomaly episode for one entity: consecutive windows over the model threshold."""

    __tablename__ = "model_predictions"
    __table_args__ = (Index("ix_predictions_entity", "entity_type", "entity_id"),)
    id: Mapped[int] = mapped_column(primary_key=True)
    model_version_id: Mapped[int] = mapped_column(ForeignKey("model_versions.id"))
    entity_type: Mapped[str] = mapped_column(String(30))
    entity_id: Mapped[int] = mapped_column(Integer)
    timestamp_start: Mapped[datetime] = mapped_column(DateTime)
    timestamp_end: Mapped[datetime] = mapped_column(DateTime)
    score: Mapped[float] = mapped_column(Float)
    threshold: Mapped[float] = mapped_column(Float)
    label: Mapped[str] = mapped_column(String(40), default="anomaly detected")
    explanation_json: Mapped[dict[str, Any]] = mapped_column(default=dict)
    data_label: Mapped[str] = mapped_column(String(16), default=REAL)


class TrackSegment(Base):
    """A fixed chainage band of one route. It groups anomalies by place; it says nothing
    about the condition of the track."""

    __tablename__ = "track_segments"
    __table_args__ = (UniqueConstraint("route_id", "segment_key"),)
    id: Mapped[int] = mapped_column(primary_key=True)
    route_id: Mapped[str] = mapped_column(String(80))
    segment_key: Mapped[str] = mapped_column(String(40))
    start_chainage_m: Mapped[float] = mapped_column(Float)
    end_chainage_m: Mapped[float] = mapped_column(Float)
    lat: Mapped[float | None] = mapped_column(Float)
    lon: Mapped[float | None] = mapped_column(Float)
    location_note: Mapped[str | None] = mapped_column(String(200))
    data_label: Mapped[str] = mapped_column(String(16), default=REAL)


class TrackAnomaly(Base):
    __tablename__ = "track_anomalies"
    id: Mapped[int] = mapped_column(primary_key=True)
    timestamp_start: Mapped[datetime] = mapped_column(DateTime)
    timestamp_end: Mapped[datetime] = mapped_column(DateTime)
    score: Mapped[float] = mapped_column(Float)
    threshold: Mapped[float] = mapped_column(Float)
    lat: Mapped[float | None] = mapped_column(Float)
    lon: Mapped[float | None] = mapped_column(Float)
    chainage_m: Mapped[float | None] = mapped_column(Float)
    location_confidence: Mapped[str] = mapped_column(String(10))
    model_version_id: Mapped[int] = mapped_column(ForeignKey("model_versions.id"))
    segment_id: Mapped[int | None] = mapped_column(ForeignKey("track_segments.id"))
    data_label: Mapped[str] = mapped_column(String(16), default=REAL)


class HistoricalIncident(Base):
    __tablename__ = "historical_incidents"
    __table_args__ = (Index("ix_incidents_year_type", "year", "event_type"),)
    id: Mapped[int] = mapped_column(primary_key=True)
    source_record_id: Mapped[str] = mapped_column(String(80), unique=True)
    event_date: Mapped[datetime] = mapped_column(DateTime)
    year: Mapped[int] = mapped_column(Integer)
    event_type: Mapped[str | None] = mapped_column(String(80))
    state: Mapped[str | None] = mapped_column(String(60))
    railroads: Mapped[str | None] = mapped_column(String(200))
    reports: Mapped[int] = mapped_column(Integer, default=1)
    total_damage: Mapped[float | None] = mapped_column(Float)
    killed: Mapped[float | None] = mapped_column(Float)
    injured: Mapped[float | None] = mapped_column(Float)
    cause_code: Mapped[str | None] = mapped_column(String(10))
    cause_group: Mapped[str | None] = mapped_column(String(60))
    train_speed: Mapped[float | None] = mapped_column(Float)
    lat: Mapped[float | None] = mapped_column(Float)
    lon: Mapped[float | None] = mapped_column(Float)
    data_label: Mapped[str] = mapped_column(String(16), default=REAL)


class SimulationRun(Base):
    __tablename__ = "simulation_runs"
    id: Mapped[int] = mapped_column(primary_key=True)
    scenario_id: Mapped[str] = mapped_column(String(10))
    name: Mapped[str] = mapped_column(String(200))
    seed: Mapped[int] = mapped_column(Integer)
    simulator_version: Mapped[str] = mapped_column(String(20))
    created_at: Mapped[datetime] = mapped_column(DateTime)
    steps: Mapped[int] = mapped_column(Integer)
    passed: Mapped[bool]
    line_json: Mapped[dict[str, Any]] = mapped_column(default=dict)
    data_label: Mapped[str] = mapped_column(String(16), default=SYNTHETIC)


class Train(Base):
    __tablename__ = "trains"
    id: Mapped[int] = mapped_column(primary_key=True)
    run_id: Mapped[int] = mapped_column(ForeignKey("simulation_runs.id"), index=True)
    scenario_id: Mapped[str] = mapped_column(String(10))
    train_code: Mapped[str] = mapped_column(String(30))
    length_m: Mapped[float] = mapped_column(Float)
    direction: Mapped[str] = mapped_column(String(4))
    state: Mapped[dict[str, Any]] = mapped_column(default=dict)
    data_label: Mapped[str] = mapped_column(String(16), default=SYNTHETIC)


class SimulatorSnapshot(Base):
    __tablename__ = "simulator_snapshots"
    id: Mapped[int] = mapped_column(primary_key=True)
    run_id: Mapped[int] = mapped_column(ForeignKey("simulation_runs.id"), index=True)
    scenario_id: Mapped[str] = mapped_column(String(10))
    t_s: Mapped[float] = mapped_column(Float)
    state_json: Mapped[dict[str, Any]] = mapped_column(default=dict)


class SafetyEventRow(Base):
    __tablename__ = "safety_events"
    id: Mapped[int] = mapped_column(primary_key=True)
    run_id: Mapped[int] = mapped_column(ForeignKey("simulation_runs.id"), index=True)
    event_key: Mapped[str] = mapped_column(String(40))
    scenario_id: Mapped[str] = mapped_column(String(10))
    rule_id: Mapped[str] = mapped_column(String(40))
    severity: Mapped[str] = mapped_column(String(10))
    message: Mapped[str] = mapped_column(Text)
    train_ids: Mapped[list[Any]] = mapped_column(default=list)
    section_id: Mapped[str | None] = mapped_column(String(20))
    signal_id: Mapped[str | None] = mapped_column(String(20))
    detected_at_s: Mapped[float] = mapped_column(Float)
    last_seen_at_s: Mapped[float] = mapped_column(Float)
    resolved_at_s: Mapped[float | None] = mapped_column(Float)
    status: Mapped[str] = mapped_column(String(15))
    evidence_json: Mapped[dict[str, Any]] = mapped_column(default=dict)
    data_label: Mapped[str] = mapped_column(String(16), default=SYNTHETIC)


class Alert(Base):
    __tablename__ = "alerts"
    __table_args__ = (Index("ix_alerts_status_severity", "status", "severity"),)
    id: Mapped[int] = mapped_column(primary_key=True)
    source_type: Mapped[str] = mapped_column(String(30))
    source_id: Mapped[str] = mapped_column(String(60))
    severity: Mapped[str] = mapped_column(String(10))
    title: Mapped[str] = mapped_column(String(300))
    detail: Mapped[dict[str, Any]] = mapped_column(default=dict)
    status: Mapped[str] = mapped_column(String(15), default="open")
    created_at: Mapped[datetime] = mapped_column(DateTime)
    acknowledged_at: Mapped[datetime | None] = mapped_column(DateTime)
    resolved_at: Mapped[datetime | None] = mapped_column(DateTime)
    data_label: Mapped[str] = mapped_column(String(16), default=REAL)
