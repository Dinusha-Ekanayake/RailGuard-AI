# Spec 007: Research dashboard

- **Status:** Implemented (2026-12-16)
- **Master doc refs:** §2, §8 (frontend stack), §10, §14 (Phase 7), §16.1 (R03, R06, R07)
- **Branch:** `feature/007-dashboard`

## Problem / why
The API from spec 006 holds equipment anomalies, track anomalies, accident statistics, simulator runs and one alert list. A reviewer needs to see them in one place, investigate an alert and follow it back to the record that raised it, without ever mistaking the prototype for an operational system or synthetic records for observed ones.

## Scope
### In scope
- Next.js (App Router) and TypeScript app in `frontend/`, talking to the API at `NEXT_PUBLIC_API_URL`.
- Pages (§10): **Operations overview**, **Equipment** (list and detail with readings and anomaly bands), **Track intelligence** (anomaly episodes with location confidence), **Historical incidents** (FRA counts with caveats), **Simulator** (run a scenario, replay a stored run on a line diagram with signals, occupancy and trains), **Alert investigation** (filters, paging, acknowledge, resolve), **Model monitoring** (model versions, metrics, limitations).
- Every alert links to its evidence: an equipment anomaly to the unit's readings, a track anomaly to its row, a simulated rule conflict to the stored run at the time the rule fired.
- Recorded API responses (`frontend/src/__tests__/fixtures/api.json`) written by `scripts/export_api_fixtures.py` from the real API on demo data, plus a pytest that fails when they go stale.
- The wording scan (`scripts.sdd check`) also covers `frontend/src` (`.ts`, `.tsx`).
- A CI job that installs with `npm ci`, type-checks, tests and builds the dashboard.

### Non-goals
- Authentication, user accounts, mobile layouts beyond a responsive grid.
- Live streaming in the UI (the API's WebSocket replay is kept for later; replay reads stored snapshots).
- Maps and tiles (positions are shown as coordinates with a location confidence).

## Requirements
- REQ-007-01: Every page shows the research-prototype notice; every record shows its data label ("Synthetic" or "Real data").
- REQ-007-02: Labels use the §10 status language: "anomaly detected", "simulated rule conflict", "historical incident statistic", "unlabelled data", "location confidence". The wording scan finds none of the banned claims.
- REQ-007-03: A train whose report is stale or invalid is drawn as uncertain in the line diagram.
- REQ-007-04: An alert can be traced to its source record in one click (Phase 7 exit criterion).
- REQ-007-05: When the API is down, each page says so and offers a retry instead of showing empty data.
- REQ-007-06: Charts need no charting library (SVG components), so the app has three runtime dependencies.

## Acceptance criteria
- [x] AC-01: Component tests cover badges, charts, the line diagram (occupancy, aspects, uncertain trains), the alert table actions and loading or error states.
- [x] AC-02: Every page renders against the recorded API responses and its filters send the expected query.
- [x] AC-03: Evidence links resolve for all three alert sources; the simulator opens at the fired time and the track page highlights the anomaly.
- [x] AC-04: `npm run typecheck`, `npm test` and `npm run build` pass locally and in CI.
- [x] AC-05: `python -m scripts.sdd check` passes with the dashboard included in the wording scan, and the fixtures test passes.

## Data caveats & safety boundary
- The simulator page shows a synthetic line. It is not, and must not be connected to, any signalling or train control system.
- Equipment and track scores are unsupervised; the dashboard shows them against their thresholds as anomalies, never as faults or defects.
- Accident figures are counts of reported accidents with the FRA caveats shown next to them.
