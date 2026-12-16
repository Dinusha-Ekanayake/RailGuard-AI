"""CLI: create the RailGuard AI database and fill it.

Real mode (default) loads only what the pipelines produced; any missing input is skipped
and listed. ``--demo`` adds clearly labelled synthetic records instead, for exploring the
dashboard without the raw datasets. Simulator scenarios are always run (they are synthetic).

    python -m scripts.seed_db --reset                 # real outputs, where present
    python -m scripts.seed_db --reset --demo          # synthetic demo data only
"""

import argparse
import json
import logging
from pathlib import Path

from railguard.api.core.config import Settings
from railguard.api.db.session import Database
from railguard.api.services import ingest
from railguard.api.services.simulator import ScenarioLibrary

METROPT_CSV = Path("datasets/raw/metropt+3+dataset/MetroPT3(AirCompressor).csv")
METROPT_SHA = "db30ccb4ea402e3c8bf2c99db06e288d4f2a772f6928f9dbe26a920d69793e24"


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawTextHelpFormatter
    )
    parser.add_argument(
        "--database-url", help="defaults to RAILGUARD_DATABASE_URL or ./railguard.db"
    )
    parser.add_argument("--reset", action="store_true", help="drop and recreate every table first")
    parser.add_argument(
        "--demo", action="store_true", help="synthetic demo data instead of real outputs"
    )
    parser.add_argument("--demo-seed", type=int, default=7)
    parser.add_argument("--no-scenarios", action="store_true", help="skip the simulator runs")
    parser.add_argument("--metropt-csv", type=Path, default=METROPT_CSV)
    parser.add_argument("--metropt-sha256", default=METROPT_SHA)
    parser.add_argument("--reading-interval", default="30min", help="resampling for readings")
    parser.add_argument("--exp002-dir", type=Path, default=Path("docs/experiments/exp002"))
    parser.add_argument("--exp002-merge-gap", default="10min")
    parser.add_argument("--exp003-dir", type=Path, default=Path("docs/experiments/exp003"))
    parser.add_argument("--track-model", default="E0_robust_z")
    parser.add_argument("--track-merge-gap", default="5s")
    parser.add_argument(
        "--fra-extract", type=Path, default=Path("datasets/processed/fra_accidents.parquet")
    )
    return parser


def main(argv: list[str] | None = None) -> dict[str, object]:
    args = build_parser().parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    settings = Settings.from_env()
    database = Database(args.database_url or settings.database_url)
    if args.reset:
        database.drop_all()
    database.create_all()
    report = ingest.IngestReport()
    with database.session() as session:
        if args.demo:
            ingest.seed_demo(session, report, seed=args.demo_seed)
        else:
            equipment = ingest.ingest_metropt(
                session, args.metropt_csv, args.metropt_sha256, args.reading_interval, report
            )
            if equipment is None:
                report.skipped["equipment_anomalies"] = "no MetroPT-3 equipment loaded"
            else:
                ingest.ingest_equipment_scores(
                    session,
                    equipment,
                    args.exp002_dir / "scores.csv",
                    args.exp002_dir / "metrics.json",
                    args.exp002_merge_gap,
                    report,
                )
            ingest.ingest_track(
                session,
                args.exp003_dir / "scores.csv",
                args.exp003_dir / "metrics.json",
                args.track_model,
                args.track_merge_gap,
                report,
            )
            ingest.ingest_fra(session, args.fra_extract, report)
        if not args.no_scenarios:
            library = ScenarioLibrary.load(settings.scenarios_dir, settings.rules_config)
            ingest.run_all_scenarios(session, library, report)
    result = report.to_dict()
    print(json.dumps(result, indent=2))
    return result


if __name__ == "__main__":
    main()
