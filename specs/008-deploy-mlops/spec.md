# Spec 008: Local deployment and experiment tracking

- **Status:** Implemented (2026-12-16)
- **Master doc refs:** §11.1, §11.3 (Phases 2 and 3), §13, §14 (Phase 8)
- **Branch:** `feature/008-deploy-mlops`

## Problem / why
The API, dashboard and pipelines run from a developer's checkout. A reviewer should be able to start the whole prototype with one command, and every experiment run should be recorded with its data checksum, configuration, commit, metrics, plots, task and limitations.

## Scope
### In scope
- Images: `docker/api.Dockerfile` (API and seeder), `frontend/Dockerfile` (standalone Next.js), `docker/mlflow.Dockerfile` (tracking server). All run as non-root users and have health checks.
- `docker-compose.yml`: Postgres 16, API, dashboard; profile `demo` adds a one-shot seeder with labelled synthetic records and all scenarios; profile `mlops` adds MLflow on port 5000. Settings in `.env` (`.env.example`).
- `railguard.tracking`: logs a runner's output folder to MLflow (parameters from `run_info.json`, every number in `metrics.json`, artefacts except `scores.csv`, tags for task, limitations, data label and notice).
- `scripts/log_experiment.py` and `--mlflow-uri` on `run_exp002` and `run_exp003`; optional extra `mlops`.
- CI: pytest runs with MLflow installed; a stack job builds every image, starts the demo stack and MLflow, and checks the API, all dashboard pages and the tracking server.

### Non-goals
- Hosted deployment, TLS, secrets management, backups and access control (§11.3 Phase 4, after those are designed).
- Model registry promotion; models are refit by the runners, not served.

## Requirements
- REQ-008-01: `docker compose --profile demo up` gives a working API on Postgres and a dashboard with no other steps.
- REQ-008-02: No secret is committed; the Postgres password is a local default overridable in `.env`.
- REQ-008-03: An MLflow run carries the dataset SHA-256, seed, configuration and commit as parameters and the task and limitations as tags.
- REQ-008-04: MLflow usage reporting is off unless the user turns it on.
- REQ-008-05: The pipelines do not import MLflow; tracking stays optional.

## Acceptance criteria
- [x] AC-01: The demo stack starts healthy on Postgres; the seeder loads every table; API endpoints and dashboard pages answer (checked locally and in CI).
- [x] AC-02: Tests log both runners' outputs to MLflow and read back metrics, parameters, tags and artefacts.
- [x] AC-03: The MLflow server image starts healthy and accepts a logged run.
- [x] AC-04: `python -m scripts.sdd check` passes.

## Data caveats & safety boundary
- The stack is for one person on their own machine. Do not expose it to a network as an operational interface (§11.3).
- Demo records are synthetic and labelled so in every table.
