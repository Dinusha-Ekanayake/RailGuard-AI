"""Fill the database from project outputs (real mode) or from a generator (demo mode).

Real mode reads only files the pipelines already produced: the MetroPT-3 CSV, the
experiment score files, the FRA accident extract and the metrics files. Nothing is
invented in real mode; a missing input is skipped and reported. Demo mode writes clearly
labelled synthetic records so the dashboard can be explored without the raw datasets.
"""

import json
import logging
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
from sqlalchemy import insert, select
from sqlalchemy.orm import Session

from railguard.api.db.models import (
    REAL,
    SYNTHETIC,
    Alert,
    Dataset,
    Equipment,
    HistoricalIncident,
    ModelPrediction,
    ModelVersion,
    SensorReading,
    TrackAnomaly,
    TrackSegment,
)
from railguard.api.services.simulator import ScenarioLibrary, run_and_store
from railguard.evaluation.alerts import alert_episodes
from railguard.fra.analysis import cause_group

_logger = logging.getLogger(__name__)

METROPT_ANALOG = {
    "TP2": "bar",
    "TP3": "bar",
    "H1": "bar",
    "DV_pressure": "bar",
    "Reservoirs": "bar",
    "Oil_temperature": "degC",
    "Motor_current": "A",
}
METROPT_DIGITAL = ("COMP", "DV_eletric", "Towers", "MPG", "LPS", "Pressure_switch", "Oil_level")
EQUIPMENT_MODEL_TASK = "Equipment anomaly detection (MetroPT-3 APU compressor)"
TRACK_MODEL_TASK = "Track vibration anomaly exploration (unlabelled)"
LIMITATION_EQUIPMENT = (
    "Unsupervised score with a threshold frozen on validation data. An anomaly is a "
    "deviation from normal behaviour, not a diagnosed fault. Four leak reports only."
)
SEGMENT_LENGTH_M = 1000.0
TRACK_ROUTE = "madrid-barcelona-test"
DEMO_ROUTE = "demo-route"
LIMITATION_TRACK = (
    "Unlabelled data: an anomaly is an unusual vibration pattern, not an inspected track "
    "defect. Location comes from GPS with a stated confidence."
)


@dataclass
class IngestReport:
    loaded: dict[str, int] = field(default_factory=dict)
    skipped: dict[str, str] = field(default_factory=dict)

    def add(self, name: str, rows: int) -> None:
        self.loaded[name] = self.loaded.get(name, 0) + rows

    def to_dict(self) -> dict[str, Any]:
        return {"loaded": dict(sorted(self.loaded.items())), "skipped": self.skipped}


def get_or_create_dataset(session: Session, name: str, **values: Any) -> Dataset:
    found = session.scalar(select(Dataset).where(Dataset.name == name))
    if found is not None:
        return found
    dataset = Dataset(name=name, **values)
    session.add(dataset)
    session.flush()
    return dataset


def get_or_create_model(
    session: Session, model_name: str, version: str, created: datetime, **values: Any
) -> ModelVersion:
    found = session.scalar(
        select(ModelVersion).where(
            ModelVersion.model_name == model_name, ModelVersion.version == version
        )
    )
    if found is not None:
        return found
    model = ModelVersion(model_name=model_name, version=version, created_at=created, **values)
    session.add(model)
    session.flush()
    return model


def severity_for(score: float, threshold: float) -> str:
    """Alert severity from how far the peak score is above the threshold."""
    if threshold > 0 and score >= 2 * threshold:
        return "high"
    return "medium"


def _ts(value: pd.Timestamp) -> datetime:
    return pd.Timestamp(value).to_pydatetime().replace(tzinfo=None)


# --- equipment (MetroPT-3) -------------------------------------------------------------


def add_metropt_equipment(session: Session, dataset: Dataset, label: str = REAL) -> Equipment:
    found = session.scalar(select(Equipment).where(Equipment.code == "APU-01"))
    if found is not None:
        return found
    equipment = Equipment(
        code="APU-01",
        name="APU air compressor (MetroPT-3)",
        type="air_compressor",
        dataset_id=dataset.id,
        description="Air production unit of one metro train, 2020 recordings from MetroPT-3.",
        data_label=label,
    )
    session.add(equipment)
    session.flush()
    return equipment


