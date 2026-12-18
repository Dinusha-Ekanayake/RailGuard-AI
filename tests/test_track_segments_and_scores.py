"""Track segments and model score distributions (spec 010)."""

from collections.abc import Iterator
from datetime import datetime, timedelta

import pytest
from fastapi.testclient import TestClient

from railguard.api.db.models import (
    SYNTHETIC,
    ModelPrediction,
    ModelVersion,
    TrackAnomaly,
    TrackSegment,
)
from railguard.api.db.session import Database
from railguard.api.services import ingest
from tests.api_helpers import api_client


@pytest.fixture
def pair() -> Iterator[tuple[TestClient, Database]]:
    with api_client() as value:
        yield value


def _model(database: Database, name: str = "m") -> int:
    with database.session() as session:
        model = ModelVersion(
            model_name=name,
            version="1",
            task="test",
            created_at=datetime(2026, 1, 1),
            metrics_json={},
            status="test",
            data_label=SYNTHETIC,
        )
        session.add(model)
        session.flush()
        return model.id


def _anomaly(model_id: int, chainage: float | None, **extra: object) -> TrackAnomaly:
    values: dict[str, object] = {
        "timestamp_start": datetime(2026, 1, 1),
        "timestamp_end": datetime(2026, 1, 1, 0, 0, 5),
        "score": 4.0,
        "threshold": 2.0,
        "lat": None,
        "lon": None,
        "chainage_m": chainage,
        "location_confidence": "none",
        "model_version_id": model_id,
        "data_label": SYNTHETIC,
    }
    values.update(extra)
    return TrackAnomaly(**values)


@pytest.mark.parametrize(
    ("chainage", "key"),
    [(0.0, "km-0000"), (999.99, "km-0000"), (1000.0, "km-0001"), (42_500.0, "km-0042")],
)
def test_segment_key_is_the_chainage_band(chainage: float, key: str) -> None:
    assert ingest.segment_key(chainage) == key


@pytest.mark.parametrize("bad", [-1.0, float("nan"), float("inf")])
def test_segment_key_rejects_impossible_chainage(bad: float) -> None:
    with pytest.raises(ValueError, match="chainage"):
        ingest.segment_key(bad)


def test_assign_segment_groups_by_band_and_keeps_first_location(
    pair: tuple[TestClient, Database],
) -> None:
    _, database = pair
    model_id = _model(database)
    with database.session() as session:
        unlocated = _anomaly(model_id, 1200.0)
        located = _anomaly(model_id, 1800.0, lat=40.1, lon=-3.2, location_confidence="medium")
        later = _anomaly(model_id, 1500.0, lat=41.0, lon=-2.0, location_confidence="high")
        nowhere = _anomaly(model_id, None)
        for anomaly in (unlocated, located, later, nowhere):
            session.add(anomaly)
        session.flush()
        first = ingest.assign_segment(session, unlocated, "r")
        second = ingest.assign_segment(session, located, "r")
        third = ingest.assign_segment(session, later, "r")
        assert ingest.assign_segment(session, nowhere, "r") is None
        assert first is second is third
        assert first is not None
        assert (first.start_chainage_m, first.end_chainage_m) == (1000.0, 2000.0)
        assert (first.lat, first.lon) == (40.1, -3.2)
        assert "medium confidence" in (first.location_note or "")
        assert nowhere.segment_id is None and unlocated.segment_id == first.id
        other_route = ingest.assign_segment(session, _anomaly(model_id, 1200.0), "other")
        assert other_route is not None and other_route.id != first.id


def test_segments_endpoint_counts_and_filters(pair: tuple[TestClient, Database]) -> None:
    client, database = pair
    assert client.get("/api/track/segments").json() == []
    report = ingest.IngestReport()
    with database.session() as session:
        ingest.seed_demo(session, report, seed=3)
        stored = session.query(TrackSegment).count()
    segments = client.get("/api/track/segments").json()
    assert 0 < len(segments) == stored
    assert {s["route_id"] for s in segments} == {ingest.DEMO_ROUTE}
    assert all(s["data_label"] == "synthetic" for s in segments)
    assert all(s["anomalies"] >= 1 and s["max_score_ratio"] > 1 for s in segments)
    chainages = [s["start_chainage_m"] for s in segments]
    assert chainages == sorted(chainages)
    located = client.get("/api/track/anomalies", params={"limit": 200}).json()["items"]
    with_chainage = [a for a in located if a["chainage_m"] is not None]
    assert sum(s["anomalies"] for s in segments) == len(with_chainage)
    assert all(a["segment_id"] is not None for a in with_chainage)
    assert client.get("/api/track/segments", params={"route_id": "nope"}).json() == []


def test_score_distribution_bins_and_periods(pair: tuple[TestClient, Database]) -> None:
    client, database = pair
    model_id = _model(database)
    with database.session() as session:
        start = datetime(2026, 1, 30)
        for i, ratio in enumerate([1.0, 1.5, 2.0, 3.0]):
            session.add(
                ModelPrediction(
                    model_version_id=model_id,
                    entity_type="equipment",
                    entity_id=1,
                    timestamp_start=start + timedelta(days=i),
                    timestamp_end=start + timedelta(days=i, hours=1),
                    score=2.0 * ratio,
                    threshold=2.0,
                    data_label=SYNTHETIC,
                )
            )
        session.add(_anomaly(model_id, 10.0, timestamp_start=datetime(2026, 2, 10), score=8.0))
    body = client.get(f"/api/models/{model_id}/scores", params={"bins": 4}).json()
    assert body["episodes"] == 5
    assert [b["count"] for b in body["bins"]] == [2, 1, 1, 1]
    assert body["bins"][0]["lower"] == pytest.approx(1.0)
    assert body["bins"][-1]["upper"] == pytest.approx(4.0)
    assert body["by_period"] == [
        {"period": "2026-01", "episodes": 2, "median_ratio": 1.25, "max_ratio": 1.5},
        {"period": "2026-02", "episodes": 3, "median_ratio": 3.0, "max_ratio": 4.0},
    ]
    assert "not evidence" in body["notice"]
    weekly = client.get(f"/api/models/{model_id}/scores", params={"period": "week"}).json()
    assert weekly["period"] == "week"
    assert sum(p["episodes"] for p in weekly["by_period"]) == 5
    assert all("-W" in p["period"] for p in weekly["by_period"])


def test_score_distribution_edge_cases(pair: tuple[TestClient, Database]) -> None:
    client, database = pair
    assert client.get("/api/models/999/scores").status_code == 404
    model_id = _model(database)
    empty = client.get(f"/api/models/{model_id}/scores").json()
    assert empty["episodes"] == 0 and empty["bins"] == [] and empty["by_period"] == []
    with database.session() as session:
        session.add(_anomaly(model_id, 5.0))
        session.add(_anomaly(model_id, 6.0, threshold=0.0))  # no ratio without a threshold
    same = client.get(f"/api/models/{model_id}/scores", params={"bins": 3}).json()
    assert same["episodes"] == 1
    assert [b["count"] for b in same["bins"]] == [1, 0, 0]
    assert client.get(f"/api/models/{model_id}/scores", params={"bins": 1}).status_code == 422
    assert client.get(f"/api/models/{model_id}/scores", params={"period": "day"}).status_code == 422
