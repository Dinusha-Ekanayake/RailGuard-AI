from datetime import datetime
from typing import Annotated

from fastapi import APIRouter, HTTPException, Query

from railguard.api import repositories as repo
from railguard.api.db.models import Equipment
from railguard.api.deps import SessionDep
from railguard.api.schemas import EquipmentOut, PredictionOut, ReadingPoint, ReadingSeries

router = APIRouter(prefix="/equipment", tags=["equipment"])


def _get(session: SessionDep, equipment_id: int) -> Equipment:
    equipment = session.get(Equipment, equipment_id)
    if equipment is None:
        raise HTTPException(status_code=404, detail=f"equipment {equipment_id} not found")
    return equipment


def _out(session: SessionDep, equipment: Equipment) -> EquipmentOut:
    return EquipmentOut.model_validate(equipment).model_copy(
        update=repo.equipment_extras(session, equipment)
    )


@router.get("", response_model=list[EquipmentOut])
def list_equipment(session: SessionDep) -> list[EquipmentOut]:
    return [_out(session, e) for e in repo.list_equipment(session)]


@router.get("/{equipment_id}", response_model=EquipmentOut)
def equipment_detail(session: SessionDep, equipment_id: int) -> EquipmentOut:
    return _out(session, _get(session, equipment_id))


@router.get("/{equipment_id}/readings", response_model=ReadingSeries)
def readings(
    session: SessionDep,
    equipment_id: int,
    signal: str,
    start: datetime | None = None,
    end: datetime | None = None,
    limit: Annotated[int, Query(ge=1, le=20_000)] = 5_000,
) -> ReadingSeries:
    _get(session, equipment_id)
    rows, truncated = repo.readings(session, equipment_id, signal, start, end, limit)
    if not rows and start is None and end is None:
        raise HTTPException(status_code=404, detail=f"no readings for signal {signal!r}")
    return ReadingSeries(
        equipment_id=equipment_id,
        signal_name=signal,
        unit=rows[0].unit if rows else None,
        points=[
            ReadingPoint(timestamp=r.timestamp, value=r.value, quality_flag=r.quality_flag)
            for r in rows
        ],
        truncated=truncated,
    )


@router.get("/{equipment_id}/anomalies", response_model=list[PredictionOut])
def anomalies(
    session: SessionDep,
    equipment_id: int,
    start: datetime | None = None,
    end: datetime | None = None,
    model: str | None = None,
) -> list[PredictionOut]:
    _get(session, equipment_id)
    rows = repo.predictions(session, "equipment", equipment_id, start, end, model)
    return [
        PredictionOut.model_validate(p).model_copy(update={"model_name": name}) for p, name in rows
    ]
