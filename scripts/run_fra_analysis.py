"""CLI: FRA Form 54 reports to unique accidents, then descriptive summaries.

Writes ``summary.json`` (deterministic) and ``results.md`` to the summary folder and a
clean one-row-per-accident extract (Parquet) to ``datasets/processed`` (gitignored).
"""

import argparse
import logging
from pathlib import Path
from typing import Any

import yaml

from railguard.data.fra_form54 import load_form54
from railguard.fra.accidents import build_accidents
from railguard.fra.analysis import describe, results_markdown, to_json


def load_config(path: str | Path) -> dict[str, Any]:
    with Path(path).open(encoding="utf-8") as handle:
        raw: dict[str, Any] = yaml.safe_load(handle)
    return raw


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="FRA Form 54 accident analysis")
    parser.add_argument("--config", default="configs/fra_form54.yaml")
    parser.add_argument("--data", help="override the dataset path from the config")
    parser.add_argument("--out", help="override the summary folder")
    parser.add_argument("--extract", help="override the Parquet extract path")
    parser.add_argument("--no-checksum", action="store_true")
    args = parser.parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    config = load_config(args.config)
    data = config["dataset"]
    path = Path(args.data or data["path"])
    if not path.exists():
        print(f"dataset not found: {path} (see datasets/metadata/dataset-register.md)")
        return 2
    reports, _, cmap = load_form54(
        path, None if args.no_checksum else data.get("sha256"), data.get("column_overrides")
    )
    accidents, dedupe = build_accidents(
        reports, bool(config.get("grain", {}).get("match_by_place_time", False))
    )
    output = config.get("output", {})
    summary = describe(accidents, dedupe, cmap, int(output.get("top", 15)))
    out = Path(args.out or output.get("summary_dir", "docs/analysis/fra"))
    out.mkdir(parents=True, exist_ok=True)
    (out / "summary.json").write_text(to_json(summary) + "\n", encoding="utf-8")
    (out / "results.md").write_text(results_markdown(summary), encoding="utf-8")
    extract = Path(
        args.extract or output.get("extract", "datasets/processed/fra_accidents.parquet")
    )
    extract.parent.mkdir(parents=True, exist_ok=True)
    text_cols = [c for c in accidents.columns if accidents[c].dtype == "object"]
    accidents.astype(dict.fromkeys(text_cols, "string")).to_parquet(extract, index=False)
    print(results_markdown(summary))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
