"""Read queries. Routes stay thin: they validate input and call these functions."""

from collections.abc import Sequence
from datetime import datetime
from typing import Any

from sqlalchemy import Select, func, select
from sqlalchemy.orm import Session

from railguard.api.db.models import (
    Alert,
    Dataset,
    Equipment,
    HistoricalIncident,
    ModelPrediction,
    ModelVersion,
    SafetyEventRow,
    SensorReading,
    SimulationRun,
    SimulatorSnapshot,
    TrackAnomaly,
    TrackSegment,
    Train,
)


def page[T](session: Session, query: Select[T], limit: int, offset: int) -> tuple[list[T], int]:
    total = session.scalar(select(func.count()).select_from(query.order_by(None).subquery())) or 0
    items = list(session.scalars(query.limit(limit).offset(offset)))
    return items, int(total)


# --- equipment ------------------------------------------------------------------------


def list_equipment(session: Session) -> list[Equipment]:
    return list(session.scalars(select(Equipment).order_by(Equipment.code)))


def equipment_extras(session: Session, equipment: Equipment) -> dict[str, Any]:
    signals = session.scalars(
        select(SensorReading.signal_name)
        .where(SensorReading.equipment_id == equipment.id)
        .distinct()
        .order_by(SensorReading.signal_name)
    ).all()
    span = session.execute(
        select(func.min(SensorReading.timestamp), func.max(SensorReading.timestamp)).where(
            SensorReading.equipment_id == equipment.id
        )
    ).one()
    anomalies = session.execute(
        select(func.count(), func.max(ModelPrediction.timestamp_end)).where(
            ModelPrediction.entity_type == "equipment",
            ModelPrediction.entity_id == equipment.id,
        )
    ).one()
    dataset = session.get(Dataset, equipment.dataset_id) if equipment.dataset_id else None
    return {
        "signals": list(signals),
        "reading_start": span[0],
        "reading_end": span[1],
        "anomaly_count": int(anomalies[0] or 0),
        "latest_anomaly_at": anomalies[1],
        "dataset_name": dataset.name if dataset else None,
    }


def readings(
    session: Session,
    equipment_id: int,
    signal: str,
    start: datetime | None,
    end: datetime | None,
    limit: int,
) -> tuple[list[SensorReading], bool]:
    query = select(SensorReading).where(
        SensorReading.equipment_id == equipment_id, SensorReading.signal_name == signal
    )
    if start is not None:
        query = query.where(SensorReading.timestamp >= start)
    if end is not None:
        query = query.where(SensorReading.timestamp <= end)
    rows = list(session.scalars(query.order_by(SensorReading.timestamp).limit(limit + 1)))
    return rows[:limit], len(rows) > limit


def predictions(
    session: Session,
    entity_type: str,
    entity_id: int,
    start: datetime | None,
    end: datetime | None,
    model: str | None,
) -> list[tuple[ModelPrediction, str]]:
    query = (
        select(ModelPrediction, ModelVersion.model_name)
        .join(ModelVersion, ModelVersion.id == ModelPrediction.model_version_id)
        .where(ModelPrediction.entity_type == entity_type, ModelPrediction.entity_id == entity_id)
    )
    if start is not None:
        query = query.where(ModelPrediction.timestamp_end >= start)
    if end is not None:
        query = query.where(ModelPrediction.timestamp_start <= end)
    if model is not None:
        query = query.where(ModelVersion.model_name == model)
    rows = session.execute(query.order_by(ModelPrediction.timestamp_start)).all()
    return [(row[0], row[1]) for row in rows]


# --- track ----------------------------------------------------------------------------


def track_anomalies_query(
    confidence: Sequence[str] | None, min_score_ratio: float | None, data_label: str | None
) -> Select[TrackAnomaly]:
    query = select(TrackAnomaly)
    if confidence:
        query = query.where(TrackAnomaly.location_confidence.in_(list(confidence)))
    if min_score_ratio is not None:
        query = query.where(TrackAnomaly.score >= TrackAnomaly.threshold * min_score_ratio)
    if data_label:
        query = query.where(TrackAnomaly.data_label == data_label)
    return query.order_by(TrackAnomaly.score.desc(), TrackAnomaly.id)


def track_summary(session: Session) -> dict[str, Any]:
    by_conf = dict(
        session.execute(
            select(TrackAnomaly.location_confidence, func.count()).group_by(
                TrackAnomaly.location_confidence
            )
        ).all()
    )
    chain = session.execute(
        select(func.min(TrackAnomaly.chainage_m), func.max(TrackAnomaly.chainage_m))
    ).one()
    located = session.scalar(
        select(func.count()).where(TrackAnomaly.lat.is_not(None), TrackAnomaly.lon.is_not(None))
    )
    return {
        "total": sum(by_conf.values()),
        "by_confidence": {str(k): int(v) for k, v in sorted(by_conf.items())},
        "located": int(located or 0),
        "chainage_min_m": chain[0],
        "chainage_max_m": chain[1],
    }


