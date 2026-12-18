# Demo script (about 10 minutes)

A walk-through for a reviewer. Everything shown in the demo profile is synthetic and labelled so.

## Before you start

```bash
docker compose --profile demo up --build -d --wait
```

Open http://localhost:3000. The API's OpenAPI page is at http://localhost:8000/docs.

## 1. Overview (1 minute)

- Point out the research prototype notice at the top of every page.
- The cards show open alerts, equipment, track anomaly episodes, incidents and simulator runs. "Where the data comes from" shows whether each table holds real or synthetic records.

## 2. Simulator and rule engine (3 minutes)

- Open **Simulator**, pick **S09 Head-on approach** and press **Run scenario**.
- Press **Play** to replay it: two opposing trains with overlapping movement authorities. AUTH_CONFLICT fires first, then HEAD_ON_CLOSING as time to collision drops under 180 s.
- Switch to **S10 Recovery** to show a warning that clears when the follower brakes and stays in the alert history.
- Say that each scenario's expected rules are stored and CI fails if the engine's behaviour changes (`python -m scripts.run_scenarios`).

## 3. Alert investigation (2 minutes)

- Open **Alerts**, filter by source.
- Press **View evidence** on a safety rule alert: the simulator opens that run at the frame where the rule fired.
- Press **View evidence** on an equipment alert: the equipment page shows the anomaly episode and its readings.
- Acknowledge an alert, then resolve it, and show that the overview's open count drops.

## 4. Equipment and track (2 minutes)

- **Equipment:** sensor series with anomaly episodes and their thresholds. With the real MetroPT-3 outputs loaded, the scores are from EXP-002.
- **Track:** the route map, score against threshold along the route and anomalies per 1 km segment, then the episode list with each location confidence. An anomaly is unusual vibration, not an inspected defect.

## 5. History and models (1 minute)

- **Incidents:** FRA Form 54 counts by year, type and cause, with the caveats shown beside them.
- **Models:** each model version with its task, data label and limitations, and the spread of its scores against the threshold by month.

## 6. Reproducibility (1 minute)

- `docker compose --profile mlops up -d mlflow` and open http://localhost:5000 to show a logged experiment run with its dataset checksum, configuration, commit and plots.
- Point to the experiment cards in `docs/experiments` and the final report in `docs/report.md`.

## Close

```bash
docker compose --profile demo --profile mlops down -v
```
