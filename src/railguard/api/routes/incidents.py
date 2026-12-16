from typing import Annotated

from fastapi import APIRouter, Query
from sqlalchemy import select

from railguard.api import repositories as repo
from railguard.api.db.models import HistoricalIncident
from railguard.api.deps import SessionDep
from railguard.api.schemas import CountOut, IncidentOut, IncidentSummaryOut, Page
from railguard.fra.analysis import CAVEATS

router = APIRouter(prefix="/incidents", tags=["incidents"])


@router.get("/summary", response_model=IncidentSummaryOut)
def summary(
    session: SessionDep,
    year_from: int | None = None,
    year_to: int | None = None,
    event_type: str | None = None,
    state: str | None = None,
) -> IncidentSummaryOut:
    data = repo.incident_summary(session, year_from, year_to, event_type, state)
    for key in ("by_year", "by_type", "by_state_top", "by_cause_group"):
        data[key] = [CountOut(**row) for row in data[key]]
    return IncidentSummaryOut(**data, caveats=list(CAVEATS))


@router.get("", response_model=Page[IncidentOut])
def incidents(
    session: SessionDep,
    year_from: int | None = None,
    year_to: int | None = None,
    event_type: str | None = None,
    state: str | None = None,
    limit: Annotated[int, Query(ge=1, le=500)] = 50,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> Page[IncidentOut]:
    query = repo.incident_filters(select(HistoricalIncident), year_from, year_to, event_type, state)
    query = query.order_by(HistoricalIncident.event_date.desc(), HistoricalIncident.id)
    items, total = repo.page(session, query, limit, offset)
    return Page[IncidentOut](
        items=[IncidentOut.model_validate(i) for i in items],
        total=total,
        limit=limit,
        offset=offset,
    )
