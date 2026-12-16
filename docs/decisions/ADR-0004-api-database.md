# ADR-0004: API database and schema management

- **Status:** Accepted
- **Date:** 2026-12-16

## Context
The API (spec 006) serves outputs the pipelines already wrote to files. It needs to run on a laptop with no services and also inside Docker Compose with Postgres (master doc §11).

## Decision
- SQLAlchemy 2 with one model module. SQLite by default (`sqlite:///./railguard.db`); Postgres through `RAILGUARD_DATABASE_URL` and the `postgres` extra (psycopg 3).
- Tables are created at start-up with `create_all`. No migration tool for now: the database is a rebuildable cache, and `python -m scripts.seed_db --reset` rebuilds it from the pipeline outputs.
- Anomalies are stored as episodes at each model's frozen threshold, not as every scored window.
- Every source table has a `data_label` column (`real` or `synthetic`).

## Alternatives considered
- Alembic migrations now: adds upkeep with no data worth migrating yet. Revisit when the database holds anything that cannot be rebuilt, such as alert acknowledgements that must survive a reseed.
- Serving files directly: no filtering, paging or joins, and no place for the alert lifecycle.

## Consequences
A schema change needs a reseed. Alert acknowledgements are lost on `--reset`; this is acceptable for a research prototype and is stated in the API guide.
