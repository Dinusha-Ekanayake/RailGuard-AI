# Architecture

RailGuard AI is a research prototype that runs on one machine. It has four parts: offline pipelines that turn public datasets into results, a database and API that serve those results, a deterministic rule engine over a synthetic simulator, and a dashboard for investigating alerts.

```mermaid
flowchart LR
    subgraph Data["Public datasets (datasets/raw, not in git)"]
        A[MetroPT-3 compressor CSV]
        B[Zenodo 17607068 track vibration]
        C[FRA Form 54 CSV]
    end
    subgraph Pipelines["Offline pipelines (scripts/)"]
        P2[run_exp002: E0 robust z-score, E1 Isolation Forest]
        P3[run_exp003: track features, GPS alignment, E0 and E1]
        P4[run_fra_analysis: accident grain, descriptive counts]
    end
    subgraph Sim["Synthetic operations (src/railguard/simulation, safety_rules)"]
        S[Scenarios S01 to S10] --> SIM[Simulator] --> RE[Deterministic rule engine]
    end
    A --> P2
    B --> P3
    C --> P4
    P2 & P3 --> OUT[docs/experiments outputs]
    P4 --> FX[datasets/processed extract]
    OUT -. optional .-> ML[(MLflow tracking)]
    OUT & FX & A --> SEED[seed_db]
    RE --> SEED
    SEED --> DB[(SQLite or Postgres)]
    DB --> API[FastAPI: REST and WebSocket replay]
    RE --> API
    API --> UI[Next.js dashboard]
```

## Components

| Part | Code | What it does | Key decision |
|---|---|---|---|
| Equipment pipeline | `src/railguard/data`, `features`, `models`, `evaluation`; `scripts/run_exp002.py` | Trailing-window features, chronological splits, E0 and E1 scores, alert episodes, event-level metrics | ADR-0002 |
| Track pipeline | `src/railguard/track`; `scripts/run_exp003.py` | Alias-based loader, 1, 2 and 5 s features, GPS chainage with a location confidence, stability checks | spec 003 |
| Accident analysis | `src/railguard/fra`; `scripts/run_fra_analysis.py` | Merges linked reports into accidents, separates context from post-event fields, counts only | spec 004 |
| Simulator and rules | `src/railguard/simulation`, `safety_rules`; `configs/scenarios`, `configs/safety_rules.yaml` | Ten scenarios, ten rules, alert lifecycle; expected outcomes stored and checked in CI | ADR-0003 |
| API and database | `src/railguard/api`; `scripts/seed_db.py` | SQLAlchemy tables with a `data_label` on every source table (including `track_segments`, 1 km bands of chainage), read endpoints, alert lifecycle, simulator runs and replay | ADR-0004 |
| Dashboard | `frontend/` | Seven pages; every alert links to the record that raised it | ADR-0005 |
| Deployment and tracking | `docker-compose.yml`, `docker/`, `src/railguard/tracking.py` | Postgres stack with `demo` and `mlops` profiles; experiment outputs logged to MLflow | ADR-0006 |

