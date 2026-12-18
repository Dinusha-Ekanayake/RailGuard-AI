# RailGuard AI API

Research prototype API over the project's pipeline outputs. It is **not** a railway control, signalling or safety system, and every response carries the header `X-RailGuard-Notice` saying so.

## Run it

```bash
uv pip install -e ".[dev]"
python -m scripts.seed_db --reset --demo        # synthetic demo data, no raw datasets needed
uvicorn railguard.api.main:app --reload         # http://127.0.0.1:8000/docs
```

To load real outputs instead, run the pipelines first (see each experiment card), then seed without `--demo`:

```bash
python -m scripts.run_exp002 --csv ... --windows configs/metropt3_failure_windows.yaml \
    --config configs/exp002_metropt_baselines.yaml --out docs/experiments/exp002 --sha256 ...
python -m scripts.run_exp003 --config configs/exp003_track_vibration.yaml --out docs/experiments/exp003
python -m scripts.run_fra_analysis
python -m scripts.seed_db --reset
```

The seeder prints what it loaded and what it skipped. A missing input is skipped, never replaced with made-up data.

## Settings

| Variable | Default | Meaning |
|---|---|---|
| `RAILGUARD_DATABASE_URL` | `sqlite:///./railguard.db` | SQLAlchemy URL; Postgres needs `pip install -e ".[postgres]"` and `postgresql+psycopg://...` |
| `RAILGUARD_SCENARIOS_DIR` | `configs/scenarios` | simulator scenarios |
| `RAILGUARD_RULES_CONFIG` | `configs/safety_rules.yaml` | rule thresholds |
| `RAILGUARD_CORS_ORIGINS` | `http://localhost:3000` | comma-separated dashboard origins |

## Endpoints

| Method | Path | Returns |
|---|---|---|
| GET | `/api/health` | status, database reachability, version |
| GET | `/api/overview` | counts, open alerts by severity and source, latest alerts, data labels |
| GET | `/api/datasets` | dataset register entries in the database |
| GET | `/api/models` | model versions with metrics, limitations and prediction counts |
| GET | `/api/models/{id}/scores?bins=&period=` | score-to-threshold distribution of the model's stored episodes, with a monthly or weekly summary |
| GET | `/api/equipment` | equipment with signals, reading span and anomaly count |
| GET | `/api/equipment/{id}` | one unit |
| GET | `/api/equipment/{id}/readings?signal=&start=&end=&limit=` | one signal's series (`truncated` when cut at `limit`) |
| GET | `/api/equipment/{id}/anomalies?start=&end=&model=` | anomaly episodes with score and threshold |
| GET | `/api/track/anomalies?confidence=&min_score_ratio=&limit=&offset=` | track episodes, highest score first, with location confidence |
| GET | `/api/track/summary` | counts by location confidence and chainage range |
| GET | `/api/track/segments?route_id=` | 1 km route segments with anomaly count, peak score ratio and location note |
| GET | `/api/incidents?year_from=&year_to=&event_type=&state=` | accidents, newest first |
| GET | `/api/incidents/summary?...` | counts by year, type, state and cause group, totals, caveats |
| GET | `/api/simulator/scenarios` | the ten scenarios with expected rules and latest run |
| POST | `/api/simulator/scenarios/{id}/run` | run, store and return a synthetic run (optional body `{"seed": n}`) |
| GET | `/api/simulator/runs`, `/api/simulator/runs/{id}` | stored runs with rules fired |
| GET | `/api/simulator/runs/{id}/snapshots?from_s=&to_s=&stride=` | replay frames |
| GET | `/api/trains?run_id=` | trains of a run (latest by default) |
| GET | `/api/safety/events?run_id=&scenario_id=&severity=&status=&rule_id=` | rule events |
| GET | `/api/alerts?source_type=&severity=&status=&data_label=&since=` | one alert list for all sources, newest first |
| GET | `/api/alerts/{id}` | one alert |
| POST | `/api/alerts/{id}/acknowledge`, `/api/alerts/{id}/resolve` | alert lifecycle |
| WS | `/api/stream?scenario_id=S03&interval_ms=250` | live replay: `start`, one `step` per second of simulation, `end` |

Interactive documentation is served at `/docs` (Swagger UI) and `/redoc`, and the OpenAPI schema at `/openapi.json`.

## Conventions

### Pagination

Lists that can grow return one page at a time:

```json
{"items": [...], "total": 24, "limit": 50, "offset": 0}
```

`limit` and `offset` are query parameters. `total` counts every match, so the last page is reached when `offset + len(items) >= total`. Maximum `limit` values: 200 for simulator runs, 500 for alerts, incidents and safety events, 1000 for track anomalies.

### Headers

Every response, errors included, carries `X-RailGuard-Notice: research prototype; not an operational railway system`. CORS is allowed only for the origins in `RAILGUARD_CORS_ORIGINS`.

### Errors

Errors use FastAPI's standard body, `{"detail": ...}`.