def resample_readings(df: pd.DataFrame, interval: str) -> pd.DataFrame:
    """Long table of per-interval means (analog) and duty fractions (digital)."""
    signals = [c for c in (*METROPT_ANALOG, *METROPT_DIGITAL) if c in df.columns]
    frame = df.set_index("timestamp")[signals].sort_index()
    means = frame.resample(interval).mean().dropna(how="all")
    long = means.reset_index().melt(id_vars="timestamp", var_name="signal_name", value_name="value")
    return long.dropna(subset=["value"])


def store_readings(session: Session, equipment: Equipment, long: pd.DataFrame) -> int:
    units = {**METROPT_ANALOG, **dict.fromkeys(METROPT_DIGITAL, "duty")}
    rows = [
        {
            "equipment_id": equipment.id,
            "timestamp": _ts(ts),
            "signal_name": str(signal),
            "value": float(value),
            "unit": units.get(str(signal)),
            "quality_flag": "ok",
        }
        for ts, signal, value in zip(
            long["timestamp"], long["signal_name"], long["value"], strict=True
        )
    ]
    if rows:
        session.execute(insert(SensorReading), rows)
    return len(rows)


def ingest_metropt(
    session: Session, csv_path: Path, sha256: str | None, interval: str, report: IngestReport
) -> Equipment | None:
    if not csv_path.exists():
        report.skipped["metropt_readings"] = f"{csv_path} not found"
        return None
    from railguard.data.metropt3 import load_metropt3

    df, metadata = load_metropt3(csv_path, sha256)
    dataset = get_or_create_dataset(
        session,
        "MetroPT-3",
        source_uri="https://archive.ics.uci.edu/dataset/791/metropt%2B3%2B",
        checksum=metadata.sha256,
        licence="CC BY 4.0",
        notes=f"Readings stored as {interval} means; raw sampling 10 s.",
    )
    equipment = add_metropt_equipment(session, dataset)
    report.add(
        "sensor_readings", store_readings(session, equipment, resample_readings(df, interval))
    )
    report.add("equipment", 1)
    return equipment


def ingest_equipment_scores(
    session: Session,
    equipment: Equipment,
    scores_csv: Path,
    metrics_json: Path,
    merge_gap: str,
    report: IngestReport,
    variant: str = "all",
) -> None:
    """Equipment anomaly episodes from experiment 002 scores at each model's frozen threshold."""
    if not scores_csv.exists() or not metrics_json.exists():
        report.skipped["equipment_anomalies"] = f"{scores_csv} or {metrics_json} not found"
        return
    metrics = json.loads(metrics_json.read_text(encoding="utf-8"))
    created = datetime.fromtimestamp(metrics_json.stat().st_mtime).replace(microsecond=0)
    scores = pd.read_csv(scores_csv, parse_dates=["timestamp"])
    for run in metrics["runs"]:
        if run["variant"] != variant:
            continue
        name = {"E0": "E0_robust_z", "E1": "E1_isolation_forest"}.get(run["model"], run["model"])
        threshold = float(run["threshold"])
        summary = {
            split: {
                "alert_episodes": evaluation["alert_episodes"],
                "detected": evaluation["metrics"]["detected"],
                "events": len(evaluation["metrics"]["events"]),
                "outside_per_hour": evaluation["metrics"]["outside_per_hour"],
            }
            for split, evaluation in run["splits"].items()
        }
        model = get_or_create_model(
            session,
            f"{name}/{variant}",
            "exp002",
            created,
            task=EQUIPMENT_MODEL_TASK,
            artifact_uri=str(metrics_json),
            metrics_json={"threshold": threshold, "splits": summary},
            status="evaluated",
            limitations=LIMITATION_EQUIPMENT,
        )
        report.add("model_versions", 1)
        rows = scores[(scores["model"] == run["model"]) & (scores["variant"] == variant)]
        rows = rows.drop_duplicates("timestamp").set_index("timestamp").sort_index()
        episodes = alert_episodes(
            rows["score"], threshold, pd.Timedelta(merge_gap), rows["segment_id"]
        )
        for episode in episodes:
            split = str(rows.at[episode.start, "split"])
            prediction = ModelPrediction(
                model_version_id=model.id,
                entity_type="equipment",
                entity_id=equipment.id,
                timestamp_start=_ts(episode.start),
                timestamp_end=_ts(episode.end),
                score=episode.peak_score,
                threshold=threshold,
                explanation_json={"split": split, "variant": variant},
                data_label=REAL,
            )
            session.add(prediction)
            session.flush()
            session.add(equipment_alert(prediction, equipment, name, REAL))
        report.add("model_predictions", len(episodes))


