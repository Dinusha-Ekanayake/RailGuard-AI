# ADR-0006: Local deployment and experiment tracking

- **Status:** Accepted
- **Date:** 2026-12-16

## Context
§11.3 asks for Docker Compose with Postgres, API and frontend, then CI. §11.1 asks for MLflow records of every experiment with dataset version, configuration, seed, commit, metrics, plots and limitations.

## Decision
- One API image for the server and the seeder; a standalone Next.js image; an MLflow image built from `python:3.12-slim` with MLflow pinned to the version the `mlops` extra installs.
- Compose profiles keep the default stack small: `demo` seeds synthetic data, `mlops` adds tracking.
- Tracking logs the runners' existing output folders instead of calling MLflow inside the experiments. Telemetry is switched off by default.

## Alternatives considered
- Calling MLflow inside the experiment code: ties every run to a tracking server and makes the pipelines harder to test.
- The prebuilt MLflow image: works, but its version can drift from the client and it adds a second registry to pull from.
- Seeding inside the API's start-up: mixes a one-off load with serving and would reseed on every restart.

## Consequences
Logging is one extra flag or command. The stack is for local use only; hosting needs secrets, TLS, backups and access control first.
