"""API behaviour on demo data and simulator runs (spec 006)."""

import importlib
from collections.abc import Iterator
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from railguard.api.core.config import Settings
from railguard.api.db.session import Database
from railguard.api.services import ingest
from railguard.api.services.simulator import ScenarioLibrary
from tests.api_helpers import api_client


@pytest.fixture(scope="module")
def seeded() -> Iterator[TestClient]:
    with api_client() as (client, database):
        report = ingest.IngestReport()
        library: ScenarioLibrary = client.app.state.library  # type: ignore[attr-defined]
        with database.session() as session:
            ingest.seed_demo(session, report, seed=3)
            ingest.run_all_scenarios(session, library, report)
        assert report.loaded["simulation_runs"] == 10
        yield client


@pytest.fixture
def empty() -> Iterator[tuple[TestClient, Database]]:
    with api_client() as pair:
        yield pair


def test_health_and_notice_header(empty: tuple[TestClient, Database]) -> None:
    client, _ = empty
    response = client.get("/api/health")
    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "ok" and body["database"] == "ok"
    assert "not" in body["notice"].lower()
    assert "not an operational" in response.headers["x-railguard-notice"]


def test_health_reports_unavailable_database(empty: tuple[TestClient, Database]) -> None:
    client, database = empty
    database.engine.dispose()
    database.ping = lambda: False  # type: ignore[method-assign]
    assert client.get("/api/health").json()["status"] == "degraded"


def test_empty_database_answers_cleanly(empty: tuple[TestClient, Database]) -> None:
    client, _ = empty
    assert client.get("/api/equipment").json() == []
    assert client.get("/api/trains").json() == []
    assert client.get("/api/alerts").json()["total"] == 0
    summary = client.get("/api/incidents/summary").json()
    assert summary["accidents"] == 0 and summary["caveats"]
    overview = client.get("/api/overview").json()
    assert overview["open_alerts"] == 0


def test_overview_counts(seeded: TestClient) -> None:
    body = seeded.get("/api/overview").json()
    assert body["equipment"] == 3
    assert body["simulation_runs"] == 10
    assert body["open_alerts"] > 0
    assert set(body["open_alerts_by_source"]) >= {
        "equipment_anomaly",
        "safety_rule",
        "track_anomaly",
    }
    assert body["data_labels"]["simulation_runs"] == ["synthetic"]
    assert len(body["latest_alerts"]) == 5


def test_equipment_readings_and_anomalies(seeded: TestClient) -> None:
    items = seeded.get("/api/equipment").json()
    assert [e["code"] for e in items] == ["DEMO-APU-01", "DEMO-APU-02", "DEMO-APU-03"]
    first = items[0]
    assert first["data_label"] == "synthetic"
    assert set(first["signals"]) == {"Motor_current", "Oil_temperature", "TP2"}
    assert first["anomaly_count"] >= 1
    detail = seeded.get(f"/api/equipment/{first['id']}").json()
    assert detail["reading_start"] < detail["reading_end"]

    series = seeded.get(
        f"/api/equipment/{first['id']}/readings", params={"signal": "TP2", "limit": 10}
    ).json()
    assert series["unit"] == "bar" and len(series["points"]) == 10 and series["truncated"]
    window = seeded.get(
        f"/api/equipment/{first['id']}/readings",
        params={"signal": "TP2", "start": "2026-01-06T00:00:00", "end": "2026-01-06T02:00:00"},
    ).json()
    assert len(window["points"]) == 5 and not window["truncated"]

    anomalies = seeded.get(f"/api/equipment/{first['id']}/anomalies").json()
    assert anomalies and all(a["score"] > a["threshold"] for a in anomalies)
    assert anomalies[0]["model_name"] == "demo/robust_z"
    assert anomalies[0]["label"] == "anomaly detected"
    filtered = seeded.get(
        f"/api/equipment/{first['id']}/anomalies", params={"model": "other"}
    ).json()
    assert filtered == []


def test_equipment_errors(seeded: TestClient) -> None:
    assert seeded.get("/api/equipment/999").status_code == 404
    assert seeded.get("/api/equipment/1/readings", params={"signal": "nope"}).status_code == 404
    assert seeded.get("/api/equipment/1/readings").status_code == 422
    assert seeded.get("/api/equipment/1/anomalies", params={"start": "x"}).status_code == 422


def test_track_anomalies_and_summary(seeded: TestClient) -> None:
    page = seeded.get("/api/track/anomalies", params={"limit": 5}).json()
    assert page["total"] == 12 and len(page["items"]) == 5
    scores = [a["score"] for a in page["items"]]
    assert scores == sorted(scores, reverse=True)
    high = seeded.get("/api/track/anomalies", params={"confidence": ["high", "medium"]}).json()
    assert all(a["location_confidence"] in {"high", "medium"} for a in high["items"])
    strong = seeded.get("/api/track/anomalies", params={"min_score_ratio": 2}).json()
    assert all(a["score"] >= 2 * a["threshold"] for a in strong["items"])
    summary = seeded.get("/api/track/summary").json()
    assert summary["total"] == 12
    assert sum(summary["by_confidence"].values()) == 12
    assert "not an inspected defect" in summary["notice"]


