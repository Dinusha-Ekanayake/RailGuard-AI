# RailGuard AI dashboard

Research dashboard for the RailGuard AI prototype (spec 007). **It is not a railway control, signalling or safety system.** Everything it shows comes from the RailGuard API, and every record says whether it is synthetic or real data.

## Run it

Start the API first (see [`docs/api/README.md`](../docs/api/README.md)), for example with demo data:

```bash
python -m scripts.seed_db --reset --demo
uvicorn railguard.api.main:app --port 8000
```

Then, in `frontend/` (Node 20 or newer):

```bash
npm ci
cp .env.example .env.local   # NEXT_PUBLIC_API_URL=http://localhost:8000
npm run dev                  # http://localhost:3000
```

## Configuration

| Variable | Default | Meaning |
|---|---|---|
| `NEXT_PUBLIC_API_URL` | `http://localhost:8000` | where the browser calls the API. Next.js inlines it at build time, so restart `npm run dev` or rebuild after changing it |

The API must list the dashboard's origin in `RAILGUARD_CORS_ORIGINS` (default `http://localhost:3000`).

## Scripts

| Command | What it does |
|---|---|
| `npm run dev` | development server with hot reload on port 3000 |
| `npm run build` | production build (`output: "standalone"`, used by the Docker image) |
| `npm start` | serve a production build |
| `npm run typecheck` | `tsc --noEmit` in strict mode |
| `npm test` | Vitest with Testing Library in jsdom |
| `npm run check` | type check, then tests |
| `npm run e2e` | Playwright click-through of every page against the real API on demo data (see the [testing guide](../docs/testing.md#end-to-end-browser-tests)) |

## Project structure

```text
frontend/
├── src/app/                Next.js App Router pages, one folder per page
│   ├── layout.tsx          shell: navigation and the research prototype notice
│   ├── page.tsx            operations overview
│   └── alerts/ equipment/ incidents/ models/ simulator/ track/
├── src/components/         shared UI: AlertTable, Badges, charts (BarChart, LineChart,
│                           ScatterPlot), Nav, StatCard, States, TrackDiagram
├── src/lib/
│   ├── api.ts              typed client for every API endpoint
│   ├── types.ts            response types matching the API schemas
│   ├── useApi.ts           loading, error and reload state for a request
│   ├── evidence.ts         builds an alert's evidence link from its detail ids
│   ├── format.ts, scale.ts number, date and label formatting; chart scales
│   └── track.ts            track segment helpers
├── src/__tests__/          Vitest tests and the recorded API fixtures
├── e2e/                    Playwright end-to-end tests (playwright.config.ts starts the servers)
├── Dockerfile              three-stage build, runs as the node user
└── .env.example
```

Charts are plain SVG components, so the dashboard has no charting dependency. Every page is a client component that loads its data through `useApi` and renders loading, error and empty states with the components in `States.tsx`.

## Pages

| Page | Path | What it shows |
|---|---|---|
| Operations overview | `/` | counts, open alerts by severity and source, where each table's data comes from |
| Equipment | `/equipment`, `/equipment/{id}` | monitored units; readings per signal with anomaly episodes shaded |
| Track intelligence | `/track` | route map, score along the route, anomalies per 1 km segment and the episode list, each with location confidence |
| Historical incidents | `/incidents` | FRA accident counts by year, type, cause group and state, with caveats |
| Simulator | `/simulator` | run a synthetic scenario and replay it on a line diagram |
| Alert investigation | `/alerts` | filter, acknowledge and resolve alerts; each links to its evidence |
| Model monitoring | `/models` | model versions, metrics by split, limitations and score distribution by month or week |

An alert's **View evidence** link opens the unit's readings, the highlighted track anomaly, or the simulator run at the time the rule fired.

## Add a page

1. Create `src/app/<name>/page.tsx` with `"use client"` and a default export. Next.js does not allow other exports from a page file, so put helpers in `src/lib/` or `src/components/`.
2. Add the endpoint call to `src/lib/api.ts` and its response type to `src/lib/types.ts`.
3. Load data with `useApi` and wrap the result in `Async` so loading and error states look the same as elsewhere.
4. Add the page to the navigation in `src/components/Nav.tsx`.
5. Show the record's `data_label` wherever synthetic and real data can appear together.
6. Add a test in `src/__tests__/pages.test.tsx` that renders the page against the recorded fixtures.

## Check it

```bash
npm run typecheck
npm test
npm run build
```

Page tests replay API responses recorded from the real API on demo data (`src/__tests__/fixtures/api.json`). After changing an API response, record them again from the repo root and commit the file:

```bash
python -m scripts.export_api_fixtures
```

`pytest tests/test_api_fixtures.py` fails while the recording is out of date. The repo's wording check (`python -m scripts.sdd check`) also scans `src/` here for claims the prototype cannot support.

## Troubleshooting

- **"Could not reach the API":** the API is not running, or `NEXT_PUBLIC_API_URL` points somewhere else. Check `curl http://localhost:8000/api/health`, then restart `npm run dev`.
- **CORS error in the browser console:** add the dashboard's origin to `RAILGUARD_CORS_ORIGINS` and restart the API.
- **Empty pages:** seed the database (`python -m scripts.seed_db --reset --demo`).

More in [Troubleshooting](../docs/troubleshooting.md#dashboard).
