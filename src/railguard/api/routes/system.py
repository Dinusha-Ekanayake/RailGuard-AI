from datetime import datetime
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query

from railguard.api import API_VERSION
from railguard.api import repositories as repo
from railguard.api.db.models import (
    Alert,
    Dataset,
    Equipment,
    HistoricalIncident,
    ModelPrediction,
    ModelVersion,
    SimulationRun,
    TrackAnomaly,
)
from railguard.api.db.session import Database
from railguard.api.deps import SessionDep, get_database
from railguard.api.schemas import (
    AlertOut,
    DatasetOut,
    HealthOut,
    ModelVersionOut,
    OverviewOut,
    Page,
    ScoreDistributionOut,
)

NOTICE = "Research prototype. Not a railway control, signalling or safety system."
router = APIRouter(tags=["system"])


@router.get("/health", response_model=HealthOut)
def health(database: Annotated[Database, Depends(get_database)]) -> HealthOut:
    ok = database.ping()
    return HealthOut(
        status="ok" if ok else "degraded",
        database="ok" if ok else "unavailable",
        version=API_VERSION,
        notice=NOTICE,
    )


@router.get("/overview", response_model=OverviewOut)
def overview(session: SessionDep) -> OverviewOut:
    latest = session.scalars(repo.alerts_query(None, None, "open", None, None).limit(5)).all()
    return OverviewOut(
        equipment=repo.table_count(session, Equipment),
        equipment_anomalies=repo.table_count(session, ModelPrediction),
        track_anomalies=repo.table_count(session, TrackAnomaly),
        historical_incidents=repo.table_count(session, HistoricalIncident),
        simulation_runs=repo.table_count(session, SimulationRun),
        open_alerts=sum(repo.count_by(session, Alert.status, Alert.status == "open").values()),
        open_alerts_by_severity=repo.count_by(session, Alert.severity, Alert.status == "open"),
        open_alerts_by_source=repo.count_by(session, Alert.source_type, Alert.status == "open"),
        latest_alerts=[AlertOut.model_validate(a) for a in latest],
        data_labels=repo.labels_by_table(session),
        notice=NOTICE,
    )


@router.get("/datasets", response_model=list[DatasetOut])
def datasets(session: SessionDep) -> list[Dataset]:
    from sqlalchemy import select

    return list(session.scalars(select(Dataset).order_by(Dataset.name)))


@router.get("/models", response_model=list[ModelVersionOut])
def models(session: SessionDep) -> list[ModelVersionOut]:
    out = []
    for model, count in repo.models_with_counts(session):
        item = ModelVersionOut.model_validate(model)
        item.predictions = count
        out.append(item)
    return out


@router.get("/models/{model_id}/scores", response_model=ScoreDistributionOut)
def model_scores(
    session: SessionDep,
    model_id: int,
    bins: Annotated[int, Query(ge=2, le=50)] = 10,
    period: Annotated[str, Query(pattern="^(month|week)$")] = "month",
) -> ScoreDistributionOut:
    if session.get(ModelVersion, model_id) is None:
        raise HTTPException(status_code=404, detail=f"model version {model_id} not found")
    return ScoreDistributionOut(
        **repo.score_distribution(session, model_id, bins, period),
        notice="Score divided by the frozen threshold. A change over time is a prompt to "
        "check the data, not evidence of a fault.",
    )


@router.get("/alerts", response_model=Page[AlertOut])
def alerts(
    session: SessionDep,
    source_type: str | None = None,
    severity: str | None = None,
    status: str | None = None,
    data_label: str | None = None,
    since: datetime | None = None,
    limit: Annotated[int, Query(ge=1, le=500)] = 50,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> Page[AlertOut]:
    query = repo.alerts_query(source_type, severity, status, data_label, since)
    items, total = repo.page(session, query, limit, offset)
    return Page[AlertOut](
        items=[AlertOut.model_validate(a) for a in items], total=total, limit=limit, offset=offset
    )


def _alert(session: SessionDep, alert_id: int) -> Alert:
    alert = session.get(Alert, alert_id)
    if alert is None:
        raise HTTPException(status_code=404, detail=f"alert {alert_id} not found")
    return alert


@router.get("/alerts/{alert_id}", response_model=AlertOut)
def alert_detail(session: SessionDep, alert_id: int) -> Alert:
    return _alert(session, alert_id)


@router.post("/alerts/{alert_id}/acknowledge", response_model=AlertOut)
def acknowledge(session: SessionDep, alert_id: int) -> Alert:
    """Record that someone has seen the alert. Resolved alerts cannot be acknowledged again."""
    alert = _alert(session, alert_id)
    if alert.status == "resolved":
        raise HTTPException(status_code=409, detail="alert is already resolved")
    if alert.acknowledged_at is None:
        alert.acknowledged_at = datetime.now().replace(microsecond=0)
    alert.status = "acknowledged"
    return alert


@router.post("/alerts/{alert_id}/resolve", response_model=AlertOut)
def resolve(session: SessionDep, alert_id: int) -> Alert:
    alert = _alert(session, alert_id)
    now = datetime.now().replace(microsecond=0)
    if alert.acknowledged_at is None:
        alert.acknowledged_at = now
    if alert.resolved_at is None:
        alert.resolved_at = now
    alert.status = "resolved"
    return alert
