# Plan 006: Backend API and database

## Approach
1. Tables first (`db/models.py`) following §9.3, with `data_label` on each source table and JSON for nested simulator state. Indexes on the columns the dashboard filters by.
2. `Database` wraps the engine and session factory; SQLite enables foreign keys; in-memory SQLite uses one shared connection for tests.
3. Repositories hold every query; routes only validate input and shape output with Pydantic schemas (`from_attributes`).
4. The simulator service loads scenarios and rule thresholds once, runs a scenario through `run_scenario` from spec 005 and stores everything, adding one alert per rule event. The WebSocket replays a scenario step by step without storing it.
5. The ingest service reuses `alert_episodes` from spec 002 so equipment and track episodes are built the same way as in the experiments, at each model's frozen threshold.
6. `create_app(settings, database)` makes the app testable without globals; `railguard.api.main:app` is the uvicorn entry point.

## Key choices
- **No Alembic yet** (ADR-0004): tables are created at start-up; the seeder rebuilds the database from files with `--reset`. The database is a cache of pipeline outputs, not a system of record.
- **Episodes, not rows:** the API stores anomaly episodes (merged windows) rather than every scored window, which keeps the database small and matches how alerts are evaluated.
- **Readings resampled** to 30 minute means by default (configurable) so the full MetroPT-3 year fits comfortably in SQLite.
- Times are stored without a time zone, in the dataset's own clock (MetroPT-3 does not state its zone; see R10).

## Test strategy
- Module-scoped client with demo data and all ten scenarios for the read endpoints.
- Fresh in-memory clients for empty-database and health cases.
- An end-to-end seeder test drives the real CLIs (`run_exp002`, `run_exp003`, `run_fra_analysis`) on synthetic inputs.