The repository layout is shown in the [project README](../../README.md#repository-layout).

## Design principles

- **Reproducible from source.** Every result comes from a public dataset with a registered SHA-256, a YAML config and a seed. The database is a cache that `seed_db` rebuilds from those outputs, so it needs no migrations (ADR-0004).
- **Honest by construction.** Real and synthetic records carry a `data_label` in every table and on every page. Missing inputs are skipped and reported, never filled with made-up data. A wording check in CI blocks claims the results cannot support.
- **Rules and models stay separate.** Safety events come only from the deterministic rule engine. ML scores are kept in their own alert sources and can only annotate a rule event.
- **Leakage-safe evaluation.** Equipment features use trailing windows only, splits are chronological (fit, validation, test), failure and pre-event rows are kept out of fitting, and thresholds are frozen on validation data before the test period is scored (ADR-0002, EXP-002).
- **Small and local.** One process for the API, SQLite by default and Postgres in Docker, a dashboard with no charting dependency, and nothing that needs a cloud account.

## Data flow

1. **Pipelines** read raw files from `datasets/raw/`, check their SHA-256, and write scores, episodes, metrics and plots to `docs/experiments/exp002`, `docs/experiments/exp003` and `datasets/processed/fra_accidents.parquet`. With `--mlflow-uri`, the same outputs are logged to MLflow.
2. **The seeder** (`scripts/seed_db.py`, logic in `src/railguard/api/services/ingest.py`) creates the tables and loads those outputs: MetroPT-3 readings resampled to 30-minute summaries by default, anomaly episodes at each model's frozen threshold, track episodes with their 1 km segment, accidents, and one stored run of every simulator scenario. It creates one alert per anomaly episode and per rule event. In `--demo` mode it generates small synthetic versions of each instead.
3. **The API** (`src/railguard/api`) serves those tables read-only, except for the alert lifecycle and new simulator runs. Each request opens a SQLAlchemy session; the scenario library and rule thresholds load once at start-up.
4. **The dashboard** calls the API from the browser and builds each alert's evidence link from the ids in `alert.detail`.

For a simulator run requested through the API (`POST /api/simulator/scenarios/{id}/run`), the service runs the scenario through the rule engine, stores the run, its trains, one snapshot per step and every rule event, and creates an alert for each event. The WebSocket replay runs the same code but stores nothing.

## Data model

All tables are defined in `src/railguard/api/db/models.py`. Every table that holds source data has a `data_label` column (`real` or `synthetic`).

| Table | One row per | Links to |
|---|---|---|
| `datasets` | registered dataset (name, source, version, checksum, licence) | |
| `equipment` | monitored unit, such as the MetroPT-3 air compressor | `datasets` |
| `sensor_readings` | one signal value at one time (resampled) | `equipment` |
| `model_versions` | trained model with metrics, status and limitations | |
| `model_predictions` | equipment anomaly episode: window, peak score, frozen threshold, explanation | `model_versions`, `equipment` |
| `track_segments` | 1 km chainage band of a route | |
| `track_anomalies` | track anomaly episode with location and location confidence | `model_versions`, `track_segments` |
| `historical_incidents` | FRA accident (merged from linked reports) | |
| `simulation_runs` | stored run of a scenario, with seed and pass or fail | |
| `trains` | train in a run, with its final state | `simulation_runs` |
| `simulator_snapshots` | one replay frame (one simulated second) | `simulation_runs` |
| `safety_events` | rule event with severity, detection time and evidence | `simulation_runs` |
| `alerts` | one alert from any source, with its lifecycle status | source ids in `detail` |

## Alert lifecycle

Alerts come from three sources, each with its own severity rule:

| `source_type` | Created from | Severity |
|---|---|---|
| `equipment_anomaly` | an equipment anomaly episode | `high` when the peak score is at least twice the threshold, otherwise `medium` |
| `track_anomaly` | a track anomaly episode | same rule as equipment |
| `safety_rule` | a rule event in a stored simulator run | the rule's severity (`critical`, `high` or `medium`) |

```mermaid
stateDiagram-v2
    [*] --> open
    open --> acknowledged: POST /acknowledge
    open --> resolved: POST /resolve
    acknowledged --> resolved: POST /resolve
    resolved --> resolved: POST /resolve (no change)
```

Acknowledging a resolved alert returns `409`. The lifecycle is stored only in the database, so `seed_db --reset` clears it. Rule events inside a simulator run have their own lifecycle, described in the [simulator guide](../simulation/README.md#event-lifecycle).

## How an alert is traced

Every alert stores the ids of the record that raised it in `detail`, and the dashboard's evidence link is built from those ids (`frontend/src/lib/evidence.ts`):

- **Equipment anomaly:** `equipment_id`, `prediction_id` and the scored window. The equipment page shows the anomaly episode and the readings inside that window.
- **Track anomaly:** `track_anomaly_id`. The track page highlights that episode with its chainage and location confidence.
- **Safety rule:** `run_id`, `scenario_id`, `rule_id` and `detected_at_s`. The simulator page opens that stored run at the frame where the rule fired.

`tests/test_end_to_end.py` checks each of these paths through the API, and checks that a rule alert's run matches the stored scenario report.

## Safety boundary

- Nothing connects to, or sends commands to, real railway equipment. The rule engine runs only on synthetic simulator state.
- ML scores never change or suppress a rule-engine result; the two feed separate alert sources.
- Every API response carries an `X-RailGuard-Notice` header, and every dashboard page shows the research prototype notice.
- Synthetic records are labelled `synthetic` in every table and on every page that shows them.
