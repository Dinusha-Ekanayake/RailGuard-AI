# Configuration reference

RailGuard AI reads runtime settings from environment variables and pipeline settings from YAML files in `configs/`. Every value has a safe local default, so nothing needs configuring to run the demo.

## Environment variables

### API and seeder

Read by `railguard.api.core.config.Settings` when the API starts, and by `scripts.seed_db` for the database URL.

| Variable | Default | Meaning |
|---|---|---|
| `RAILGUARD_DATABASE_URL` | `sqlite:///./railguard.db` | SQLAlchemy URL. For Postgres use `postgresql+psycopg://user:password@host:5432/db` and install the `postgres` extra. |
| `RAILGUARD_SCENARIOS_DIR` | `configs/scenarios` | folder of simulator scenario files |
| `RAILGUARD_RULES_CONFIG` | `configs/safety_rules.yaml` | rule-engine thresholds |
| `RAILGUARD_CORS_ORIGINS` | `http://localhost:3000` | comma-separated browser origins allowed to call the API |

The WebSocket replay caps the delay between steps at 2000 ms whatever `interval_ms` the client asks for.

### Dashboard

| Variable | Default | Meaning |
|---|---|---|
| `NEXT_PUBLIC_API_URL` | `http://localhost:8000` | where the browser reaches the API. It is built into the bundle, so change it before `npm run build` or the Docker build, not at run time. |

For local development put it in `frontend/.env.local` (copy `frontend/.env.example`).

### Docker Compose

Read from `.env` in the repository root (copy `.env.example`).

| Variable | Default | Meaning |
|---|---|---|
| `POSTGRES_USER` | `railguard` | database user |
| `POSTGRES_PASSWORD` | `railguard` | database password; change it if the machine is shared |
| `POSTGRES_DB` | `railguard` | database name |
| `API_PORT` | `8000` | host port for the API |
| `DASHBOARD_PORT` | `3000` | host port for the dashboard |
| `MLFLOW_PORT` | `5000` | host port for MLflow (`mlops` profile) |
| `NEXT_PUBLIC_API_URL` | `http://localhost:8000` | passed to the dashboard image as a build argument |
| `RAILGUARD_CORS_ORIGINS` | `http://localhost:3000` | passed to the API; keep it in step with `DASHBOARD_PORT` |

Compose builds `RAILGUARD_DATABASE_URL` from the Postgres values, so it does not appear in `.env`.

### MLflow

| Variable | Meaning |
|---|---|
| `MLFLOW_TRACKING_URI` | used by `scripts.log_experiment` when `--tracking-uri` is not given; otherwise runs go to a local `mlruns/` folder |
| `MLFLOW_DISABLE_TELEMETRY` | set to `true` by `railguard.tracking` so MLflow sends no usage data; set it in your shell when running the tests too |

## YAML files

All files live in `configs/`. Edit a copy and point the runner at it with `--config` rather than changing results in place, so committed outputs stay reproducible.

### `exp002_metropt_baselines.yaml`

| Key | Meaning |
|---|---|
| `features.window_sizes` | trailing windows, e.g. `60s`, `5min`, `15min`, `60min` |
| `features.sample_interval` | nominal MetroPT-3 spacing (`10s`); fixed, never inferred from the data |
| `features.stride` | step between scored windows |
| `features.min_coverage` | minimum share of expected samples a window needs |
| `features.variants` | named signal sets; each lists signals to drop (for example `no_oil_level`) |
| `segmentation.max_gap_s` | a gap longer than this starts a new segment (ADR-0002) |
| `split.fit`, `split.validation`, `split.test` | half-open date ranges, chronological |
| `evaluation.horizon` | an event counts as detected when an alert episode overlaps the window or this period before it |
| `evaluation.merge_gap` | alerting windows closer than this form one episode |
| `evaluation.budget_per_24h` | allowed alerts outside the documented windows per 24 operating hours; each model takes the lowest threshold that stays within it |
| `seed`, `isolation_forest.*` | Isolation Forest settings |

### `metropt3_failure_windows.yaml`

The four documented air-leak windows, transcribed from the dataset's description PDF, with `id`, `start`, `end`, `failure`, `severity`, `maintenance` and a `note` on each. Timestamps are approximate local time like the CSV.

### `exp003_track_vibration.yaml`

| Key | Meaning |
|---|---|
| `dataset.path`, `dataset.sha256` | raw CSV and its checksum |
| `dataset.column_overrides` | map canonical names to source columns when aliases are not enough, e.g. `{acc_z: "az"}` |
| `quality.gap_threshold_s` | gap reported as a break in the recording |
| `features.window_s` | trailing window lengths in seconds (1, 2 and 5) |
| `features.sample_rate_hz` | nominal 40 Hz; fixed, never inferred |
| `features.stride_s`, `features.min_coverage`, `features.max_gap_s` | window step, required coverage and segment gap |
| `features.fft_bands_hz` | frequency bands for band-power features |
| `features.include_gyro` | add gyroscope features |
| `gps.fix_age_high_s` | `high` confidence: interpolated between fixes, one of them this close |
| `gps.interp_max_s` | `medium` confidence: interpolated between fixes at most this far apart |
| `gps.nearest_max_s` | `low` confidence: nearest fix within this time; beyond it the position is left empty (`none`) |
| `gps.max_plausible_speed_mps` | GPS jumps implying more than this are flagged |
| `scoring.fit_fraction` | chronological share of windows used to fit |
| `scoring.threshold_quantile` | quantile of fit scores used as the threshold |
| `scoring.exclude_stats` | statistics left out because they track orientation, not vibration |
| `scoring.seed`, `scoring.stability_seeds` | seeds for the main run and the stability check |
| `scoring.top_fraction`, `scoring.chainage_bin_m` | settings for the clustering-along-chainage check |
| `scoring.isolation_forest.*` | Isolation Forest settings |

### `fra_form54.yaml`

| Key | Meaning |
|---|---|
| `dataset.path`, `dataset.sha256` | raw CSV and its checksum |
| `dataset.column_overrides` | map canonical names to source columns |
| `grain.match_by_place_time` | also merge reports from different railroads sharing date, time, state, county and type. Off by default because it can join unrelated events. |
| `output.summary_dir`, `output.extract`, `output.top` | summary folder, Parquet extract and number of top categories listed |

### `safety_rules.yaml`

Illustrative thresholds for the synthetic simulator. They are not railway safety limits.

| Key | Default | Meaning |
|---|---|---|
| `reaction_time_s` | 5.0 | delay before braking starts |
| `braking_decel_mps2` | 0.7 | constant service-brake deceleration |
| `min_separation_margin_m` | 200 | gap left after the follower's stopping distance |
| `ttc_warning_s` | 120 | same-direction time-to-collision warning |
| `head_on_ttc_s` | 180 | opposing-train time-to-collision warning |
| `overspeed_tolerance_mps` | 0.5 | allowance above the permitted speed |
| `stale_after_s` | 10 | heartbeat age after which telemetry is stale |

After changing a threshold, run `python -m scripts.run_scenarios`. If an expected outcome changes on purpose, update that scenario's `expected` block in the same commit.

### `scenarios/*.yaml`

One file per synthetic scenario. The format and how to add a scenario are in the [simulator guide](simulation/README.md#scenario-file-format).
