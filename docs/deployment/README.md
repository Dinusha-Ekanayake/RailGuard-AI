# Running RailGuard AI with Docker

Research prototype for one person on their own machine. **Not an operational railway system**; do not expose it to a network.

## Start the stack

```bash
cp .env.example .env                    # optional: change ports or the local password
docker compose --profile demo up --build
```

- Dashboard: http://localhost:3000
- API and its OpenAPI page: http://localhost:8000/docs
- Postgres data lives in the `railguard_pgdata` volume.

You need Docker with Compose v2 (`docker compose version`). The first build downloads the Python, Node and Postgres images and takes a few minutes; later builds reuse the cached layers.

The `demo` profile runs the seeder once with synthetic, labelled records and all ten simulator scenarios. Without it (`docker compose up --build`) the database starts empty.

## Services

| Service | Image or build | Port (host) | Health check | Profile |
|---|---|---|---|---|
| `db` | `postgres:16-alpine` | not published | `pg_isready` every 5 s | always |
| `seed` | `docker/api.Dockerfile`, runs `scripts.seed_db --reset --demo` once | none | exits when done | `demo` |
| `api` | `docker/api.Dockerfile` (Python 3.12, `postgres` extra) | `API_PORT`, default 8000 | `GET /api/health` every 10 s | always |
| `frontend` | `frontend/Dockerfile` (Node 22, Next.js standalone) | `DASHBOARD_PORT`, default 3000 | `GET /` every 10 s | always |
| `mlflow` | `docker/mlflow.Dockerfile` (MLflow 3.18.1, SQLite store) | `MLFLOW_PORT`, default 5000 | `GET /health` every 10 s | `mlops` |

Start order follows the health checks: `db` first, then `seed` (if the `demo` profile is on), then `api`, then `frontend`. The API, dashboard and MLflow containers run as unprivileged users.

## Settings

Copy `.env.example` to `.env` and change what you need. Compose reads it automatically.

| Variable | Default | Used by |
|---|---|---|
| `POSTGRES_USER`, `POSTGRES_PASSWORD`, `POSTGRES_DB` | `railguard` each | `db`, and the API's database URL |
| `API_PORT` | `8000` | host port of the API |
| `DASHBOARD_PORT` | `3000` | host port of the dashboard |
| `MLFLOW_PORT` | `5000` | host port of MLflow |
| `NEXT_PUBLIC_API_URL` | `http://localhost:8000` | the address the **browser** uses to reach the API; baked into the dashboard at build time |
| `RAILGUARD_CORS_ORIGINS` | `http://localhost:3000` | origins the API accepts; must include the dashboard's address |

After changing `NEXT_PUBLIC_API_URL`, rebuild the dashboard with `docker compose build frontend`. The full list of settings, including those for running without Docker, is in the [configuration reference](../configuration.md).

## Everyday commands

```bash
docker compose ps                                   # services and their health
docker compose logs -f api                          # follow the API log
docker compose --profile demo run --rm seed         # reload the demo data (clears acknowledgements)
docker compose exec db psql -U railguard railguard  # open a SQL shell
docker compose up --build api frontend              # rebuild after changing code
```

## Load real pipeline outputs

Run the experiments on the host first (see the [command reference](../cli.md) and the dataset register), then seed from their output folders, which the container sees through a bind mount:

```bash
docker compose run --rm \
  -v "$PWD/docs/experiments:/app/docs/experiments:ro" \
  -v "$PWD/datasets:/app/datasets:ro" \
  api python -m scripts.seed_db --reset
```

The seeder's defaults point at the paths the runners write (`docs/experiments/exp002`, `docs/experiments/exp003`, `datasets/processed/fra_accidents.parquet`) and at the MetroPT-3 CSV with its registered checksum. Anything missing is skipped and listed; real mode never invents records.

## Track experiments with MLflow

```bash
docker compose --profile mlops up -d mlflow          # http://localhost:5000
pip install -e ".[mlops]"
python -m scripts.run_exp003 --out docs/experiments/exp003 --mlflow-uri http://localhost:5000
python -m scripts.log_experiment exp002 --out docs/experiments/exp002 --tracking-uri http://localhost:5000
```

Each run records the dataset SHA-256, seed, configuration and commit as parameters, every number in `metrics.json` as a metric, the plots and reports as artefacts, and the task and limitations as tags. MLflow's usage reporting is switched off.

## Security notes

- The stack is meant for one person on one machine. The default database password is in `.env.example`; change it if anyone else can reach your machine.
- The API has no authentication. Anyone who can reach it can acknowledge and resolve alerts and start simulator runs. Do not publish its port beyond `localhost`.
- No container connects to anything outside the stack, and nothing sends commands to real equipment.

## Stop

```bash
docker compose --profile demo --profile mlops down      # add -v to delete the data volumes
```

`down -v` deletes the Postgres and MLflow volumes, so the next start begins with an empty database and no tracked runs.

If something does not start, see [Troubleshooting](../troubleshooting.md#docker).