def test_incident_summary_and_list(seeded: TestClient) -> None:
    summary = seeded.get("/api/incidents/summary").json()
    assert summary["accidents"] == 400
    assert sum(row["count"] for row in summary["by_year"]) == 400
    years = [row["key"] for row in summary["by_year"]]
    assert years == sorted(years)
    assert summary["data_labels"] == ["synthetic"]
    assert len(summary["by_state_top"]) <= 11
    narrow = seeded.get(
        "/api/incidents/summary", params={"year_from": 2020, "year_to": 2021, "state": "tx"}
    ).json()
    assert narrow["accidents"] < 400
    assert narrow["year_min"] >= 2020 and narrow["year_max"] <= 2021
    page = seeded.get("/api/incidents", params={"limit": 3, "event_type": "Derailment"}).json()
    assert len(page["items"]) == 3
    assert all(i["event_type"] == "Derailment" for i in page["items"])


def test_scenarios_runs_and_snapshots(seeded: TestClient) -> None:
    scenarios = seeded.get("/api/simulator/scenarios").json()
    assert [s["scenario_id"] for s in scenarios] == [f"S{i:02d}" for i in range(1, 11)]
    assert all(s["latest_run_id"] is not None for s in scenarios)
    s03 = next(s for s in scenarios if s["scenario_id"] == "S03")
    run = seeded.get(f"/api/simulator/runs/{s03['latest_run_id']}").json()
    assert run["passed"] and run["rules_fired"] == ["OCC_CONFLICT"]
    assert run["data_label"] == "synthetic"
    assert run["line_json"]["sections"]
    snaps = seeded.get(f"/api/simulator/runs/{run['id']}/snapshots").json()
    assert len(snaps) == run["steps"]
    strided = seeded.get(f"/api/simulator/runs/{run['id']}/snapshots", params={"stride": 10}).json()
    assert strided[-1]["t_s"] == snaps[-1]["t_s"] and len(strided) < len(snaps)
    part = seeded.get(
        f"/api/simulator/runs/{run['id']}/snapshots", params={"from_s": 5, "to_s": 9}
    ).json()
    assert [s["t_s"] for s in part] == [5, 6, 7, 8, 9]
    assert part[0]["state_json"]["trains"][0]["train_id"]
    runs = seeded.get("/api/simulator/runs", params={"scenario_id": "s03"}).json()
    assert runs["total"] == 1


def test_run_scenario_endpoint_and_alerts(seeded: TestClient) -> None:
    before = seeded.get("/api/alerts", params={"source_type": "safety_rule"}).json()["total"]
    response = seeded.post("/api/simulator/scenarios/s09/run", json={"seed": 11})
    assert response.status_code == 201
    run = response.json()
    assert run["seed"] == 11 and "HEAD_ON_CLOSING" in run["rules_fired"]
    after = seeded.get("/api/alerts", params={"source_type": "safety_rule"}).json()
    assert after["total"] == before + run["events"]
    titles = [a["title"] for a in after["items"][: run["events"]]]
    assert all(t.startswith("Simulated rule conflict") for t in titles)
    assert seeded.post("/api/simulator/scenarios/S99/run").status_code == 404
    assert seeded.get("/api/simulator/runs/9999").status_code == 404
    assert seeded.get("/api/simulator/runs/9999/snapshots").status_code == 404


def test_trains_and_safety_events(seeded: TestClient) -> None:
    latest = seeded.get("/api/trains").json()
    assert latest and all(t["data_label"] == "synthetic" for t in latest)
    one = seeded.get("/api/trains", params={"run_id": 1}).json()
    assert one[0]["run_id"] == 1
    assert seeded.get("/api/trains", params={"run_id": 9999}).status_code == 404
    events = seeded.get("/api/safety/events", params={"severity": "critical"}).json()
    assert events["total"] > 0
    assert all(e["severity"] == "critical" for e in events["items"])
    by_rule = seeded.get("/api/safety/events", params={"rule_id": "OVERSPEED"}).json()
    assert all(e["rule_id"] == "OVERSPEED" for e in by_rule["items"])
    resolved = seeded.get("/api/safety/events", params={"status": "resolved"}).json()
    assert all(e["resolved_at_s"] is not None for e in resolved["items"])


