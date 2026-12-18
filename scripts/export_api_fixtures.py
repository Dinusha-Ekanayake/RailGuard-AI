"""Write the dashboard's test fixtures from the real API on demo data.

The dashboard tests (frontend/src/__tests__) render every page against these
responses, so the fixtures are the contract between the API and the dashboard.
Re-run after changing an API schema:

    python -m scripts.export_api_fixtures

Everything comes from the synthetic demo seed and the simulator scenarios.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any

from railguard.api.services import ingest
from railguard.api.services.simulator import ScenarioLibrary
from tests.api_helpers import api_client

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_OUT = ROOT / "frontend" / "src" / "__tests__" / "fixtures" / "api.json"
READINGS_LIMIT = 300
SNAPSHOT_STRIDE = 5
# Rows stamped with the time of the seed run; pinned so the fixtures are reproducible.
PINNED = {"created_at": "2026-01-01T00:00:00"}


def pin(value: Any) -> Any:
    """Replace wall-clock fields so two exports of the same seed are identical."""
    if isinstance(value, dict):
        return {k: PINNED[k] if k in PINNED and value[k] else pin(v) for k, v in value.items()}
    if isinstance(value, list):
        return [pin(v) for v in value]
    return value


def collect(seed: int = 3) -> dict[str, Any]:
    """Return {"/path": body} for each GET the dashboard makes."""
    out: dict[str, Any] = {}
    with api_client() as (client, database):
        library: ScenarioLibrary = client.app.state.library  # type: ignore[attr-defined]
        report = ingest.IngestReport()
        with database.session() as session:
            ingest.seed_demo(session, report, seed=seed)
            ingest.run_all_scenarios(session, library, report)

        def get(path: str, **params: Any) -> Any:
            response = client.get(f"/api{path}", params=params)
            response.raise_for_status()
            return pin(response.json())

        for path in (
            "/health",
            "/overview",
            "/equipment",
            "/track/summary",
            "/incidents/summary",
            "/simulator/scenarios",
            "/models",
            "/datasets",
        ):
            out[path] = get(path)
        out["/track/anomalies"] = get("/track/anomalies", limit=200)
        out["/track/segments"] = get("/track/segments")
        for model in out["/models"]:
            out[f"/models/{model['id']}/scores"] = get(f"/models/{model['id']}/scores")
        out["/alerts"] = get("/alerts", status="open", limit=25)

        equipment = out["/equipment"][0]
        eid = equipment["id"]
        out[f"/equipment/{eid}"] = get(f"/equipment/{eid}")
        out[f"/equipment/{eid}/anomalies"] = get(f"/equipment/{eid}/anomalies")
        signal = equipment["signals"][0]
        out[f"/equipment/{eid}/readings"] = get(
            f"/equipment/{eid}/readings", signal=signal, limit=READINGS_LIMIT
        )

        scenario = next(
            s for s in out["/simulator/scenarios"] if s["latest_run_id"] and s["expected_rules"]
        )
        run_id = scenario["latest_run_id"]
        out[f"/simulator/runs/{run_id}"] = get(f"/simulator/runs/{run_id}")
        out[f"/simulator/runs/{run_id}/snapshots"] = get(
            f"/simulator/runs/{run_id}/snapshots", stride=SNAPSHOT_STRIDE
        )
        out["/safety/events"] = get("/safety/events", run_id=run_id, limit=200)
    return out


def render(data: dict[str, Any]) -> str:
    return json.dumps(data, indent=1, sort_keys=True) + "\n"


def main(argv: list[str] | None = None) -> Path:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--out", type=Path, default=DEFAULT_OUT)
    args = parser.parse_args(argv)
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(render(collect()))
    print(args.out)
    return Path(args.out)


if __name__ == "__main__":
    main()