def equipment_alert(
    prediction: ModelPrediction, equipment: Equipment, model_name: str, label: str
) -> Alert:
    ratio = prediction.score / prediction.threshold if prediction.threshold else None
    return Alert(
        source_type="equipment_anomaly",
        source_id=f"prediction:{prediction.id}",
        severity=severity_for(prediction.score, prediction.threshold),
        title=f"Anomaly detected on {equipment.code} ({model_name})",
        detail={
            "equipment_id": equipment.id,
            "prediction_id": prediction.id,
            "score": round(prediction.score, 6),
            "threshold": round(prediction.threshold, 6),
            "score_to_threshold": None if ratio is None else round(ratio, 3),
            "window_start": prediction.timestamp_start.isoformat(),
            "window_end": prediction.timestamp_end.isoformat(),
        },
        status="open",
        created_at=prediction.timestamp_end,
        data_label=label,
    )


# --- track (experiment 003) ------------------------------------------------------------


def ingest_track(
    session: Session,
    scores_csv: Path,
    metrics_json: Path,
    model: str,
    merge_gap: str,
    report: IngestReport,
) -> None:
    if not scores_csv.exists() or not metrics_json.exists():
        report.skipped["track_anomalies"] = f"{scores_csv} or {metrics_json} not found"
        return
    metrics = json.loads(metrics_json.read_text(encoding="utf-8"))
    created = datetime.fromtimestamp(metrics_json.stat().st_mtime).replace(microsecond=0)
    get_or_create_dataset(
        session,
        "Train track environmental (Zenodo 17607068)",
        source_uri="https://zenodo.org/records/17607068",
        licence="CC BY 4.0",
        notes="Unlabelled vibration and GPS recordings.",
    )
    frame = pd.read_csv(scores_csv, index_col=0, parse_dates=[0])
    frame.index.name = "timestamp"
    frame = frame[~frame.index.duplicated()].sort_index()
    for name, info in metrics["models"].items():
        threshold = float(info["threshold"])
        version = get_or_create_model(
            session,
            f"track/{name}",
            "exp003",
            created,
            task=TRACK_MODEL_TASK,
            artifact_uri=str(metrics_json),
            metrics_json={
                "threshold": threshold,
                "density": info.get("density", {}),
                "split_half": info.get("split_half", {}),
            },
            status="exploratory",
            limitations=LIMITATION_TRACK,
        )
        report.add("model_versions", 1)
        if name != model:
            continue
        episodes = alert_episodes(
            frame[name], threshold, pd.Timedelta(merge_gap), frame["segment_id"]
        )
        for episode in episodes:
            window = frame.loc[episode.start : episode.end, name]
            peak = frame.loc[window.idxmax()]
            anomaly = TrackAnomaly(
                timestamp_start=_ts(episode.start),
                timestamp_end=_ts(episode.end),
                score=episode.peak_score,
                threshold=threshold,
                lat=_float(peak.get("lat")),
                lon=_float(peak.get("lon")),
                chainage_m=_float(peak.get("chainage_m")),
                location_confidence=str(peak.get("location_confidence", "none")),
                model_version_id=version.id,
                data_label=REAL,
            )
            session.add(anomaly)
            session.flush()
            assign_segment(session, anomaly, TRACK_ROUTE)
            session.add(track_alert(anomaly, REAL))
        report.add("track_anomalies", len(episodes))


