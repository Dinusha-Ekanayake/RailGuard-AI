from typing import Annotated

from fastapi import APIRouter, Query

from railguard.api import repositories as repo
from railguard.api.deps import SessionDep
from railguard.api.schemas import Page, TrackAnomalyOut, TrackSummaryOut

router = APIRouter(prefix="/track", tags=["track"])
NOTICE = "Unlabelled data: an anomaly is an unusual vibration pattern, not an inspected defect."


@router.get("/anomalies", response_model=Page[TrackAnomalyOut])
def anomalies(
    session: SessionDep,
    confidence: Annotated[list[str] | None, Query()] = None,
    min_score_ratio: Annotated[float | None, Query(ge=0)] = None,
    data_label: str | None = None,
    limit: Annotated[int, Query(ge=1, le=1000)] = 100,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> Page[TrackAnomalyOut]:
    query = repo.track_anomalies_query(confidence, min_score_ratio, data_label)
    items, total = repo.page(session, query, limit, offset)
    return Page[TrackAnomalyOut](
        items=[TrackAnomalyOut.model_validate(a) for a in items],
        total=total,
        limit=limit,
        offset=offset,
    )


@router.get("/summary", response_model=TrackSummaryOut)
def summary(session: SessionDep) -> TrackSummaryOut:
    return TrackSummaryOut(**repo.track_summary(session), notice=NOTICE)
