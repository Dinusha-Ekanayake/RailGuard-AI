# Troubleshooting

Common problems, what causes them and how to fix them. If something here is out of date, open an issue or fix it in a pull request.

## Setup

### `uv` cannot find Python 3.12

The package needs Python 3.12 exactly (`>=3.12,<3.13`). Let uv download it:

```bash
uv python install 3.12
uv venv .venv --python 3.12
```

### Packages install into the system Python

Pass the interpreter explicitly so uv installs into the project environment: `uv pip install --python .venv/bin/python ...` (or `.venv\Scripts\python.exe` on Windows), then activate `.venv`.

### `ModuleNotFoundError: No module named 'railguard'` or `'scripts'`

Install the package in editable mode (`-e .`) and run commands from the repository root with `python -m scripts.<name>`, not `python scripts/<name>.py`.

### `ModuleNotFoundError` for matplotlib, nbformat or mlflow

These come with optional extras: `analysis` for plots and notebooks, `mlops` for MLflow. Install them with `uv pip install -e ".[analysis,mlops]"`. Tests that need an extra skip themselves when it is missing.

## Pipelines

### `SHA-256 mismatch for ...`

The raw file differs from the registered version. Download it again from the source in the [dataset register](../datasets/metadata/dataset-register.md). If the publisher has released a new version on purpose, record the new checksum in the register and the config, and note it in the DEVLOG, because results will change. `--no-checksum` on `run_exp003` and `run_fra_analysis` is meant only for test copies.

### `required column not found; add an override`

The track and FRA loaders match columns by alias. If a source file uses a name the aliases do not cover, map it in the config under `dataset.column_overrides`, for example:

```yaml
column_overrides: {timestamp: "time_ms", acc_z: "az"}
```

`override refers to a missing source column` means the name on the right does not exist in the file; check the CSV header for spelling and spaces.

### No plots in the output folder

Plots are written only when matplotlib is installed (`analysis` extra). The metrics and reports do not depend on it.

### The seeder says an input was skipped

Real mode loads only what the pipelines produced. Run the missing pipeline first (see the [command reference](cli.md)) or pass the right folder with `--exp002-dir`, `--exp003-dir` or `--fra-extract`. Use `--demo` to explore the dashboard without any raw data.

## API

### `Address already in use` on port 8000

Another process holds the port. Start on another port with `uvicorn railguard.api.main:app --port 8001` and set `NEXT_PUBLIC_API_URL` to match.

### Tables are missing or a column does not exist

The database is a cache rebuilt from pipeline outputs, with no migrations (ADR-0004). After pulling a version that changes the schema, rebuild it with `python -m scripts.seed_db --reset` (add `--demo` for demo data). Acknowledgements are lost on reset.

### Postgres URL fails with `No module named 'psycopg'`

Install the driver with `uv pip install -e ".[postgres]"` and use the `postgresql+psycopg://` scheme.

### `409 alert is already resolved`

A resolved alert cannot be acknowledged again. This is expected; list alerts with `?status=open` to see the ones still waiting.

### `422 Unprocessable Entity`

A query parameter is out of range or the wrong type, for example `bins=1` on `/api/models/{id}/scores` (allowed 2 to 50) or `period=day` (allowed `month` or `week`). The response body names the parameter.

## Dashboard

### "Could not reach the API"

The dashboard cannot call the API. Check that the API is running (`curl http://localhost:8000/api/health`), that `NEXT_PUBLIC_API_URL` in `frontend/.env.local` points to it, and restart `npm run dev` after changing the file. For a production build or the Docker image, the value is fixed at build time, so rebuild after changing it.

### The browser console shows a CORS error

The API only accepts the origins in `RAILGUARD_CORS_ORIGINS`. If the dashboard runs on a different port or host, add that origin, for example `RAILGUARD_CORS_ORIGINS=http://localhost:3000,http://localhost:3001`, and restart the API.

### Pages are empty

The database has no records of that kind. Seed it with `python -m scripts.seed_db --reset --demo`, or run the matching pipeline and seed in real mode.

### `tests/test_api_fixtures.py` fails after an API change

The recorded responses the dashboard tests use are out of date. Run `python -m scripts.export_api_fixtures` from the repository root and commit `frontend/src/__tests__/fixtures/api.json`.

### `npm ci` fails

Use Node 20 or newer, and do not edit `package-lock.json` by hand. If the lock file is out of step with `package.json`, run `npm install` once and commit the updated lock file.

## Docker

### The `seed` service exits with an error

Run `docker compose --profile demo logs seed`. A database that is not ready yet is handled by the health check, so an error here is usually a schema or data problem; `docker compose --profile demo down -v` followed by `up --build` starts from an empty volume.

### The dashboard container starts but shows "Could not reach the API"

The browser, not the container, calls the API, so `NEXT_PUBLIC_API_URL` must be an address your browser can reach (normally `http://localhost:8000`). It is a build argument: change it in `.env`, then run `docker compose build frontend`.

### Ports clash with other services

Change `API_PORT`, `DASHBOARD_PORT` or `MLFLOW_PORT` in `.env`. If you change `DASHBOARD_PORT`, update `RAILGUARD_CORS_ORIGINS` too, and if you change `API_PORT`, update `NEXT_PUBLIC_API_URL` and rebuild the dashboard.

## Quality checks

### The wording check fails

`scripts.sdd check` blocks claims the prototype cannot support, such as saying a failure was predicted, a defect confirmed or a collision prevented. Rephrase in terms of what the system does: anomaly indicators, simulated rule conflicts and historical counts. If a line must quote such a phrase, for example to forbid it, add `sdd: allow-wording` on that line.

### Coverage falls below 80%

The gate fails when `src/railguard` coverage drops below 80%. Add tests for the new code; `pytest --cov --cov-report=term-missing` lists the uncovered lines.

### `mypy` errors in new code

The project runs mypy in strict mode. Add type annotations to every function, and prefer precise types over `Any`.

### The commit message check fails in CI

CI rejects commit messages with `Co-authored-by:` or `Generated with/by` trailers. Reword the commit before opening the pull request.
