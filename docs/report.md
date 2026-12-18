# RailGuard AI: final report (v1.1.0)

Research prototype for railway safety analytics, equipment and track anomaly detection, and a deterministic rule engine over a synthetic simulator. This report covers the architecture, methods, evaluation, limitations, safety boundary and future work, as the master document's definition of done asks.

## 1. Problem and approach

Recent high-speed rail collisions have been attributed to signalling failures combined with control-centre error. No public dataset has synchronised train positions, signals and movement authorities, so a model that "predicts" such an event cannot be trained or checked. The project splits the problem in two:

- **Machine learning where public data supports it:** equipment anomalies (MetroPT-3), track vibration anomalies (Zenodo 17607068) and historical accident patterns (FRA Form 54).
- **A deterministic, tested rule engine** over a transparent simulator for signalling and authority conflicts.

## 2. Architecture

See [architecture/README.md](architecture/README.md). Offline pipelines write results to `docs/experiments` and `datasets/processed`; a seeder loads them, with simulator runs, into SQLite or Postgres; a FastAPI service serves them; a Next.js dashboard links every alert to its evidence. Docker Compose starts the whole stack, and MLflow records experiment runs.

## 3. Methods

### 3.1 Equipment (EXP-002, spec 002)

- Trailing windows of 60 s to 60 min over the compressor's analogue and digital channels, computed inside gap-free segments (ADR-0002).
- Chronological split: fit on February to April 2020 with no failure rows, choose thresholds on April to May (events 1 and 2), report once on June to August (events 3 and 4).
- E0 is a robust z-score; E1 is an Isolation Forest. Scores above the validation threshold are merged into alert episodes.
- Metrics are event-level: events with an alert, lead time to the documented window, and alerts outside documented windows per operating hour.

### 3.2 Track vibration (EXP-003, spec 003)

- Column aliases resolved from the file; 1, 2 and 5 s trailing time and frequency features.
- GPS aligned to chainage, with a location confidence that drops on gaps and jumps.
- E0 and E1 scores with stability checks: split halves, seeds, window sizes and whether high scores cluster along the chainage more than chance.
- Episodes are grouped into 1 km route segments. The dashboard shows them on a GPS route map, as score against threshold along the route, and as counts per segment.

### 3.3 Accident history (spec 004)

- Linked reports merged into one accident; duplicates removed and counted.
- Fields grouped as context, at-event or post-event, so post-event fields are never used to explain causes.
- Descriptive counts by year, type, cause group and conditions. No rates, because the file has no exposure data.

### 3.4 Simulator and rule engine (spec 005)

- One line with blocks, signals and speed restrictions; trains with simple kinematics; ten scenarios with stored expected outcomes (ADR-0003).
- Ten rules: occupancy conflict, head-on closing, authority overrun and conflict, signal pass, separation warning, occupancy mismatch, invalid and stale telemetry, overspeed. Thresholds are in `configs/safety_rules.yaml`.

## 4. Evaluation

### 4.1 Equipment, real MetroPT-3 data

| Model | Split | Events with an alert | Lead time per event (h) | Alerts outside windows per operating hour |
|---|---|---|---|---|
| E0 | validation | 1 of 2 | none, 5.12 | 0.0291 |
| E0 | test | 2 of 2 | 21.53, 15.40 | 0.0743 |
| E1 | validation | 2 of 2 | -1.20, -0.02 | 0.0118 |
| E1 | test | 2 of 2 | -0.10, 6.00 | 0.0058 |

Variant `all`; the `no_oil_level` variant gives the same event counts. E1 stayed under the budget of one alert outside windows per 24 operating hours (about 0.0417 per hour) on both splits; E0 went over it on the test split. With two events per split, these are descriptions, not estimates. Full card: [EXP-002](experiments/EXP-002-metropt-baselines.md).

### 4.2 Track vibration and accident history

Both pipelines are built and tested on synthetic files with the real column layouts. Their real-data runs need the raw files, which stay outside the repository:

```bash
python -m scripts.run_exp003 --out docs/experiments/exp003
python -m scripts.run_fra_analysis
```

Their results go in [EXP-003](experiments/EXP-003-track-vibration.md) and [the FRA dataset card](datasets/fra_form54.md) once run.

### 4.3 Simulator and rule engine

All ten scenarios produce exactly their expected rules and open alerts ([scenario report](simulation/scenario-report.json)); CI fails if any changes.

| Scenario | Rules that fire |
|---|---|
| S01 Normal operation | none |
| S02 Following train closes gap | SEPARATION_WARNING |
| S03 Same-block conflict | OCC_CONFLICT |
| S04 Authority overrun | AUTH_OVERRUN |
| S05 Restrictive signal pass | SIGNAL_PASS |
| S06 Overspeed | OVERSPEED |
| S07 Stale telemetry | STALE_TELEMETRY |
| S08 Occupancy mismatch | OCC_MISMATCH |
| S09 Head-on approach | AUTH_CONFLICT, HEAD_ON_CLOSING |
| S10 Recovery | SEPARATION_WARNING (cleared, kept in history) |

### 4.4 Software

- 343 Python tests (plus 4 slow real-data tests run by hand) and 36 dashboard tests; Python coverage about 98%.
- `tests/test_end_to_end.py` traces every alert source through the API to the record that raised it.
- CI runs lint, types, tests, a dashboard build, a dependency audit (pip-audit and npm audit), a repository hygiene check and a Docker stack smoke test on every push.

## 5. Limitations

See [limitations.md](limitations.md). In short: few labelled events, approximate windows, one compressor, no inspection records for the track data, no exposure data for accidents, and a simplified synthetic line.

## 6. Ethical and safety boundary

- Decision support for research only; nothing connects to or commands real equipment.
- ML scores never override or suppress the rule engine.
- Synthetic data is labelled in every table, response and page.
- The wording check in `scripts/sdd` blocks claims of failure prediction, defect confirmation or collision prevention in code and docs.

## 7. Future work

- Run EXP-003 and the FRA analysis on the full files and add the results here, and run notebooks 02 and 03 on the same files.
- Add E2 and E3 equipment models and compare them against E1 on the same events.
- Get inspection or maintenance records to check track anomalies against.
- Add exposure data (train-miles) so accident counts can become rates.
- Have a signalling engineer review the rule thresholds and add scenarios from published incident reports.
- Authentication, TLS and backups before the stack runs anywhere but one machine.
