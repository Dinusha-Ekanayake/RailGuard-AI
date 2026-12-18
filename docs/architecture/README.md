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
    subgraph Sim["Synthetic operations (src/railguard/simulator, safety_rules)"]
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
| Simulator and rules | `src/railguard/simulator`, `safety_rules`; `configs/scenarios`, `configs/safety_rules.yaml` | Ten scenarios, ten rules, alert lifecycle; expected outcomes stored and checked in CI | ADR-0003 |
| API and database | `src/railguard/api`; `scripts/seed_db.py` | SQLAlchemy tables with a `data_label` on every source table (including `track_segments`, 1 km bands of chainage), read endpoints, alert lifecycle, simulator runs and replay | ADR-0004 |
| Dashboard | `frontend/` | Seven pages; every alert links to the record that raised it | ADR-0005 |
| Deployment and tracking | `docker-compose.yml`, `docker/`, `src/railguard/tracking.py` | Postgres stack with `demo` and `mlops` profiles; experiment outputs logged to MLflow | ADR-0006 |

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
