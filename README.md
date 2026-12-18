# RailGuard AI

Railway safety analytics research prototype: equipment and track anomaly detection on public datasets, descriptive analysis of historical accidents, and a deterministic rule engine that monitors a synthetic train simulator for signalling and movement-authority conflicts. A FastAPI service and a Next.js dashboard bring the results together, and every alert links back to the record that raised it.

> **Safety statement.** RailGuard AI is a decision-support research prototype. It must not connect to or issue commands to real railway control equipment. ML outputs never override the deterministic rule engine. Simulated data is always labelled synthetic.

**Version:** 1.1.0 · **Python:** 3.12 · **Node:** 20 or newer (22 in CI) · **Licence:** MIT

## Contents

- [Why this project exists](#why-this-project-exists)
- [What it does](#what-it-does)
- [Architecture at a glance](#architecture-at-a-glance)
- [Repository layout](#repository-layout)
- [Quick start with Docker](#quick-start-with-docker)
- [Local development setup](#local-development-setup)
- [Running the pipelines on real data](#running-the-pipelines-on-real-data)
- [Testing and quality checks](#testing-and-quality-checks)
- [Configuration](#configuration)
- [Documentation map](#documentation-map)
- [Contributing](#contributing)
- [Data sources and licences](#data-sources-and-licences)

## Why this project exists

Recent high-speed rail collisions have been attributed to signalling failures combined with control-centre human error. No public dataset offers synchronised train positions, signal aspects and movement authorities that could be used to "predict" such an event. RailGuard AI therefore splits the problem in two:

- **Machine learning** handles what public data supports: anomaly detection on equipment and track sensor data, and patterns in historical accident records.
- **A deterministic, tested rule engine** runs over a transparent simulator. It covers signalling and authority conflicts such as a train approaching an occupied block or passing a signal at stop.

The two parts feed separate alert sources. A model score can never change or suppress a rule-engine result.

## What it does

| Part | Data | Status | Read more |
|---|---|---|---|
| Equipment anomalies: E0 robust z-score and E1 Isolation Forest, alert episodes and event-level metrics | MetroPT-3 compressor sensors (real) | Run on the full dataset | [EXP-002](docs/experiments/EXP-002-metropt-baselines.md) |
| Track vibration anomalies with GPS chainage, location confidence and 1 km route segments | Zenodo 17607068 (real) | Built and tested on synthetic data with the same columns; full run pending | [EXP-003](docs/experiments/EXP-003-track-vibration.md) |
| Historical accident analysis: report-to-accident grain, counts by year, type, cause group and state | FRA Form 54 (real) | Built and tested on synthetic data; full run pending | [Dataset card](docs/datasets/fra_form54.md) |
| Train simulator and rule engine: 10 scenarios, 10 rules, alert lifecycle | Synthetic | All scenarios match their stored expectations | [Simulator guide](docs/simulation/README.md) |
| REST and WebSocket API over SQLite or Postgres | All of the above | Complete | [API guide](docs/api/README.md) |
| Research dashboard with seven pages and evidence links | All of the above | Complete | [Dashboard guide](frontend/README.md) |
| Docker stack, MLflow tracking, CI with dependency audit | | Complete | [Deployment guide](docs/deployment/README.md) |

The [final report](docs/report.md) has the methods and results, and [limitations](docs/limitations.md) says what the results can and cannot support.

## Architecture at a glance

```mermaid
flowchart LR
    RAW[Public datasets<br/>datasets/raw, not in git] --> PIPE[Offline pipelines<br/>scripts/run_*]
    PIPE --> OUT[Experiment outputs<br/>docs/experiments, datasets/processed]
    SCN[Scenario YAML<br/>configs/scenarios] --> SIM[Simulator + rule engine]
    OUT --> SEED[scripts/seed_db]
    SIM --> SEED
    SEED --> DB[(SQLite or Postgres)]
    DB --> API[FastAPI<br/>REST + WebSocket]
    SIM --> API
    API --> UI[Next.js dashboard]
    OUT -. optional .-> MLF[(MLflow)]
```

Pipelines run offline and write files. The seeder loads those files into the database, the API serves them, and the dashboard reads only from the API. The [architecture guide](docs/architecture/README.md) covers each component, the data model and how an alert is traced to its evidence.

## Repository layout

```text
.
├── configs/                 Experiment, rule-engine and scenario configuration (YAML)
│   └── scenarios/           S01 to S10 synthetic scenarios with expected outcomes
├── datasets/
│   ├── metadata/            Dataset register: sources, licences, SHA-256 checksums
│   ├── processed/           Derived extracts written by the pipelines (gitignored content)
│   └── raw/                 Downloaded raw files (gitignored, never modified)
├── docker/                  API and MLflow Dockerfiles
├── docs/                    Guides, experiment cards, dataset cards, ADRs, report, logs
├── frontend/                Next.js and TypeScript dashboard with Vitest tests
├── notebooks/               EDA notebooks 01 (MetroPT-3), 02 (track), 03 (FRA)
├── scripts/                 Command-line entry points (pipelines, seeder, checks)
├── specs/                   One folder per phase: spec, plan and tasks
├── src/railguard/           The Python package
│   ├── api/                 FastAPI app, database models, routes, services
│   ├── data/                Dataset loaders, column aliases, failure-window labels
│   ├── evaluation/          Splits, thresholds, alert episodes, event metrics
│   ├── features/            Trailing-window features for equipment data
│   ├── fra/                 FRA Form 54 accident grain and summaries
│   ├── models/              E0 and E1 baseline models
│   ├── preprocessing/       Quality reports and gap segmentation
│   ├── safety_rules/        Rule engine, rules, kinematics
│   ├── simulation/          Line model, scenarios, simulator
│   ├── track/               Track features, GPS alignment, stability checks
│   └── tracking.py          MLflow logging of experiment outputs
├── tests/                   Pytest suite with synthetic data builders
├── docker-compose.yml       Local stack with demo and mlops profiles
└── pyproject.toml           Package metadata, dependencies and tool settings
```

## Quick start with Docker

Needs Docker with Compose v2. Everything in the demo is synthetic and labelled as such.

```bash
cp .env.example .env                     # optional: change ports or the local password
docker compose --profile demo up --build
```

| Service | Address |
|---|---|
| Dashboard | http://localhost:3000 |
| API and interactive OpenAPI page | http://localhost:8000/docs |
| MLflow (add `--profile mlops`) | http://localhost:5000 |

The [demo script](docs/demo-script.md) walks through the dashboard in about ten minutes. Stop the stack with `docker compose --profile demo down`, and add `-v` to delete the database volume.

## Local development setup

### Prerequisites

- Python 3.12 and [uv](https://docs.astral.sh/uv/)
- Node.js 20 or newer with npm (CI uses Node 22)
- Git; Docker is optional and only needed for the container stack

### Python environment

**macOS or Linux**

```bash
uv venv .venv --python 3.12
uv pip install --python .venv/bin/python -e ".[dev,analysis,mlops]"
source .venv/bin/activate
python -m scripts.sdd check
```

**Windows (PowerShell)**

```powershell
uv venv .venv --python 3.12
uv pip install --python .venv\Scripts\python.exe -e ".[dev,analysis,mlops]"
.venv\Scripts\Activate.ps1
python -m scripts.sdd check
```

| Extra | Adds | Needed for |
|---|---|---|
| `dev` | pytest, coverage, ruff, mypy, pre-commit, type stubs, HTTP test client | tests and checks |
| `analysis` | matplotlib, seaborn, JupyterLab, xgboost, SHAP, ucimlrepo | plots, EDA notebooks and later model work |
| `mlops` | MLflow | `--mlflow-uri` and `scripts.log_experiment` |
| `postgres` | psycopg | a Postgres `RAILGUARD_DATABASE_URL` outside Docker |

Optionally install the Git hooks with `pre-commit install`.

### Run the API and dashboard without Docker

```bash
python -m scripts.seed_db --reset --demo         # synthetic demo data into ./railguard.db
uvicorn railguard.api.main:app --reload          # API on http://localhost:8000
```

In a second terminal:

```bash
cd frontend
npm ci
cp .env.example .env.local                       # NEXT_PUBLIC_API_URL=http://localhost:8000
npm run dev                                      # dashboard on http://localhost:3000
```

## Running the pipelines on real data

The repository never contains raw data. Download the files listed in the [dataset register](datasets/metadata/dataset-register.md) into `datasets/raw/` and check their SHA-256 checksums; every runner verifies the checksum before it starts.

```bash
# Equipment: MetroPT-3 quality report, then EXP-002
python -m scripts.metropt3_quality_report --csv "datasets/raw/metropt+3+dataset/MetroPT3(AirCompressor).csv" \
  --windows configs/metropt3_failure_windows.yaml \
  --report-out docs/datasets/metropt3_quality.json --parquet-out datasets/processed/metropt3.parquet
python -m scripts.run_exp002 --csv "datasets/raw/metropt+3+dataset/MetroPT3(AirCompressor).csv" \
  --windows configs/metropt3_failure_windows.yaml --config configs/exp002_metropt_baselines.yaml \
  --out docs/experiments/exp002 --sha256 db30ccb4ea402e3c8bf2c99db06e288d4f2a772f6928f9dbe26a920d69793e24

# Track vibration (EXP-003) and FRA Form 54
python -m scripts.run_exp003 --out docs/experiments/exp003
python -m scripts.run_fra_analysis

# Synthetic scenarios, then load everything into the database
python -m scripts.run_scenarios --out docs/simulation/scenario-report.json
python -m scripts.seed_db --reset
```

Add `--mlflow-uri http://localhost:5000` to `run_exp002` or `run_exp003` to record the run in MLflow. The [command reference](docs/cli.md) lists every option and output.

### EDA notebooks

`notebooks/` holds three exploratory notebooks: MetroPT-3 (01), the track recordings (02) and FRA Form 54 (03). Each calls only `railguard` functions, so the notebooks and the pipelines share one implementation. `python -m scripts.build_eda_notebook` writes any notebook that is missing, and `--force` rebuilds them. Open them in JupyterLab with the raw files in place:

```bash
jupyter lab notebooks/
```

## Testing and quality checks

```bash
python -m scripts.sdd check        # ruff, format, mypy, pytest with coverage, wording check
cd frontend && npm run check       # TypeScript check and Vitest tests
```

The suite has 343 Python tests (plus 4 slow tests that need the raw datasets) and 36 dashboard tests, with about 98% line coverage on `src/railguard`. CI runs five jobs on every push and pull request: repository hygiene, Python lint and tests, dashboard checks and build, a dependency audit, and a Docker stack smoke test. See the [testing guide](docs/testing.md).

## Configuration

Runtime settings come from environment variables (`RAILGUARD_DATABASE_URL`, `RAILGUARD_CORS_ORIGINS`, `NEXT_PUBLIC_API_URL` and others), and pipeline behaviour from YAML files in `configs/`. The [configuration reference](docs/configuration.md) lists every setting with its default.

## Documentation map

| Topic | Document |
|---|---|
| All documentation in one index | [docs/README.md](docs/README.md) |
| System design, data model, alert tracing | [Architecture](docs/architecture/README.md) |
| Endpoints, parameters, errors, WebSocket | [API guide](docs/api/README.md) |
| Dashboard pages and development | [Dashboard guide](frontend/README.md) |
| Docker stack, MLflow, operations | [Deployment guide](docs/deployment/README.md) |
| Every script and option | [Command reference](docs/cli.md) |
| Environment variables and YAML files | [Configuration reference](docs/configuration.md) |
| Test layout, CI and how to add tests | [Testing guide](docs/testing.md) |
| Common problems and fixes | [Troubleshooting](docs/troubleshooting.md) |
| Scenarios and rules | [Simulator guide](docs/simulation/README.md) |
| Methods and results | [Final report](docs/report.md) · [Limitations](docs/limitations.md) |
| Source of truth | [Master document](docs/RailGuard_AI_Project_Master_Document.docx) with [errata](docs/master-doc-errata.md) |
| History | [CHANGELOG](CHANGELOG.md) · [DEVLOG](docs/logs/DEVLOG.md) · [Decisions](docs/decisions/) · [Risks](docs/risk-register.md) |

## Contributing

Work is spec-driven: each phase has a spec, plan and task list under `specs/`, and code changes arrive through pull requests into `dev` with green CI. Read [CONTRIBUTING.md](CONTRIBUTING.md) for the workflow, branch names, commit style and the pull request checklist.

## Data sources and licences

| Dataset | Licence | Reference |
|---|---|---|
| MetroPT-3 (UCI #791) | CC BY 4.0 | DOI 10.24432/C5VW3R |
| Train track environmental data (Zenodo 17607068) | CC BY 4.0 | DOI 10.5281/zenodo.17607068 |
| FRA Form 54 rail equipment accident data | US Government Works | data.transportation.gov dataset 85tf-25kj |

The code is released under the MIT licence; see [LICENSE](LICENSE). Datasets keep their own licences and are not redistributed here.
