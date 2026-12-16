"""Log an experiment output folder to MLflow.

    python -m scripts.log_experiment exp002 --out docs/experiments/exp002
    python -m scripts.log_experiment exp003 --out docs/experiments/exp003 \\
        --tracking-uri http://localhost:5000

Needs the ``mlops`` extra. Without ``--tracking-uri`` MLflow uses
``MLFLOW_TRACKING_URI``, or a local ``mlruns`` folder.
"""

from __future__ import annotations

import argparse
from pathlib import Path

from railguard.tracking import CARDS, log_experiment


def main(argv: list[str] | None = None) -> str:
    parser = argparse.ArgumentParser(description="Log an experiment output folder to MLflow.")
    parser.add_argument("experiment", choices=sorted(CARDS))
    parser.add_argument("--out", type=Path, required=True, help="the runner's output folder")
    parser.add_argument("--tracking-uri", help="MLflow tracking URI")
    parser.add_argument("--run-name")
    args = parser.parse_args(argv)
    run_id = log_experiment(
        args.out, CARDS[args.experiment], tracking_uri=args.tracking_uri, run_name=args.run_name
    )
    print(f"logged {args.out} to MLflow run {run_id}")
    return run_id


if __name__ == "__main__":
    main()