def track_segments(session: Session, route_id: str | None = None) -> list[dict[str, Any]]:
    """Segments that hold at least one anomaly, by route and chainage, with counts."""
    ratio = TrackAnomaly.score / TrackAnomaly.threshold
    query = (
        select(TrackSegment, func.count(TrackAnomaly.id), func.max(ratio))
        .join(TrackAnomaly, TrackAnomaly.segment_id == TrackSegment.id)
        .group_by(TrackSegment.id)
        .order_by(TrackSegment.route_id, TrackSegment.start_chainage_m)
    )
    if route_id:
        query = query.where(TrackSegment.route_id == route_id)
    return [
        {
            "id": segment.id,
            "route_id": segment.route_id,
            "segment_key": segment.segment_key,
            "start_chainage_m": segment.start_chainage_m,
            "end_chainage_m": segment.end_chainage_m,
            "lat": segment.lat,
            "lon": segment.lon,
            "location_note": segment.location_note,
            "data_label": segment.data_label,
            "anomalies": int(count),
            "max_score_ratio": float(peak),
        }
        for segment, count, peak in session.execute(query).all()
    ]


# --- incidents ------------------------------------------------------------------------


def incident_filters(
    query: Select[Any],
    year_from: int | None,
    year_to: int | None,
    event_type: str | None,
    state: str | None,
) -> Select[Any]:
    if year_from is not None:
        query = query.where(HistoricalIncident.year >= year_from)
    if year_to is not None:
        query = query.where(HistoricalIncident.year <= year_to)
    if event_type:
        query = query.where(HistoricalIncident.event_type == event_type)
    if state:
        query = query.where(HistoricalIncident.state == state.upper())
    return query


def _grouped(
    session: Session, column: Any, base: Select[Any], top: int | None = None
) -> list[dict[str, Any]]:
    sub = base.subquery()
    key = sub.c[column.key]
    query = select(key, func.count()).group_by(key).order_by(func.count().desc(), key)
    rows = [(("Unknown" if k is None else str(k)), int(n)) for k, n in session.execute(query).all()]
    if top is not None and len(rows) > top:
        rows = [*rows[:top], ("Other", sum(n for _, n in rows[top:]))]
    return [{"key": k, "count": n} for k, n in rows]


def incident_summary(
    session: Session,
    year_from: int | None,
    year_to: int | None,
    event_type: str | None,
    state: str | None,
) -> dict[str, Any]:
    base = incident_filters(select(HistoricalIncident), year_from, year_to, event_type, state)
    sub = base.subquery()
    totals = session.execute(
        select(
            func.count(),
            func.coalesce(func.sum(sub.c.reports), 0),
            func.min(sub.c.year),
            func.max(sub.c.year),
            func.coalesce(func.sum(sub.c.total_damage), 0.0),
            func.coalesce(func.sum(sub.c.killed), 0.0),
            func.coalesce(func.sum(sub.c.injured), 0.0),
        )
    ).one()
    by_year = _grouped(session, HistoricalIncident.year, base)
    by_year.sort(key=lambda row: row["key"])
    labels = session.scalars(select(sub.c.data_label).distinct()).all()
    return {
        "accidents": int(totals[0]),
        "reports": int(totals[1]),
        "year_min": totals[2],
        "year_max": totals[3],
        "by_year": by_year,
        "by_type": _grouped(session, HistoricalIncident.event_type, base),
        "by_state_top": _grouped(session, HistoricalIncident.state, base, top=10),
        "by_cause_group": _grouped(session, HistoricalIncident.cause_group, base),
        "damage_usd_nominal_total": float(totals[4]),
        "killed_total": float(totals[5]),
        "injured_total": float(totals[6]),
        "data_labels": sorted(str(x) for x in labels),
    }


# --- simulator ------------------------------------------------------------------------


def latest_run_ids(session: Session) -> dict[str, int]:
    rows = session.execute(
        select(SimulationRun.scenario_id, func.max(SimulationRun.id)).group_by(
            SimulationRun.scenario_id
        )
    ).all()
    return {str(k): int(v) for k, v in rows}


def run_extras(session: Session, run: SimulationRun) -> dict[str, Any]:
    rules = session.scalars(
        select(SafetyEventRow.rule_id).where(SafetyEventRow.run_id == run.id).distinct()
    ).all()
    count = session.scalar(select(func.count()).where(SafetyEventRow.run_id == run.id))
    return {"events": int(count or 0), "rules_fired": sorted(rules)}


def latest_run(session: Session) -> SimulationRun | None:
    return session.scalar(select(SimulationRun).order_by(SimulationRun.id.desc()).limit(1))


def trains(session: Session, run_id: int) -> list[Train]:
    return list(
        session.scalars(select(Train).where(Train.run_id == run_id).order_by(Train.train_code))
    )


def snapshots(
    session: Session, run_id: int, from_s: float | None, to_s: float | None, stride: int
) -> list[SimulatorSnapshot]:
    query = select(SimulatorSnapshot).where(SimulatorSnapshot.run_id == run_id)
    if from_s is not None:
        query = query.where(SimulatorSnapshot.t_s >= from_s)
    if to_s is not None:
        query = query.where(SimulatorSnapshot.t_s <= to_s)
    rows = list(session.scalars(query.order_by(SimulatorSnapshot.t_s)))
    if stride <= 1 or not rows:
        return rows
    picked = rows[::stride]
    if picked[-1] is not rows[-1]:
        picked.append(rows[-1])
    return picked


