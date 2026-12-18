# RailGuard AI

Railway safety analytics, equipment and track anomaly detection, and simulated collision-risk monitoring. This is an academic and portfolio **research prototype**.

> **Safety statement:** RailGuard AI is a decision-support research prototype. It must not connect to or issue commands to real railway control equipment. ML outputs never override the deterministic rule engine. Simulated data is always labelled synthetic.

## Why

Recent high-speed rail collisions have been attributed to signalling failures combined with control-centre human error. No public dataset offers synchronised train positions, signals and movement authorities that could be used to "predict" such an event. RailGuard AI therefore splits the problem in two:

- **ML** handles what the public data supports: equipment and track anomaly detection, and historical accident patterns.
- **A deterministic, tested rule engine** runs over a transparent simulator. It covers signalling and authority conflicts such as a train approaching an occupied block or passing a restrictive signal.

## What it does

| Part | Data | Status |
|---|---|---|
| Equipment anomalies (E0 robust z-score, E1 Isolation Forest) | MetroPT-3 compressor sensors | Run on the real data: [EXP-002](docs/experiments/EXP-002-metropt-baselines.md) |
| Track vibration anomalies with GPS chainage | Zenodo 17607068 | Built and tested; real run pending: [EXP-003](docs/experiments/EXP-003-track-vibration.md) |
| Historical accident analysis | FRA Form 54 | Built and tested; real run pending: [dataset card](docs/datasets/fra_form54.md) |
| Simulator and rule engine (10 scenarios, 10 rules) | Synthetic | All scenarios pass: [catalogue](docs/simulation/README.md) |
| API, database and dashboard with evidence links | All of the above | [API guide](docs/api/README.md), [dashboard](frontend/README.md) |
| Docker stack, MLflow tracking, CI | | [Deployment guide](docs/deployment/README.md) |

The [final report](docs/report.md) has the methods and results, and [limitations](docs/limitations.md) says what the results can and cannot support.

## Quick start with Docker

Needs Docker with Compose. Everything in the demo is synthetic and labelled so.

```bash
docker compose --profile demo up --build
```

- Dashboard: http://localhost:3000
- API and OpenAPI page: http://localhost:8000/docs
- Add `--profile mlops` for MLflow at http://localhost:5000.

The [demo script](docs/demo-script.md) walks through it in about 10 minutes. Stop with `docker compose --profile demo down -v`.

## Development setup

Python 3.12 with [uv](https://docs.astral.sh/uv/), and Node 22 for the dashboard.

**Windows (PowerShell)**

```powershell
uv venv .venv --python 3.12
uv pip install --python .venv\Scripts\python.exe -e ".[dev,analysis,mlops]"
.venv\Scripts\python -m scripts.sdd check
```

**macOS or Linux**

```bash
uv venv .venv --python 3.12
uv pip install --python .venv/bin/python -e ".[dev,analysis,mlops]"
.venv/bin/python -m scripts.sdd check
```

`scripts.sdd check` runs ruff, formatting, mypy, the tests with coverage and the wording check. Run the API and dashboard without Docker:

```bash
python -m scripts.seed_db --reset --demo        # SQLite file railguard.db
uvicorn railguard.api.main:app --reload         # http://localhost:8000
cd frontend && npm ci && npm run dev            # http://localhost:3000
```

## Data and pipelines

Download the raw files listed in the [dataset register](datasets/metadata/dataset-register.md) into `datasets/raw/` and check their SHA-256. The repository never contains raw data.

```bash
python -m scripts.run_exp002 --csv "datasets/raw/metropt+3+dataset/MetroPT3(AirCompressor).csv" \
  --windows configs/metropt3_failure_windows.yaml --config configs/exp002_metropt_baselines.yaml \
  --out docs/experiments/exp002 --sha256 db30ccb4ea402e3c8bf2c99db06e288d4f2a772f6928f9dbe26a920d69793e24
python -m scripts.run_exp003 --out docs/experiments/exp003
python -m scripts.run_fra_analysis
python -m scripts.run_scenarios --out docs/simulation/scenario-report.json
python -m scripts.seed_db --reset                # load the real outputs into the database
```

Add `--mlflow-uri http://localhost:5000` to the EXP-002 and EXP-003 runners to record the run in MLflow.

The EDA notebooks in `notebooks/` cover MetroPT-3 (01), the track recordings (02) and FRA Form 54 (03). `python -m scripts.build_eda_notebook` writes any that are missing; add `--force` to rebuild them. Open them in JupyterLab (`pip install -e ".[analysis]"`) with the raw files in place.

## Project docs

- [Master document](docs/RailGuard_AI_Project_Master_Document.docx): the source of truth, with [errata](docs/master-doc-errata.md)
- [Architecture](docs/architecture/README.md) · [Final report](docs/report.md) · [Limitations](docs/limitations.md) · [Demo script](docs/demo-script.md)
- [CONTRIBUTING.md](CONTRIBUTING.md): workflow, branches, conventions
- [specs/](specs/): spec-driven phase specs
- [DEVLOG](docs/logs/DEVLOG.md) · [CHANGELOG](CHANGELOG.md) · [Decisions](docs/decisions/) · [Risks](docs/risk-register.md)

## Licence

MIT. See [LICENSE](LICENSE). Datasets keep their own licences.
