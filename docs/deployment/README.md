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

The `demo` profile runs the seeder once with synthetic, labelled records and all ten simulator scenarios. Without it (`docker compose up --build`) the database starts empty.

## Load real pipeline outputs

Run the experiments on the host first (see the dataset register), then seed from their output folders, which the container sees through a bind mount:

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

## Stop

```bash
docker compose --profile demo --profile mlops down      # add -v to delete the data volumes
```