def safety_events_query(
    run_id: int | None,
    scenario_id: str | None,
    severity: str | None,
    status: str | None,
    rule_id: str | None,
) -> Select[SafetyEventRow]:
    query = select(SafetyEventRow)
    if run_id is not None:
        query = query.where(SafetyEventRow.run_id == run_id)
    if scenario_id:
        query = query.where(SafetyEventRow.scenario_id == scenario_id.upper())
    if severity:
        query = query.where(SafetyEventRow.severity == severity)
    if status:
        query = query.where(SafetyEventRow.status == status)
    if rule_id:
        query = query.where(SafetyEventRow.rule_id == rule_id)
    return query.order_by(
        SafetyEventRow.run_id.desc(), SafetyEventRow.detected_at_s, SafetyEventRow.id
    )


# --- alerts and models ----------------------------------------------------------------


def alerts_query(
    source_type: str | None,
    severity: str | None,
    status: str | None,
    data_label: str | None,
    since: datetime | None,
) -> Select[Alert]:
    query = select(Alert)
    if source_type:
        query = query.where(Alert.source_type == source_type)
    if severity:
        query = query.where(Alert.severity == severity)
    if status:
        query = query.where(Alert.status == status)
    if data_label:
        query = query.where(Alert.data_label == data_label)
    if since is not None:
        query = query.where(Alert.created_at >= since)
    return query.order_by(Alert.created_at.desc(), Alert.id.desc())


def count_by(session: Session, column: Any, *where: Any) -> dict[str, int]:
    query = select(column, func.count()).group_by(column)
    for clause in where:
        query = query.where(clause)
    return {str(k): int(v) for k, v in session.execute(query).all()}


def models_with_counts(session: Session) -> list[tuple[ModelVersion, int]]:
    counts = dict(
        session.execute(
            select(ModelPrediction.model_version_id, func.count()).group_by(
                ModelPrediction.model_version_id
            )
        ).all()
    )
    track = dict(
        session.execute(
            select(TrackAnomaly.model_version_id, func.count()).group_by(
                TrackAnomaly.model_version_id
            )
        ).all()
    )
    models = session.scalars(
        select(ModelVersion).order_by(ModelVersion.model_name, ModelVersion.version)
    )
    return [(m, int(counts.get(m.id, 0)) + int(track.get(m.id, 0))) for m in models]


def score_distribution(
    session: Session, model_version_id: int, bins: int = 10, period: str = "month"
) -> dict[str, Any]:
    """Distribution of score / threshold over a model's stored episodes, plus a summary per
    period so a shift in scores over time is visible. Equipment and track episodes count."""
    rows: list[tuple[datetime, float, float]] = []
    for table in (ModelPrediction, TrackAnomaly):
        rows += [
            (start, float(score), float(threshold))
            for start, score, threshold in session.execute(
                select(table.timestamp_start, table.score, table.threshold).where(
                    table.model_version_id == model_version_id
                )
            ).all()
        ]
    ratios = [score / threshold for _, score, threshold in rows if threshold > 0]
    histogram: list[dict[str, float | int]] = []
    if ratios:
        low, high = min(ratios), max(ratios)
        if high == low:
            high = low + 1e-9
        width = (high - low) / bins
        counts = [0] * bins
        for value in ratios:
            counts[min(int((value - low) / width), bins - 1)] += 1
        histogram = [
            {"lower": low + i * width, "upper": low + (i + 1) * width, "count": counts[i]}
            for i in range(bins)
        ]
    by_period: dict[str, list[float]] = {}
    for start, score, threshold in sorted(rows):
        if threshold <= 0:
            continue
        if period == "week":
            year, week, _ = start.isocalendar()
            key = f"{year}-W{week:02d}"
        else:
            key = start.strftime("%Y-%m")
        by_period.setdefault(key, []).append(score / threshold)
    periods = []
    for key, values in by_period.items():
        ordered = sorted(values)
        middle = len(ordered) // 2
        median = (
            ordered[middle] if len(ordered) % 2 else (ordered[middle - 1] + ordered[middle]) / 2
        )
        periods.append(
            {
                "period": key,
                "episodes": len(values),
                "median_ratio": median,
                "max_ratio": ordered[-1],
            }
        )
    return {
        "model_version_id": model_version_id,
        "episodes": len(ratios),
        "bins": histogram,
        "by_period": periods,
        "period": period,
    }


def table_count(session: Session, model: Any) -> int:
    return int(session.scalar(select(func.count()).select_from(model)) or 0)


def labels_by_table(session: Session) -> dict[str, list[str]]:
    out: dict[str, list[str]] = {}
    for name, model in (
        ("equipment", Equipment),
        ("track_anomalies", TrackAnomaly),
        ("historical_incidents", HistoricalIncident),
        ("simulation_runs", SimulationRun),
        ("alerts", Alert),
    ):
        out[name] = sorted(str(x) for x in session.scalars(select(model.data_label).distinct()))
    return out