def test_alert_filters_paging_and_lifecycle(seeded: TestClient) -> None:
    page = seeded.get("/api/alerts", params={"limit": 2, "offset": 1}).json()
    assert page["limit"] == 2 and page["offset"] == 1 and len(page["items"]) == 2
    synthetic = seeded.get("/api/alerts", params={"data_label": "real"}).json()
    assert synthetic["total"] == 0
    target = seeded.get("/api/alerts", params={"severity": "critical", "limit": 1}).json()["items"][
        0
    ]
    alert_id = target["id"]
    assert seeded.get(f"/api/alerts/{alert_id}").json()["status"] == "open"
    acked = seeded.post(f"/api/alerts/{alert_id}/acknowledge").json()
    assert acked["status"] == "acknowledged" and acked["acknowledged_at"]
    again = seeded.post(f"/api/alerts/{alert_id}/acknowledge").json()
    assert again["acknowledged_at"] == acked["acknowledged_at"]
    done = seeded.post(f"/api/alerts/{alert_id}/resolve").json()
    assert done["status"] == "resolved" and done["resolved_at"]
    assert seeded.post(f"/api/alerts/{alert_id}/acknowledge").status_code == 409
    listed = seeded.get("/api/alerts", params={"status": "resolved"}).json()
    assert alert_id in [a["id"] for a in listed["items"]]
    assert seeded.get("/api/alerts/99999").status_code == 404
    assert seeded.get("/api/alerts", params={"limit": 0}).status_code == 422
    fresh = seeded.get("/api/alerts", params={"since": "2100-01-01T00:00:00"}).json()
    assert fresh["total"] == 0


def test_resolve_without_acknowledge_sets_both(seeded: TestClient) -> None:
    alert = seeded.get("/api/alerts", params={"status": "open", "limit": 1}).json()["items"][0]
    done = seeded.post(f"/api/alerts/{alert['id']}/resolve").json()
    assert done["acknowledged_at"] == done["resolved_at"]


def test_models_and_datasets(seeded: TestClient) -> None:
    models = seeded.get("/api/models").json()
    names = {m["model_name"]: m for m in models}
    assert names["demo/robust_z"]["predictions"] >= 1
    assert names["demo/track_robust_z"]["predictions"] == 12
    assert all(m["limitations"] for m in models)
    datasets = seeded.get("/api/datasets").json()
    assert {d["name"] for d in datasets} == {"Demo generator", "Synthetic simulator"}


def test_stream_replays_a_scenario(seeded: TestClient) -> None:
    messages = []
    with seeded.websocket_connect("/api/stream?scenario_id=S07&interval_ms=0") as ws:
        while True:
            message = ws.receive_json()
            messages.append(message)
            if message["type"] == "end":
                break
    assert messages[0]["type"] == "start" and messages[0]["data_label"] == "synthetic"
    steps = [m for m in messages if m["type"] == "step"]
    assert len(steps) == messages[0]["steps"]
    assert any(m["open_events"] for m in steps)
    assert {e["rule_id"] for e in messages[-1]["events"]} >= {"STALE_TELEMETRY"}


def test_stream_unknown_scenario(seeded: TestClient) -> None:
    with seeded.websocket_connect("/api/stream?scenario_id=S77") as ws:
        assert ws.receive_json()["type"] == "error"


def test_openapi_lists_every_planned_endpoint(empty: tuple[TestClient, Database]) -> None:
    client, _ = empty
    paths = set(client.get("/openapi.json").json()["paths"])
    expected = {
        "/api/health",
        "/api/equipment",
        "/api/equipment/{equipment_id}/readings",
        "/api/equipment/{equipment_id}/anomalies",
        "/api/track/anomalies",
        "/api/incidents/summary",
        "/api/trains",
        "/api/safety/events",
        "/api/simulator/scenarios/{scenario_id}/run",
        "/api/alerts",
        "/api/models",
        "/api/models/{model_id}/scores",
        "/api/track/segments",
    }
    assert expected <= paths


def test_settings_from_environment(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    monkeypatch.setenv("RAILGUARD_DATABASE_URL", "sqlite://")
    monkeypatch.setenv("RAILGUARD_SCENARIOS_DIR", str(tmp_path))
    monkeypatch.setenv("RAILGUARD_RULES_CONFIG", str(tmp_path / "rules.yaml"))
    monkeypatch.setenv("RAILGUARD_CORS_ORIGINS", "http://a.test, http://b.test,")
    settings = Settings.from_env()
    assert settings.database_url == "sqlite://"
    assert settings.scenarios_dir == tmp_path
    assert settings.rules_config.name == "rules.yaml"
    assert settings.cors_origins == ("http://a.test", "http://b.test")


def test_asgi_entry_point_builds_the_app(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("RAILGUARD_DATABASE_URL", "sqlite://")
    module = importlib.import_module("railguard.api.main")
    module = importlib.reload(module)
    assert module.app.title == "RailGuard AI API"