| Status | When | Example `detail` |
|---|---|---|
| 404 | an id does not exist | `"alert 999999 not found"`, `"model version 7 not found"`, `"scenario S99 not found"` |
| 409 | acknowledging an alert that is already resolved | `"alert is already resolved"` |
| 422 | a parameter fails validation | a list naming the parameter, e.g. `loc: ["query", "bins"]`, `msg: "Input should be greater than or equal to 2"` |

Resolving an alert that is already resolved is allowed and returns it unchanged.

## Examples

```bash
curl -s http://localhost:8000/api/health
```

```json
{
  "status": "ok",
  "database": "ok",
  "version": "1.1.0",
  "notice": "Research prototype. Not a railway control, signalling or safety system."
}
```

```bash
curl -s "http://localhost:8000/api/alerts?status=open&limit=1"
```

```json
{
  "items": [
    {
      "id": 24,
      "source_type": "safety_rule",
      "source_id": "run10:S10-0001",
      "severity": "high",
      "title": "Simulated rule conflict: SEPARATION_WARNING (T1, T2)",
      "detail": {
        "run_id": 10,
        "scenario_id": "S10",
        "rule_id": "SEPARATION_WARNING",
        "message": "Simulated separation warning: T1 is 1785 m behind T2",
        "detected_at_s": 61.0,
        "section_id": null,
        "signal_id": null
      },
      "status": "open",
      "created_at": "2026-12-18T10:38:13",
      "acknowledged_at": null,
      "resolved_at": null,
      "data_label": "synthetic"
    }
  ],
  "total": 24,
  "limit": 1,
  "offset": 0
}
```

`source_type` is `equipment_anomaly`, `track_anomaly` or `safety_rule`. `detail` holds the ids the dashboard uses to link the alert to its evidence (see [How an alert is traced](../architecture/README.md#how-an-alert-is-traced)).

```bash
curl -s -X POST http://localhost:8000/api/alerts/24/acknowledge     # open -> acknowledged
curl -s -X POST http://localhost:8000/api/alerts/24/resolve         # -> resolved
curl -s -X POST http://localhost:8000/api/simulator/scenarios/S03/run \
     -H "Content-Type: application/json" -d '{"seed": 7}'           # store a new synthetic run
curl -s "http://localhost:8000/api/track/anomalies?confidence=high&confidence=medium&limit=5"
```

## Live replay over WebSocket

`/api/stream?scenario_id=S03&interval_ms=250` runs the scenario and sends the JSON messages below. `interval_ms` is the pause between steps, clamped to 0 to 2000 ms; it defaults to 250. The server closes the socket after the last message.

| `type` | Sent | Fields |
|---|---|---|
| `start` | once, first | `scenario_id`, `name`, `steps`, `line` (`length_m`, `sections`, `signals`), `notice`, `data_label` |
| `step` | once per simulated second | `snapshot` (`t_s`, `trains`, `occupied_sections`, `aspects`, `authorities`, `data_label`), `open_events` |
| `end` | once, last | `scenario_id`, `events` (every rule event of the run with its final status) |
| `error` | instead of `start` | `detail`; the socket then closes with code 1008 |

Each train in `snapshot.trains` has `train_id`, `route_id`, `position_m` (as reported), `true_position_m`, `speed_mps`, `acceleration_mps2`, `direction`, `train_length_m`, `status` and `reported_at_s`. A rule event has `event_id`, `rule_id`, `severity`, `train_ids`, `section_id`, `signal_id`, `message`, `detected_at_s`, `last_seen_at_s`, `status`, `resolved_at_s` and `evidence`.

A minimal client in Python, using the `websockets` package (`pip install websockets`):

```python
import asyncio
import json

import websockets


async def main() -> None:
    url = "ws://localhost:8000/api/stream?scenario_id=S03&interval_ms=0"
    async with websockets.connect(url) as ws:
        async for raw in ws:
            msg = json.loads(raw)
            if msg["type"] == "step":
                print(msg["snapshot"]["t_s"], [e["rule_id"] for e in msg["open_events"]])


asyncio.run(main())
```

The replay is computed on request and not stored. To keep a run, use `POST /api/simulator/scenarios/{id}/run`.

## Reading the answers

- `data_label` is `real` for records derived from MetroPT-3, the Zenodo track recordings or FRA Form 54, and `synthetic` for the simulator and demo data.
- Equipment and track records are **anomaly episodes**: windows whose unsupervised score passed the model's frozen threshold, merged when close together. They are not diagnosed faults or inspected defects.
- Track segments group episodes by 1 km of chainage along a route (`track_segments` table). A busy segment says where unusual vibration was recorded, not what state the track is in.
- A model's score distribution divides each episode's score by the model's frozen threshold. A shift over time is a prompt to check the data, not evidence of a fault.
- Simulator events are simulated rule conflicts in a synthetic model.
- Reseeding with `--reset` rebuilds the database and clears alert acknowledgements (ADR-0004).

## Dashboard fixtures

The dashboard tests replay responses recorded from this API on demo data. After changing a response schema, run `python -m scripts.export_api_fixtures` and commit `frontend/src/__tests__/fixtures/api.json`; `tests/test_api_fixtures.py` fails until you do.
