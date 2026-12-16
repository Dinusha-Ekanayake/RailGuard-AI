# Spec 006: Backend API and database

- **Status:** Implemented (2026-12-16)
- **Master doc refs:** §9.1, §9.2, §9.3, §11, §14 (Phase 6), §16.1 (R06, R07)
- **Branch:** `feature/006-backend-api`

## Problem / why
The pipelines from specs 002 to 005 write files. A dashboard needs one place to ask for equipment readings and anomalies, track anomalies with their location confidence, accident statistics, simulator runs and one list of alerts. The API has to keep real and synthetic records apart, say what each score means and never look like an operational interface.

## Scope
### In scope
- **Package** `railguard.api`: settings from `RAILGUARD_*` variables, SQLAlchemy tables for every §9.3 entity plus `simulation_runs`, repositories (queries), services (simulator runs, ingestion) and FastAPI routes.
- **Endpoints** (all under `/api`): `health`, `overview`, `datasets`, `models`, `equipment`, `equipment/{id}`, `equipment/{id}/readings`, `equipment/{id}/anomalies`, `track/anomalies`, `track/summary`, `incidents`, `incidents/summary`, `simulator/scenarios`, `POST simulator/scenarios/{id}/run`, `simulator/runs`, `simulator/runs/{id}`, `simulator/runs/{id}/snapshots`, `trains`, `safety/events`, `alerts`, `alerts/{id}`, `POST alerts/{id}/acknowledge`, `POST alerts/{id}/resolve` and the WebSocket `stream`.
- **Seeder** `python -m scripts.seed_db`: real mode loads MetroPT-3 readings (resampled), equipment anomaly episodes from EXP-002 scores, track anomaly episodes from EXP-003 scores, FRA accidents from the Parquet extract and model versions from metrics files, skipping and listing anything missing. `--demo` writes labelled synthetic records instead. Simulator scenarios always run.
- `scripts/run_exp002.py` also writes a gitignored `scores.csv` for the seeder.

### Non-goals
- Authentication and multi-user access (local research tool).
- Migrations (see ADR-0004); live ingestion; any write path into the source data.
- Model training inside the API.

## Requirements
- REQ-006-01: Every record that can be real or synthetic carries `data_label`; simulator records are always `synthetic`.
- REQ-006-02: Anomaly alerts say "anomaly detected" and track alerts say the data is unlabelled; rule alerts say "Simulated rule conflict". No response claims a fault, defect or prevented collision.
- REQ-006-03: Every HTTP response carries the header `X-RailGuard-Notice`.
- REQ-006-04: Real mode never invents records: a missing input is skipped and reported.
- REQ-006-05: Running a scenario stores run, trains, every snapshot, every rule event and one alert per event; the result matches the rule engine.
- REQ-006-06: SQLite by default; Postgres through `RAILGUARD_DATABASE_URL` with the `postgres` extra.
- REQ-006-07: Alert lifecycle open, acknowledged, resolved; a resolved alert cannot be acknowledged.

## Acceptance criteria
- [x] AC-01: API tests cover every endpoint on demo data, filters, paging, 404 and 422 answers, the alert lifecycle and the WebSocket replay.
- [x] AC-02: The OpenAPI schema lists every §9.2 endpoint.
- [x] AC-03: A seeder test runs the real EXP-002, EXP-003 and FRA pipelines on synthetic inputs, seeds in real mode and reads the result through the API.
- [x] AC-04: Missing inputs are listed as skipped; demo seeding with `--reset` is repeatable.
- [x] AC-05: Ruff, mypy strict and pytest green; coverage at least 80%.

## Data caveats & safety boundary
- Simulator endpoints run a synthetic model for study only. They are not, and must not be connected to, any signalling or train control system.
- Equipment and track scores are unsupervised; the API reports them as anomalies with their thresholds, never as faults or defects.
- Accident figures are counts with the FRA caveats attached to every summary.
