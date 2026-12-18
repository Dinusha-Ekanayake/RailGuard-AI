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

Lists that can grow return `{items, total, limit, offset}`.

## Reading the answers
- `data_label` is `real` for records derived from MetroPT-3, the Zenodo track recordings or FRA Form 54, and `synthetic` for the simulator and demo data.
- Equipment and track records are **anomaly episodes**: windows whose unsupervised score passed the model's frozen threshold, merged when close together. They are not diagnosed faults or inspected defects.
- Track segments group episodes by 1 km of chainage along a route (`track_segments` table). A busy segment says where unusual vibration was recorded, not what state the track is in.
- A model's score distribution divides each episode's score by the model's frozen threshold. A shift over time is a prompt to check the data, not evidence of a fault.
- Simulator events are simulated rule conflicts in a synthetic model.
- Reseeding with `--reset` rebuilds the database and clears alert acknowledgements (ADR-0004).

## Dashboard fixtures
The dashboard tests replay responses recorded from this API on demo data. After changing a response schema, run `python -m scripts.export_api_fixtures` and commit `frontend/src/__tests__/fixtures/api.json`; `tests/test_api_fixtures.py` fails until you do.
