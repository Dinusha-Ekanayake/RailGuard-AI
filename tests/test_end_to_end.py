"""End-to-end: seeded API, every alert traced back to its source record (spec 009).

This is the master doc's Phase 7 exit criterion checked through the API the
dashboard uses: for each alert source, the ids in ``alert.detail`` lead to the
record that raised it, and that record says the same thing as the alert.
"""

import json
from collections.abc import Iterator
from datetime import datetime
from typing import Any

import pytest
from fastapi.testclient import TestClient

from railguard.api.services import ingest
from railguard.api.services.simulator import ScenarioLibrary
from scripts.run_scenarios import ROOT
from tests.api_helpers import api_client


@pytest.fixture(scope="module")
def client() -> Iterator[TestClient]:
    with api_client() as (test_client, database):
        library: ScenarioLibrary = test_client.app.state.library  # type: ignore[attr-defined]
        with database.session() as session:
            report = ingest.IngestReport()
            ingest.seed_demo(session, report, seed=11)
            ingest.run_all_scenarios(session, library, report)
        yield test_client


def _get(client: TestClient, path: str, **params: Any) -> Any:
    response = client.get(f"/api{path}", params=params)
    assert response.status_code == 200, (path, response.text)
    return response.json()


def _alerts(client: TestClient, source: str) -> list[dict[str, Any]]:
    page = _get(client, "/alerts", source_type=source, status="", limit=500)
    assert page["total"] > 0, f"no {source} alerts"
    return list(page["items"])


def test_equipment_alerts_trace_to_readings_and_episodes(client: TestClient) -> None:
    for alert in _alerts(client, "equipment_anomaly"):
        detail = alert["detail"]
        unit = _get(client, f"/equipment/{detail['equipment_id']}")
        assert unit["code"] in alert["title"]
        episodes = _get(client, f"/equipment/{detail['equipment_id']}/anomalies")
        episode = next(e for e in episodes if e["id"] == detail["prediction_id"])
        assert episode["score"] == pytest.approx(detail["score"])
        assert episode["score"] >= episode["threshold"]
        series = _get(
            client,
            f"/equipment/{detail['equipment_id']}/readings",
            signal=unit["signals"][0],
            start=detail["window_start"],
            end=detail["window_end"],
        )
        assert series["points"], "no readings inside the alerted window"
        start = datetime.fromisoformat(detail["window_start"])
        end = datetime.fromisoformat(detail["window_end"])
        assert all(start <= datetime.fromisoformat(p["timestamp"]) <= end for p in series["points"])
        assert alert["data_label"] == unit["data_label"]


def test_track_alerts_trace_to_located_episodes(client: TestClient) -> None:
    anomalies = {a["id"]: a for a in _get(client, "/track/anomalies", limit=500)["items"]}
    for alert in _alerts(client, "track_anomaly"):
        record = anomalies[alert["detail"]["track_anomaly_id"]]
        assert record["score"] == pytest.approx(alert["detail"]["score"])
        assert record["location_confidence"] in alert["title"]
        assert "not an inspected defect" in alert["detail"]["note"]


def test_rule_alerts_trace_to_stored_runs_and_match_the_engine(client: TestClient) -> None:
    report = json.loads((ROOT / "docs" / "simulation" / "scenario-report.json").read_text())
    expected = {s["scenario_id"]: s for s in report["scenarios"]}
    for alert in _alerts(client, "safety_rule"):
        detail = alert["detail"]
        run = _get(client, f"/simulator/runs/{detail['run_id']}")
        assert run["scenario_id"] == detail["scenario_id"] and run["passed"]
        events = _get(client, "/safety/events", run_id=detail["run_id"], limit=500)["items"]
        event = next(e for e in events if alert["source_id"].endswith(e["event_key"]))
        assert event["rule_id"] == detail["rule_id"]
        assert event["detected_at_s"] == detail["detected_at_s"]
        frames = _get(
            client,
            f"/simulator/runs/{detail['run_id']}/snapshots",
            from_s=detail["detected_at_s"],
            to_s=detail["detected_at_s"],
        )
        assert len(frames) == 1, "no stored snapshot at the time the rule fired"
        stored = expected[run["scenario_id"]]
        assert event["rule_id"] in stored["fired_rules"]
        assert alert["data_label"] == "synthetic"


def test_alert_lifecycle_is_reflected_in_the_overview(client: TestClient) -> None:
    before = _get(client, "/overview")["open_alerts"]
    alert = _alerts(client, "safety_rule")[0]
    assert client.post(f"/api/alerts/{alert['id']}/acknowledge").json()["status"] == "acknowledged"
    assert _get(client, "/overview")["open_alerts"] == before - 1
    assert client.post(f"/api/alerts/{alert['id']}/resolve").json()["status"] == "resolved"
    assert client.post(f"/api/alerts/{alert['id']}/acknowledge").status_code == 409


def test_every_response_carries_the_notice(client: TestClient) -> None:
    for path in ("/health", "/overview", "/alerts", "/simulator/scenarios", "/incidents/summary"):
        assert "not an operational" in client.get(f"/api{path}").headers["x-railguard-notice"]
