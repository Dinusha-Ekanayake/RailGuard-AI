# Plan 008: Local deployment and experiment tracking

## Approach
1. API image installs the package with the `postgres` extra in a cached layer, then copies code, configs and scripts, so the same image serves the API and runs the seeder.
2. Dashboard image builds with `output: "standalone"`; `NEXT_PUBLIC_API_URL` is a build argument because the browser calls the API directly.
3. Compose waits on health checks: Postgres before the API and seeder, the seeder (when the `demo` profile is on) before the API, the API before the dashboard.
4. Tracking reads the files the runners already write, so the experiment code stays free of MLflow and a past run can be logged later with `scripts/log_experiment.py`.
5. CI gets a stack job; the existing test job installs the `mlops` extra so the MLflow tests run there.

## Key choices (ADR-0006)
- MLflow server built from `python:3.12-slim` with a pinned MLflow, not a prebuilt image, so the version matches the client extra.
- Lists of results are flattened with their ids (`runs.E0_all.splits.test.detected`), not their positions, so metric names stay stable between runs.
- `scores.csv` is left out of artefacts: it is large and rebuilt by the runner.

## Test strategy
- Unit tests for flattening and collection; end-to-end tests run both runners with `--mlflow-uri` against a SQLite tracking store.
- The stack is checked by CI on every push, and was checked by hand on Postgres before the PR.
