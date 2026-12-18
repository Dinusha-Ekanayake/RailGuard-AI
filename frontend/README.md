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