def _float(value: Any) -> float | None:
    try:
        number = float(value)
    except (TypeError, ValueError):
        return None
    return None if np.isnan(number) else number


def segment_key(chainage_m: float, length_m: float = SEGMENT_LENGTH_M) -> str:
    """Key of the chainage band that holds ``chainage_m``: ``km-0042`` for 42,000-42,999 m."""
    if not np.isfinite(chainage_m) or chainage_m < 0:
        raise ValueError(f"chainage must be a finite, non-negative distance, got {chainage_m}")
    return f"km-{int(chainage_m // length_m):04d}"


def assign_segment(
    session: Session,
    anomaly: TrackAnomaly,
    route_id: str,
    length_m: float = SEGMENT_LENGTH_M,
) -> TrackSegment | None:
    """Link the anomaly to its route segment, creating the segment on first use.

    The segment's position is the first located anomaly seen in it, stored with the note
    that it is a sample point, not a surveyed geometry.
    """
    if anomaly.chainage_m is None or anomaly.chainage_m < 0:
        return None
    key = segment_key(anomaly.chainage_m, length_m)
    segment = session.scalar(
        select(TrackSegment).where(
            TrackSegment.route_id == route_id, TrackSegment.segment_key == key
        )
    )
    if segment is None:
        start = (anomaly.chainage_m // length_m) * length_m
        segment = TrackSegment(
            route_id=route_id,
            segment_key=key,
            start_chainage_m=start,
            end_chainage_m=start + length_m,
            data_label=anomaly.data_label,
        )
        session.add(segment)
    if segment.lat is None and anomaly.lat is not None and anomaly.lon is not None:
        segment.lat, segment.lon = anomaly.lat, anomaly.lon
        segment.location_note = (
            f"GPS of an anomaly in this band ({anomaly.location_confidence} confidence)"
        )
    session.flush()
    anomaly.segment_id = segment.id
    return segment


def track_alert(anomaly: TrackAnomaly, label: str) -> Alert:
    where = (
        f"chainage {anomaly.chainage_m:,.0f} m"
        if anomaly.chainage_m is not None
        else "location unknown"
    )
    return Alert(
        source_type="track_anomaly",
        source_id=f"track:{anomaly.id}",
        severity=severity_for(anomaly.score, anomaly.threshold),
        title=f"Track vibration anomaly detected, {where} (location confidence "
        f"{anomaly.location_confidence})",
        detail={
            "track_anomaly_id": anomaly.id,
            "score": round(anomaly.score, 6),
            "threshold": round(anomaly.threshold, 6),
            "lat": anomaly.lat,
            "lon": anomaly.lon,
            "note": "unlabelled data; not an inspected defect",
        },
        status="open",
        created_at=anomaly.timestamp_end,
        data_label=label,
    )


# --- historical incidents (FRA Form 54) ------------------------------------------------


def incidents_from_frame(accidents: pd.DataFrame, label: str) -> list[dict[str, Any]]:
    def col(name: str) -> pd.Series:
        if name in accidents.columns:
            return accidents[name]
        return pd.Series([None] * len(accidents), index=accidents.index, dtype="object")

    state = col("state_abbreviation").where(col("state_abbreviation").notna(), col("state"))
    rows: list[dict[str, Any]] = []
    for i, (acc_id, date, year) in enumerate(
        zip(accidents["accident_id"], accidents["date"], accidents["year"], strict=True)
    ):
        code = _text(col("cause_code").iloc[i])
        rows.append(
            {
                "source_record_id": str(acc_id),
                "event_date": _ts(pd.Timestamp(date)),
                "year": int(year),
                "event_type": _text(col("accident_type").iloc[i]),
                "state": _text(state.iloc[i]),
                "railroads": _text(col("railroads").iloc[i]),
                "reports": int(_float(col("reports").iloc[i]) or 1),
                "total_damage": _float(col("total_damage").iloc[i]),
                "killed": _float(col("killed").iloc[i]),
                "injured": _float(col("injured").iloc[i]),
                "cause_code": code,
                "cause_group": cause_group(code) if code else None,
                "train_speed": _float(col("train_speed").iloc[i]),
                "lat": _float(col("lat").iloc[i]),
                "lon": _float(col("lon").iloc[i]),
                "data_label": label,
            }
        )
    return rows


def _text(value: Any) -> str | None:
    if value is None or (isinstance(value, float) and np.isnan(value)) or value is pd.NA:
        return None
    text = str(value).strip()
    return text or None


def ingest_fra(session: Session, parquet: Path, report: IngestReport) -> None:
    if not parquet.exists():
        report.skipped["historical_incidents"] = f"{parquet} not found"
        return
    get_or_create_dataset(
        session,
        "FRA Form 54",
        source_uri="https://data.transportation.gov/Railroads/Rail-Equipment-Accident-Incident-Data-Form-54-/85tf-25kj",
        licence="US Government Works",
        notes="Deduplicated to one row per accident by scripts/run_fra_analysis.py.",
    )
    rows = incidents_from_frame(pd.read_parquet(parquet), REAL)
    if rows:
        session.execute(insert(HistoricalIncident), rows)
    report.add("historical_incidents", len(rows))


# --- simulator ------------------------------------------------------------------------


def run_all_scenarios(session: Session, library: ScenarioLibrary, report: IngestReport) -> None:
    get_or_create_dataset(
        session,
        "Synthetic simulator",
        source_uri="configs/scenarios",
        licence="MIT",
        notes="Synthetic scenarios S01-S10; not operational evidence.",
        data_label=SYNTHETIC,
    )
    for scenario_id in sorted(library.scenarios):
        run_and_store(session, library, scenario_id)
        report.add("simulation_runs", 1)


# --- demo mode --------------------------------------------------------------------------


def seed_demo(session: Session, report: IngestReport, seed: int = 7) -> None:
    """Synthetic equipment, readings, anomalies, track anomalies and incidents (all labelled)."""
    rng = np.random.default_rng(seed)
    start = datetime(2026, 1, 5)
    dataset = get_or_create_dataset(
        session,
        "Demo generator",
        source_uri="railguard.api.services.ingest.seed_demo",
        notes=f"Synthetic demo data, seed {seed}. Not derived from any real dataset.",
        data_label=SYNTHETIC,
    )
    model = get_or_create_model(
        session,
        "demo/robust_z",
        "demo",
        start,
        task="Demo anomaly score on synthetic signals",
        metrics_json={"threshold": 4.0},
        status="demo",
        limitations="Synthetic demo model; its scores mean nothing about real equipment.",
        data_label=SYNTHETIC,
    )
    track_model = get_or_create_model(
        session,
        "demo/track_robust_z",
        "demo",
        start,
        task="Demo track anomaly score on synthetic positions",
        metrics_json={"threshold": 3.5},
        status="demo",
        limitations="Synthetic demo model.",
        data_label=SYNTHETIC,
    )
    report.add("model_versions", 2)
    hours = 24 * 14
    times = [start + timedelta(minutes=30 * i) for i in range(hours * 2)]
    for unit in range(3):
        equipment = Equipment(
            code=f"DEMO-APU-{unit + 1:02d}",
            name=f"Demo compressor {unit + 1}",
            type="air_compressor",
            dataset_id=dataset.id,
            description="Synthetic unit for exploring the dashboard.",
            data_label=SYNTHETIC,
        )
        session.add(equipment)
        session.flush()
        report.add("equipment", 1)
        phase = rng.uniform(0, 2 * np.pi)
        t = np.arange(len(times))
        daily = np.sin(2 * np.pi * t / 48 + phase)
        signals = {
            "TP2": 8.5 + 0.4 * daily + rng.normal(0, 0.08, len(t)),
            "Oil_temperature": 62 + 4 * daily + rng.normal(0, 0.6, len(t)),
            "Motor_current": 4.2 + 0.5 * daily + rng.normal(0, 0.15, len(t)),
        }
        drift_at = int(rng.integers(len(t) // 3, len(t) - 60))
        if unit != 2:
            signals["Oil_temperature"][drift_at : drift_at + 30] += np.linspace(0, 25, 30)
            signals["TP2"][drift_at : drift_at + 30] -= np.linspace(0, 1.2, 30)
        units = {"TP2": "bar", "Oil_temperature": "degC", "Motor_current": "A"}
        rows = [
            {
                "equipment_id": equipment.id,
                "timestamp": times[i],
                "signal_name": name,
                "value": float(values[i]),
                "unit": units[name],
                "quality_flag": "ok",
            }
            for name, values in signals.items()
            for i in range(len(t))
        ]
        session.execute(insert(SensorReading), rows)
        report.add("sensor_readings", len(rows))
        oil = signals["Oil_temperature"]
        median = float(np.median(oil))
        mad = float(np.median(np.abs(oil - median))) * 1.4826 or 1.0
        z = pd.Series(np.abs(oil - median) / mad, index=pd.DatetimeIndex(times))
        episodes = alert_episodes(z, 4.0, pd.Timedelta("2h"), pd.Series(0, index=z.index))
        for episode in episodes:
            prediction = ModelPrediction(
                model_version_id=model.id,
                entity_type="equipment",
                entity_id=equipment.id,
                timestamp_start=_ts(episode.start),
                timestamp_end=_ts(episode.end),
                score=episode.peak_score,
                threshold=4.0,
                explanation_json={"top_signal": "Oil_temperature", "demo": True},
                data_label=SYNTHETIC,
            )
            session.add(prediction)
            session.flush()
            session.add(equipment_alert(prediction, equipment, "demo/robust_z", SYNTHETIC))
            report.add("model_predictions", 1)
    for _ in range(12):
        chainage = float(rng.uniform(0, 42_000))
        score = float(rng.uniform(3.6, 9.0))
        confidence = str(rng.choice(["high", "high", "medium", "low", "none"]))
        located = confidence != "none"
        at = start + timedelta(hours=float(rng.uniform(0, hours)))
        anomaly = TrackAnomaly(
            timestamp_start=at,
            timestamp_end=at + timedelta(seconds=int(rng.integers(2, 20))),
            score=score,
            threshold=3.5,
            lat=6.9 + chainage / 111_000 if located else None,
            lon=79.86 + chainage / 200_000 if located else None,
            chainage_m=chainage if located else None,
            location_confidence=confidence,
            model_version_id=track_model.id,
            data_label=SYNTHETIC,
        )
        session.add(anomaly)
        session.flush()
        assign_segment(session, anomaly, DEMO_ROUTE)
        session.add(track_alert(anomaly, SYNTHETIC))
        report.add("track_anomalies", 1)
    types = [
        "Derailment",
        "Side collision",
        "Rear end collision",
        "Highway-rail crossing",
        "Other impacts",
    ]
    codes = ["T110", "T207", "S001", "H302", "E46C", "M405", "H702"]
    states = ["TX", "IL", "CA", "PA", "OH", "GA", "NE"]
    incidents = []
    for i in range(400):
        year = int(rng.integers(2015, 2026))
        date = datetime(year, int(rng.integers(1, 13)), int(rng.integers(1, 28)))
        code = str(rng.choice(codes))
        incidents.append(
            {
                "source_record_id": f"DEMO-{i:05d}",
                "event_date": date,
                "year": year,
                "event_type": str(rng.choice(types, p=[0.55, 0.1, 0.05, 0.2, 0.1])),
                "state": str(rng.choice(states)),
                "railroads": "DEMO",
                "reports": 1,
                "total_damage": float(rng.lognormal(11.5, 1.2)),
                "killed": float(rng.random() < 0.03),
                "injured": float(rng.poisson(0.2)),
                "cause_code": code,
                "cause_group": cause_group(code),
                "train_speed": float(rng.uniform(2, 60)),
                "lat": None,
                "lon": None,
                "data_label": SYNTHETIC,
            }
        )
    session.execute(insert(HistoricalIncident), incidents)
    report.add("historical_incidents", len(incidents))
