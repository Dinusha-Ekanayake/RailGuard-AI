# Changelog

Format: [Keep a Changelog](https://keepachangelog.com/en/1.1.0/). Versioning: SemVer, with milestone tags on `main`.

## [Unreleased]
### Added
- Playwright end-to-end tests (`npm run e2e` in `frontend/`) that click through every dashboard page, the alert actions, the evidence links and the simulator replay against the real API on demo data.

### Documentation
- New guides: documentation index (`docs/README.md`), command reference (`docs/cli.md`), configuration reference, testing guide and troubleshooting guide.
- Rewrote the project README with setup for macOS, Linux and Windows, a repository layout and a documentation map.
- Expanded the architecture guide (design principles, data flow, data model, alert lifecycle), the API guide (pagination, errors, examples, WebSocket messages), the simulator guide (rules, event lifecycle, scenario file format, adding a scenario), the deployment guide (services, settings, everyday commands, security notes), the dashboard guide and the contributing guide.
- Fixed the simulator package path in the architecture guide (`src/railguard/simulation`).

## [1.1.0] - 2026-12-18
### Added
- Gaps against the master doc closed (spec 010): `track_segments` table with 1 km route segments and `segment_id` on track anomalies; `GET /api/track/segments` and `GET /api/models/{id}/scores` (score-to-threshold distribution with a monthly or weekly summary); route map, score along the route and anomalies per segment on the track page; score distribution on the model page.
- EDA notebooks for the track recordings (02) and FRA Form 54 (03), built by `scripts/build_eda_notebook.py`, which now leaves existing notebooks alone unless `--force` is given. Their code is tested on synthetic data.
- Dependency audit job in CI: `pip-audit` on the Python packages and `npm audit` (high and above) on the dashboard's runtime packages.
- Tests for the check command's CLI and step runner, the CI workflow's jobs, and the notebook builder.

### Changed
- `AGENTS.md` replaced by `CONTRIBUTING.md`, a contributing guide for people; local tool configuration and helper scripts removed, so `scripts.sdd` now offers only `check`.
- CI's commit message check now rejects any attribution trailer.
- Spec 009 records that the `v1.0.0` tag is still to be created.

## [1.0.0] - 2026-12-16
### Added
- Phase 0 scaffold: package skeleton, venv config, SDD templates, governance docs, CI.
- MetroPT-3 loader, schema validation, gap segmentation, failure-window labels, quality report, EDA notebook, dataset card and ADR-0002.
- MetroPT-3 baselines (spec 002): trailing window features, chronological fit, validation and test split, E0 robust z-score and E1 Isolation Forest baselines, alert episodes and event-level metrics (events with an alert, lead time, alerts outside documented windows per operating hour).
- EXP-002 experiment runner (`scripts/run_exp002.py`) and experiment card `docs/experiments/EXP-002-metropt-baselines.md`, reporting E0 and E1 results as event counts.
- Track vibration analysis (spec 003): alias-based loader for the Zenodo 17607068 CSV, quality report with GPS checks, trailing 1, 2 and 5 s time and frequency features, GPS alignment with chainage and location confidence, E0 and E1 anomaly scoring, stability metrics (split-half, seeds, window sizes, chainage concentration against chance) and `scripts/run_exp003.py`.
- FRA Form 54 analysis (spec 004): shared alias column resolver, Form 54 loader with field roles (context, at-event, post-event), report-to-accident grain (linked reports merged, duplicates removed, all counted), descriptive summaries with caveats and `scripts/run_fra_analysis.py`.
- Final validation (spec 009): end-to-end tests tracing every alert source through the API to its evidence, architecture overview, final report, limitations, demo script and a rewritten README. Version 1.0.0.
- Local deployment and experiment tracking (spec 008): API, dashboard and MLflow images; `docker-compose.yml` with Postgres and `demo` and `mlops` profiles; `railguard.tracking`, `scripts/log_experiment.py` and `--mlflow-uri` on the EXP-002 and EXP-003 runners; CI stack smoke test; ADR-0006 and the deployment guide.
- Research dashboard (spec 007): Next.js and TypeScript app with operations overview, equipment, track intelligence, historical incidents, simulator replay, alert investigation and model monitoring pages; evidence links from every alert to its source record; SVG charts and line diagram; Vitest tests against API responses recorded by `scripts/export_api_fixtures.py`; dashboard CI job; wording scan covers `frontend/src`; ADR-0005.
- Backend API and database (spec 006): FastAPI app with SQLAlchemy tables for datasets, equipment, readings, model versions and predictions, track anomalies, historical incidents, simulator runs, trains, snapshots, safety events and alerts; every §9.2 endpoint plus alert acknowledge and resolve, an overview endpoint and a WebSocket scenario replay; `scripts/seed_db.py` with real and `--demo` modes; EXP-002 now writes `scores.csv`; ADR-0004 and the API guide.
- Synthetic train simulator and deterministic rule engine (spec 005): ten rules (occupancy, head-on, authority overrun and conflict, signal pass, separation, occupancy mismatch, invalid and stale telemetry, overspeed), alert lifecycle with history, scenarios S01 to S10 with stored expected outcomes, and `scripts/run_scenarios.py`.
