import asyncio
from typing import Annotated

from fastapi import APIRouter, HTTPException, Query, WebSocket, WebSocketDisconnect

from railguard.api import repositories as repo
from railguard.api.db.models import SimulationRun
from railguard.api.deps import LibraryDep, SessionDep
from railguard.api.schemas import (
    Page,
    RunOut,
    RunRequest,
    SafetyEventOut,
    ScenarioOut,
    SnapshotOut,
    TrainOut,
)
from railguard.api.services.simulator import (
    ScenarioLibrary,
    ScenarioNotFoundError,
    run_and_store,
    stream_scenario,
)

router = APIRouter(tags=["simulator"])


def _run_out(session: SessionDep, run: SimulationRun) -> RunOut:
    return RunOut.model_validate(run).model_copy(update=repo.run_extras(session, run))


def _get_run(session: SessionDep, run_id: int) -> SimulationRun:
    run = session.get(SimulationRun, run_id)
    if run is None:
        raise HTTPException(status_code=404, detail=f"simulation run {run_id} not found")
    return run


@router.get("/simulator/scenarios", response_model=list[ScenarioOut])
def scenarios(session: SessionDep, library: LibraryDep) -> list[ScenarioOut]:
    latest = repo.latest_run_ids(session)
    return [
        ScenarioOut(
            scenario_id=s.scenario_id,
            name=s.name,
            scenario_type=s.scenario_type,
            description=s.description,
            duration_s=s.duration_s,
            trains=len(s.trains),
            expected_rules=sorted(s.expected.rules),
            latest_run_id=latest.get(s.scenario_id),
        )
        for _, s in sorted(library.scenarios.items())
    ]


@router.post("/simulator/scenarios/{scenario_id}/run", response_model=RunOut, status_code=201)
def run(
    session: SessionDep,
    library: LibraryDep,
    scenario_id: str,
    body: RunRequest | None = None,
) -> RunOut:
    """Run a synthetic scenario through the rule engine and store the result for replay."""
    try:
        stored = run_and_store(session, library, scenario_id, seed=body.seed if body else None)
    except ScenarioNotFoundError as error:
        raise HTTPException(status_code=404, detail=f"scenario {scenario_id} not found") from error
    return _run_out(session, stored)


@router.get("/simulator/runs", response_model=Page[RunOut])
def runs(
    session: SessionDep,
    scenario_id: str | None = None,
    limit: Annotated[int, Query(ge=1, le=200)] = 50,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> Page[RunOut]:
    from sqlalchemy import select

    query = select(SimulationRun).order_by(SimulationRun.id.desc())
    if scenario_id:
        query = query.where(SimulationRun.scenario_id == scenario_id.upper())
    items, total = repo.page(session, query, limit, offset)
    return Page[RunOut](
        items=[_run_out(session, r) for r in items], total=total, limit=limit, offset=offset
    )


@router.get("/simulator/runs/{run_id}", response_model=RunOut)
def run_detail(session: SessionDep, run_id: int) -> RunOut:
    return _run_out(session, _get_run(session, run_id))


@router.get("/simulator/runs/{run_id}/snapshots", response_model=list[SnapshotOut])
def snapshots(
    session: SessionDep,
    run_id: int,
    from_s: float | None = None,
    to_s: float | None = None,
    stride: Annotated[int, Query(ge=1, le=600)] = 1,
) -> list[SnapshotOut]:
    _get_run(session, run_id)
    return [
        SnapshotOut.model_validate(s) for s in repo.snapshots(session, run_id, from_s, to_s, stride)
    ]


@router.get("/trains", response_model=list[TrainOut])
def trains(session: SessionDep, run_id: int | None = None) -> list[TrainOut]:
    """Trains of one simulation run (the latest run when ``run_id`` is not given)."""
    if run_id is None:
        latest = repo.latest_run(session)
        if latest is None:
            return []
        run_id = latest.id
    else:
        _get_run(session, run_id)
    return [TrainOut.model_validate(t) for t in repo.trains(session, run_id)]


@router.get("/safety/events", response_model=Page[SafetyEventOut])
def safety_events(
    session: SessionDep,
    run_id: int | None = None,
    scenario_id: str | None = None,
    severity: str | None = None,
    status: str | None = None,
    rule_id: str | None = None,
    limit: Annotated[int, Query(ge=1, le=500)] = 100,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> Page[SafetyEventOut]:
    query = repo.safety_events_query(run_id, scenario_id, severity, status, rule_id)
    items, total = repo.page(session, query, limit, offset)
    return Page[SafetyEventOut](
        items=[SafetyEventOut.model_validate(e) for e in items],
        total=total,
        limit=limit,
        offset=offset,
    )


@router.websocket("/stream")
async def stream(websocket: WebSocket, scenario_id: str = "S01", interval_ms: int = 250) -> None:
    """Replay a synthetic scenario live: one JSON message per simulator step."""
    library: ScenarioLibrary = websocket.app.state.library
    limit = websocket.app.state.settings.stream_max_interval_ms
    delay = min(max(interval_ms, 0), limit) / 1000
    await websocket.accept()
    try:
        messages = list(stream_scenario(library, scenario_id))
    except ScenarioNotFoundError:
        await websocket.send_json({"type": "error", "detail": f"scenario {scenario_id} not found"})
        await websocket.close(code=1008)
        return
    try:
        for message in messages:
            await websocket.send_json(message)
            if message["type"] == "step" and delay:
                await asyncio.sleep(delay)
        await websocket.close()
    except WebSocketDisconnect:
        return
