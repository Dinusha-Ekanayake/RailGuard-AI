# Testing guide

RailGuard AI is tested at three levels: Python unit and integration tests, dashboard tests against recorded API responses, and a Docker stack smoke test in CI. No test needs the raw datasets except four tests marked `slow`.

## Running the tests

```bash
python -m scripts.sdd check                     # the full Python gate (what CI runs)
pytest -m "not slow"                            # fast Python tests only
pytest tests/test_end_to_end.py -q              # one file
pytest -m slow                                  # real-data tests; needs datasets/raw
cd frontend && npm run check                    # TypeScript check and Vitest tests
cd frontend && npm run build                    # production build
```

Set `MLFLOW_DISABLE_TELEMETRY=true` in your shell so the MLflow tests send nothing.

### Current numbers (v1.1.0)

| Suite | Count | Notes |
|---|---|---|
| Python, fast | 343 | about 98% branch-aware coverage on `src/railguard`; the gate fails below 80% |
| Python, slow | 4 | run by hand with the raw files in place |
| Dashboard | 36 | Vitest with Testing Library |

## Python test layout

Tests live in `tests/` and use synthetic data builders, so each test controls exactly what it checks.

| Area | Files |
|---|---|
| Data loading and quality | `test_data_basics.py`, `test_segments_labels_quality.py`, `test_track_data.py`, `test_fra.py` |
| Features and models | `test_window_features.py`, `test_track_features.py`, `test_baselines.py`, `test_thresholds.py`, `test_splits.py` |
| Evaluation and experiments | `test_event_metrics.py`, `test_experiment.py`, `test_exp002_config.py`, `test_run_exp002.py`, `test_exp003_cli.py`, `test_fra_cli.py`, `test_cli_and_real.py` |
| Simulator and rules | `test_sim_model.py`, `test_simulator.py`, `test_kinematics.py`, `test_rules.py`, `test_rule_engine.py`, `test_scenario_config.py` |
| API and database | `test_api.py`, `test_alerts.py`, `test_seed_db.py`, `test_track_segments_and_scores.py`, `test_end_to_end.py` |
| Dashboard contract | `test_api_fixtures.py` |
| Tooling | `test_sdd_tools.py`, `test_tracking.py`, `test_eda_notebooks.py`, `test_ci_workflow.py`, `test_package.py` |

### Helpers

| Module | Builds |
|---|---|
| `tests/synthetic.py` | MetroPT-3-shaped frames in memory, no CSV needed |
| `tests/track_synthetic.py` | track recordings with source-style column names, GPS fixes and an optional vibration burst |
| `tests/fra_synthetic.py` | small Form 54 extracts with human-readable column names, including linked and duplicate reports |
| `tests/sim_helpers.py` | hand-made train reports and snapshots for rule tests |
| `tests/api_helpers.py` | an API test client on an in-memory database |
| `tests/fixtures/metropt3_small.csv` | a short real-format MetroPT-3 extract |

### Markers

`slow` marks tests that need files in `datasets/raw/`. They skip with "raw data absent" when the files are missing and are excluded in CI with `-m "not slow"`. Marker names are strict, so a typo fails the run.

## Dashboard tests

`frontend/src/__tests__/` holds three files:

- `components.test.tsx`: charts, badges, tables and the error and empty states.
- `lib.test.ts`: formatting, scales, evidence links and the track helpers.
- `pages.test.tsx`: each page rendered against recorded API responses.

The recorded responses come from the real API on demo data (`fixtures/api.json`). After changing an API response, run `python -m scripts.export_api_fixtures` and commit the file. `tests/test_api_fixtures.py` regenerates the recording in memory and fails if the committed copy differs, so the dashboard can never be tested against an outdated API.

## End-to-end browser tests

`frontend/e2e/dashboard.spec.ts` drives the real dashboard in Chromium with [Playwright](https://playwright.dev). It seeds a throwaway SQLite database with demo data, starts the API on port 8100 and the production dashboard on port 3100, and then checks that:

- all seven pages load their data with no error box and no browser errors, and the navigation reaches each one;
- the equipment signal switch, the track confidence filter and the incident state filter call the API and redraw;
- an alert can be acknowledged and then resolved, and the severity filter works;
- every kind of evidence link (equipment, track, simulator) opens its page;
- the simulator replays a stored run (play, pause, scrub to the end) and starts a new run.

Run it from `frontend/` (macOS or Linux; on Windows use WSL or Git Bash, because the start command uses `cp`):

```bash
npx playwright install chromium     # once
npm run e2e                         # uses ../.venv; set PYTHON to use another interpreter
```

Failures keep a trace and a screenshot in `frontend/test-results/`; open a trace with `npx playwright show-trace <file>`. These tests are not part of CI yet.

## Continuous integration

`.github/workflows/ci.yml` runs on every push to `main` and `dev` and on every pull request.

| Job | What it checks |
|---|---|
| Repo hygiene | no file over 5 MB, nothing committed under `datasets/raw` or `datasets/processed`, and on pull requests no attribution trailers in commit messages |
| Lint, type-check, test | `ruff`, `ruff format --check`, `mypy --strict`, fast pytest with coverage |
| Dashboard type-check, test, build | `npm ci`, `tsc --noEmit`, Vitest, `next build` |
| Dependency audit | `pip-audit` on the installed Python packages; `npm audit --omit=dev --audit-level=high` on the dashboard |
| Docker stack smoke test | builds the images, starts Postgres with the demo seed, checks the API and dashboard answer, starts MLflow |

The other jobs wait for Repo hygiene, so a large file or raw data fails fast.

## Writing tests

- Write the test first. A new module ships with tests in the same pull request.
- Build inputs with the helpers above rather than reading `datasets/raw`. Mark a test `slow` only if it truly needs the real file.
- Test behaviour through public functions. For the API, use the test client and assert on response bodies and status codes.
- For a rule change, add a case to `test_rules.py` and, if the scenario outcome changes on purpose, update the scenario's `expected` block.
- Keep tests deterministic: fixed seeds, fixed timestamps, no network.
- For a dashboard change, test what the user sees (text, roles, labels), not component internals.
