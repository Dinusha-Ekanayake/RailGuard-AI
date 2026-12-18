# Command reference

Every entry point is a Python module under `scripts/`, run from the repository root with the project environment active:

```bash
python -m scripts.<name> --help
```

Paths are relative to the repository root unless stated. Runners that read a raw dataset check its SHA-256 against the value in the [dataset register](../datasets/metadata/dataset-register.md) or the experiment config and stop if it differs.

| Command | Purpose |
|---|---|
| [`scripts.sdd check`](#scriptssdd-check) | Run every quality gate |
| [`scripts.metropt3_quality_report`](#scriptsmetropt3_quality_report) | Validate MetroPT-3 and write its quality report and processed extract |
| [`scripts.run_exp002`](#scriptsrun_exp002) | Equipment baselines on MetroPT-3 |
| [`scripts.run_exp003`](#scriptsrun_exp003) | Track vibration anomaly scoring |
| [`scripts.run_fra_analysis`](#scriptsrun_fra_analysis) | FRA Form 54 accident analysis |
| [`scripts.run_scenarios`](#scriptsrun_scenarios) | Run and check the synthetic scenarios |
| [`scripts.seed_db`](#scriptsseed_db) | Create and fill the database |
| [`scripts.log_experiment`](#scriptslog_experiment) | Log an experiment output folder to MLflow |
| [`scripts.export_api_fixtures`](#scriptsexport_api_fixtures) | Record API responses for the dashboard tests |
| [`scripts.build_eda_notebook`](#scriptsbuild_eda_notebook) | Generate the EDA notebooks |

## scripts.sdd check

```bash
python -m scripts.sdd check
```

Runs, in order: `ruff check`, `ruff format --check`, `mypy`, `pytest -m "not slow"` with coverage, and the wording scan. Prints one PASS or FAIL line per step and exits with status 1 if any step fails. The wording scan looks through `src/`, `scripts/`, `configs/`, `docs/experiments/` and `frontend/src` for claims the prototype cannot support, such as saying a failure was predicted or a defect confirmed. A line that must quote such a phrase, for example to forbid it, can carry the marker `sdd: allow-wording`.

## scripts.metropt3_quality_report

```bash
python -m scripts.metropt3_quality_report \
  --csv "datasets/raw/metropt+3+dataset/MetroPT3(AirCompressor).csv" \
  --windows configs/metropt3_failure_windows.yaml \
  --report-out docs/datasets/metropt3_quality.json \
  --parquet-out datasets/processed/metropt3.parquet
```

| Option | Required | Meaning |
|---|---|---|
| `--csv` | yes | MetroPT-3 CSV |
| `--windows` | yes | documented failure windows (YAML) |
| `--report-out` | yes | quality report (JSON): rows, columns, gaps, duplicates, value ranges |
| `--parquet-out` | yes | processed extract with `segment_id` and `label` columns |
| `--sha256` | no | expected checksum |
| `--max-gap-s` | no | gap in seconds that starts a new segment (default 60, ADR-0002) |
| `--pre-event-hours` | no | hours before each failure window labelled as pre-event (default 24) |

## scripts.run_exp002

Experiment 002: E0 robust z-score and E1 Isolation Forest on MetroPT-3, with alert episodes and event-level metrics.

| Option | Required | Meaning |
|---|---|---|
| `--csv` | yes | MetroPT-3 CSV |
| `--windows` | yes | `configs/metropt3_failure_windows.yaml` |
| `--config` | yes | `configs/exp002_metropt_baselines.yaml` |
| `--out` | yes | output folder, usually `docs/experiments/exp002` |
| `--sha256` | yes | expected dataset checksum |
| `--mlflow-uri` | no | also log the outputs to this MLflow server |

Outputs in `--out`:

| File | Content | In git |
|---|---|---|
| `metrics.json` | every metric, deterministic for a given input and config | yes |
| `results.md` | event counts per model, variant and split | yes |
| `run_info.json` | dataset checksum, config, commit, run time | yes |
| `plots/` | score plots (needs matplotlib) | yes |
| `scores.csv` | one row per scored window, read by the seeder | no |

## scripts.run_exp003

Experiment 003: track vibration features, GPS alignment, E0 and E1 scoring and stability checks on the Zenodo 17607068 recordings.

| Option | Default | Meaning |
|---|---|---|
| `--config` | `configs/exp003_track_vibration.yaml` | experiment settings |
| `--data` | path in the config | override the CSV path |
| `--out` | `docs/experiments/exp003` | output folder |
| `--no-checksum` | off | skip the SHA-256 check (for test copies only) |
| `--mlflow-uri` | none | also log the outputs to MLflow |

Writes `quality.json`, `metrics.json`, `results.md`, `run_info.json` and `scores.csv` (one row per scoring window, with chainage and location confidence).

## scripts.run_fra_analysis

FRA Form 54: merges linked reports into unique accidents and writes descriptive summaries.

| Option | Default | Meaning |
|---|---|---|
| `--config` | `configs/fra_form54.yaml` | analysis settings |
| `--data` | path in the config | override the CSV path |
| `--out` | `docs/analysis/fra` | summary folder |
| `--extract` | `datasets/processed/fra_accidents.parquet` | one-row-per-accident extract |
| `--no-checksum` | off | skip the SHA-256 check |

Writes `summary.json` and `results.md` to the summary folder and the Parquet extract, which the seeder loads.

## scripts.run_scenarios

Runs every synthetic scenario through the rule engine and compares the rule events with each scenario's stored `expected` block.

| Option | Default | Meaning |
|---|---|---|
| `--scenarios` | `configs/scenarios` | folder of scenario YAML files |
| `--rules` | `configs/safety_rules.yaml` | rule thresholds |
| `--out` | none | write the JSON report here, usually `docs/simulation/scenario-report.json` |

Exits with status 1 if any scenario's events differ from its expectation, so a behaviour change fails CI.

## scripts.seed_db

Creates the tables and fills them. Real mode (the default) loads only what the pipelines produced and lists anything missing; `--demo` loads clearly labelled synthetic records instead. Simulator scenarios are run in both modes unless `--no-scenarios` is given.

```bash
python -m scripts.seed_db --reset --demo     # synthetic demo data
python -m scripts.seed_db --reset            # real pipeline outputs, where present
```

| Option | Default | Meaning |
|---|---|---|
| `--database-url` | `RAILGUARD_DATABASE_URL`, else `sqlite:///./railguard.db` | target database |
| `--reset` | off | drop and recreate every table first |
| `--demo` | off | synthetic demo data instead of real outputs |
| `--demo-seed` | `7` | random seed for the demo data |
| `--no-scenarios` | off | skip the simulator runs |
| `--metropt-csv` | the registered MetroPT-3 path | source of equipment readings |
| `--metropt-sha256` | the registered checksum | expected checksum |
| `--reading-interval` | `30min` | resampling interval for stored readings |
| `--exp002-dir` | `docs/experiments/exp002` | EXP-002 outputs |
| `--exp002-merge-gap` | `10min` | gap that merges alerting windows into one episode |
| `--exp003-dir` | `docs/experiments/exp003` | EXP-003 outputs |
| `--track-model` | `E0_robust_z` | which track model's episodes to load |
| `--track-merge-gap` | `5s` | gap that merges track windows into one episode |
| `--fra-extract` | `datasets/processed/fra_accidents.parquet` | FRA accident extract |

`--reset` clears alert acknowledgements, because the database is a cache rebuilt from pipeline outputs (ADR-0004).

## scripts.log_experiment

Logs an existing output folder to MLflow without rerunning the experiment.

```bash
python -m scripts.log_experiment exp002 --out docs/experiments/exp002 --tracking-uri http://localhost:5000
```

| Argument | Meaning |
|---|---|
| `exp002` or `exp003` | which experiment the folder holds |
| `--out` | the runner's output folder (required) |
| `--tracking-uri` | MLflow server; otherwise `MLFLOW_TRACKING_URI` or a local `mlruns/` folder |
| `--run-name` | optional run name |

Each run records the dataset checksum, seed, configuration and commit as parameters, every number in `metrics.json` as a metric, plots and reports as artefacts, and the task and limitations as tags. MLflow usage reporting is switched off.

## scripts.export_api_fixtures

```bash
python -m scripts.export_api_fixtures
```

Seeds an in-memory database with demo data, calls each endpoint the dashboard uses, and writes the responses to `frontend/src/__tests__/fixtures/api.json` (or `--out`). Run it after any change to an API response and commit the file; `tests/test_api_fixtures.py` fails while it is out of date.

## scripts.build_eda_notebook

```bash
python -m scripts.build_eda_notebook            # write any missing notebook
python -m scripts.build_eda_notebook 02 --force # rebuild notebook 02
```

| Argument | Meaning |
|---|---|
| `01`, `02`, `03` | which notebooks to write (default: all) |
| `--force` | overwrite notebooks that already exist (this drops their saved outputs) |

Needs `nbformat`, which comes with the `analysis` extra.
