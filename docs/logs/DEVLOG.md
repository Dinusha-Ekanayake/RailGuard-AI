# Development log

Newest entry at the top. Each entry records what was done, the decisions made and what comes next.

## 2026-12-21: Workflow check and spec close-out
**Done**
- Checked every GitHub Actions run on all branches: all 37 runs of the CI workflow passed, and the repository has no scheduled or Dependabot jobs, so nothing here was sending failure notices.
- Specs 001 and 002 were implemented and merged in November (PR #2, PR #3) but their acceptance criteria were never ticked. Ticked them against the tests, the EXP-002 outputs and the card approved on 2026-11-03, and marked spec 002 Implemented.

**Next:** run EXP-003, the FRA analysis and notebooks 02 and 03 on the full files (the raw files stay on the owner's machine); create the `v1.0.0` and `v1.1.0` tags.

## 2026-12-18: Documentation review
**Done**
- Checked every README and guide against the current code and filled the gaps: setup, architecture, usage, configuration, testing, deployment and troubleshooting.
- Added `docs/README.md`, `docs/cli.md`, `docs/configuration.md`, `docs/testing.md` and `docs/troubleshooting.md`; expanded the README, architecture, API, simulator, deployment, dashboard and contributing guides.
- Examples in the API guide were taken from the running API on demo data.

**Decisions:** one fact lives in one place and other guides link to it (settings in the configuration reference, commands in the command reference).

**Next:** as before.

## 2026-12-18: Spec 010 implemented (gaps against the master doc, v1.1.0)
**Done**
- Reviewed the repository against the master doc, the assignment and the plan. Five items were missing: the `track_segments` table (§9.3), the track map and score plot and the model score distribution (§10), a dependency audit in CI (§12) and notebooks 02 and 03 (§13). All five are now in.
- T-010-01 to T-010-06: segments and their endpoint, model score distribution endpoint, dashboard charts, notebooks 02 and 03, CI audit job, docs and version 1.1.0.
- Rewrote the contributing guide for people and removed local tool configuration.
- 343 Python tests (plus 4 slow real-data tests run by hand) and 36 dashboard tests pass; coverage 98%.

**Decisions:** a segment is 1 km of chainage on one route and says nothing about the track's condition; the score distribution divides by the frozen threshold so models compare on one scale; notebooks 02 and 03 are committed without outputs because the raw files stay outside the repository.

**Next:** run EXP-003, the FRA analysis and notebooks 02 and 03 on the full files; create the `v1.0.0` and `v1.1.0` tags.

## 2026-12-16: Spec 009 implemented (final validation, v1.0.0)
**Done**
- T-009-01 to T-009-07: end-to-end trace tests for equipment, track and rule alerts; architecture overview, final report, limitations and demo script; README rewritten; version 1.0.0; release to `main`.
- 346 Python tests (plus 4 slow real-data tests run by hand) and 30 dashboard tests pass.

**Decisions:** the release goes out with EXP-003 and the FRA analysis built and tested on synthetic data; their real-data runs are documented and left for the owner's machine.

**Next:** run EXP-003 and the FRA analysis on the full files and add their results to the report.

## 2026-12-16: Spec 008 implemented (Docker, MLflow, CI)
**Done**
- T-008-01 to T-008-08: API, dashboard and MLflow images; Compose stack with Postgres and `demo` and `mlops` profiles; MLflow logging of runner outputs; CI stack job.
- Demo stack checked by hand on Postgres: seeder loaded every table, API endpoints and all dashboard pages answered, a scenario run stored; the MLflow server accepted a logged EXP-002 run.

**Decisions** (ADR-0006): one image for API and seeder; MLflow pinned and built locally; tracking reads output folders so pipelines stay MLflow-free; telemetry off.

**Next:** spec 009 (end-to-end tests, README, demo script, release).

## 2026-12-16: Spec 007 implemented (dashboard)
**Done**
- T-007-01 to T-007-10: Next.js app with seven pages, API client and hooks, SVG charts and line diagram, alert actions, evidence links, recorded API fixtures with a stale check, wording scan over the dashboard, CI job, ADR-0005 and the dashboard guide.
- 30 Vitest tests; `next build` passes; every page renders against responses recorded from the real API.

**Decisions** (ADR-0005): client components only; no chart library; page tests replay recorded API responses; evidence links built from ids already in each alert's detail.

**Next:** spec 008 (Docker Compose, MLflow tracking, CI).

## 2026-12-16: Spec 006 implemented (backend API)
**Done**
- T-006-01 to T-006-08: settings, tables and sessions, repositories and schemas, simulator service with run endpoint and WebSocket replay, read endpoints for equipment, track, incidents, models and alerts, alert lifecycle, ingest service and seeder (real and demo), EXP-002 score export, ADR-0004 and the API guide.
- An end-to-end test runs the EXP-002, EXP-003 and FRA CLIs on synthetic inputs, seeds in real mode and reads everything back through the API.

**Decisions** (ADR-0004): SQLite by default, Postgres by URL; `create_all` instead of migrations because the database is rebuilt from pipeline outputs; anomalies stored as episodes at frozen thresholds; `data_label` on every source table; a notice header on every response.

**Next:** spec 007 (dashboard).

## 2026-12-16: Spec 004 implemented (FRA Form 54)
**Done**
- T-004-01 to T-004-07: alias resolver, loader with field roles, report-to-accident grain, descriptive summaries, CLI with Parquet extract, slow real-data test, dataset card.

**Decisions:** report key railroad-number-year; connected components over Other and Maintenance Railroad references; damage summed and casualties maxed per accident; place-and-time matching opt-in; counts only, never rates.

**Next:** run `python -m scripts.run_fra_analysis` on the real file; spec 006 (backend API).

## 2026-12-16: Spec 003 implemented (track vibration)
**Done**
- T-003-01 to T-003-08: alias-based loader, quality report, windowed features, GPS alignment, stability metrics, experiment runner, CLI and slow real-data test.
- Synthetic burst ranks first for E0 and E1 at the right chainage; tests cover feature maths against reference statistics and trailing-only windows.

**Decisions:** nominal 40 Hz fixed by config; gap segments at 1 s; mean and rms excluded from scoring; concentration compared with seeded random placement because sparse flags cluster by chance.

**Next:** run `python -m scripts.run_exp003` on the real file and fill the dataset card; spec 004 (FRA Form 54).

## 2026-12-16: Spec 005 implemented (simulator and rule engine)
**Done**
- T-005-01 to T-005-09: simulator objects, scenario schema, fixed-step simulator with telemetry, track circuits and automatic signals, ten rule checks, rule engine with lifecycle (open, resolved, acknowledged, history kept), ML annotation boundary, scenarios S01 to S10 and `scripts/run_scenarios.py`.
- All ten scenarios match their stored expected rule sets; report in `docs/simulation/scenario-report.json`.

**Decisions** (ADR-0003): closed train span against half-open blocks; events apply after integration; rules read reported state; stale spans widen by max line speed times age; signal passes latch until acknowledged.

**Next:** spec 003 (track vibration), spec 004 (FRA Form 54).

## 2026-11-03: Spec 002 implemented and EXP-002 run (MetroPT-3 baselines)
**Done**
- T-002-01 to T-002-12: experiment config loader, synthetic test frame, trailing window features (60 s, 5 min, 15 min, 60 min on a 60 s grid), chronological split and fit mask, E0 robust z-score, E1 Isolation Forest, alert episodes, event metrics, threshold selection, experiment runner and `scripts/run_exp002.py`.
- Ran EXP-002 on the real CSV at commit `a16c5de`, then re-ran it at `f731072` (`git_dirty: false`, 18 s) after that commit added the segmentation gap, windows file hash and row counts to the provenance. The committed outputs are from the `f731072` run. Outputs in `docs/experiments/exp002/`, card in `docs/experiments/EXP-002-metropt-baselines.md` (status: draft for sign-off).
- Results as event counts (2 validation events, 2 test events): E0 (`all`) detected 1 of 2 on validation and 2 of 2 on test, but its test rate of alerts outside documented windows (0.0743 per operating hour) is above the 0.0417 budget. E1 (`all`) detected 2 of 2 on both splits, within budget (0.0118 validation, 0.0058 test). E1 alerts were at or after window onset for three events. Dropping `Oil_level` left E0 unchanged and moved E1 only slightly.
- Added the quality gate `scripts/sdd/` (`python -m scripts.sdd check`).

**Decisions**
- E1 (`all`) is the primary comparator because it stayed within budget on both splits; E0 stays as the interpretable reference.
- Threshold chosen on validation only; test metrics reported once with the frozen threshold.
- Results are descriptive counts from 4 events on one compressor. No precursor or prediction claim is made.
- `Oil_level` kept as a feature, with a `no_oil_level` variant so no result depends on it.

**Next**
- User sign-off on T-002-13 (slow end-to-end test), T-002-14 (commit `docs/experiments/exp002/`) and T-002-15 (experiment card review).
- Record pytest, ruff and mypy results for the PR (not yet recorded in this entry).
- Code review, PR into dev (T-002-16).

## 2026-11-02: Spec 002 approved (MetroPT-3 baselines)
**Done**
- PR #2 (spec 001) merged into dev; spec 001 marked Implemented.
- Wrote and approved spec, plan and tasks for 002: E0 robust z-score and E1 Isolation Forest, event-level evaluation.
- Added `docs/master-doc-errata.md` (sampling, windows, DOI, date span) and risks R10 to R12.

**Decisions**: MLflow deferred to the Docker Compose phase; chronological split (fit Feb to 10 Apr, validation events 1 and 2, test events 3 and 4); alert budget of 1 per 24 operating hours; `Oil_level` checked by running with and without it.

**Next:** T-002-01 to T-002-16 (implementation). Ask the dataset authors about event 2's maintenance date and `Oil_level`.

## 2026-11-02: Spec 001 implemented (MetroPT-3 EDA)
**Done**
- T-001-01 to T-001-14: loader, validation, segments, labels, quality report, CLI, tests (25 passing, 98% coverage, ruff and mypy strict clean), notebook executed top to bottom, ADR-0002, dataset card.
- Ran the CLI on the real file: 1,516,948 rows, 0 nulls, 331 gaps over 60 s, 332 segments. Labels: 29,954 failure-window rows, 28,668 pre-event (24 h), 1,458,326 unknown.
- Added `pyyaml`, `types-PyYAML`, `pandas-stubs` (dev) dependencies.

**Next:** code review, PR into dev (T-001-15).
## 2026-11-02: Spec 001 approved (MetroPT-3 EDA)
**Done**
- Profiled the real CSV: 1,516,948 rows at **10 s sampling** (UCI confirms 0.1 Hz), Feb to Sep 2020, 160 gaps longer than 1 h, no nulls or duplicates.
- Verified online: MetroPT-3 is CC BY 4.0 with DOI 10.24432/C5VW3R. The paper DOI is `…9564181`; the master doc's `…9564201` is a typo. Zenodo is CC BY 4.0. FRA Form 54 is US Government Works.
- Event 2's "Maintenance 30Apr" is unverifiable as published. Labels use only the window timestamps.
- Wrote spec, plan and tasks for 001 on branch `feature/001-metropt-eda`. Installed the `analysis` extra.

**Next:** T-001-01 to T-001-15 (implementation).

## 2026-11-02: Phase 0 bootstrap
**Done**
- Read master doc v1.0 and confirmed local datasets A, B and C, with checksums recorded in the dataset register.
- Created `.venv` (Python 3.12.2, uv), `pyproject.toml`, and the skeleton matching master doc §13.
- Added the contributing guide, spec templates, ADRs, risk register and CI.

**Decisions** (ADR-0001): lightweight in-repo SDD; main/dev plus feature/*; raw data gitignored with checksums; MIT licence.

- Pushed `main` and `dev`; CI green on both. Branch protection requires a PR and both CI checks; merged branches are auto-deleted.

**Next**
- User to provide further project details.
- Draft `specs/001-metropt-eda`.
