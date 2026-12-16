"""CLI: run experiment 003 (track vibration anomaly scoring) and write its outputs.

Writes ``quality.json`` (data quality), ``metrics.json`` (deterministic results),
``results.md`` (readable summary), ``run_info.json`` (provenance) and ``scores.csv``
(one row per scoring window). Scores are statistical anomalies, never track defects.
"""

import argparse
import json
import logging
import time
from pathlib import Path
from typing import Any

from railguard.data.track_vibration import load_track_vibration
from railguard.track.experiment import (
    MODELS,
    TrackExperimentConfig,
    TrackExperimentResult,
    load_track_experiment_config,
    run_track_experiment,
)
from scripts.run_exp002 import _git_commit, _git_dirty


def _fmt(value: Any) -> str:
    return "n/a" if value is None else f"{value:.3f}" if isinstance(value, float) else str(value)


def results_markdown(result: TrackExperimentResult) -> str:
    q = result.quality
    lines = [
        "# EXP-003 results: track vibration anomaly scoring",
        "",
        "Scores mark statistically unusual windows of onboard sensor data. They are not "
        "inspected track defects and need on-site inspection before any conclusion.",
        "",
        "## Data",
        "",
        f"- Rows: {q.rows}; nominal rate {q.nominal_rate_hz} Hz; "
        f"duration {q.duration_s / 3600:.2f} h",
        f"- Gaps over {q.gap_threshold_s} s: {q.gap_count} ({q.total_gap_s:.1f} s in total)",
        f"- Duplicate timestamps: {q.duplicate_timestamps}",
        f"- GPS valid fraction: {_fmt(q.gps.valid_fraction)}; path {q.gps.path_length_km} km; "
        f"implausible jumps {q.gps.implausible_jumps}",
        f"- Scoring windows: {result.feature_rows} ({result.feature_count} features); "
        f"fit block: first {result.fit_rows}",
        f"- Location confidence: {result.location_confidence}",
        "",
        "## Models",
        "",
        "| Model | Threshold | Flagged windows | Flagged share | Concentration (chance) "
        "| Concentration p | Split-half Spearman | Split-half top-1% overlap |",
        "|---|---|---|---|---|---|---|---|",
    ]
    for run in result.runs:
        d = run.density
        lines.append(
            f"| {run.model} | {run.threshold:.4f} | {d['flagged']} | {d['flagged_fraction']:.4f} "
            f"| {_fmt(d.get('concentration'))} ({_fmt(d.get('concentration_baseline'))}) "
            f"| {_fmt(d.get('concentration_p'))} | {_fmt(run.split_half['spearman'])} "
            f"| {_fmt(run.split_half['top_jaccard'])} |"
        )
    s = result.seed_stability
    lines += [
        "",
        "## Stability",
        "",
        f"- E1 across seeds: mean Spearman {_fmt(s['mean_spearman'])}, minimum "
        f"{_fmt(s['min_spearman'])}, mean top-1% overlap {_fmt(s['mean_top_jaccard'])}",
        *(f"- E0 window sizes {k}: Spearman {_fmt(v)}" for k, v in result.cross_window.items()),
        "",
        "Concentration is the share of flagged windows in the busiest 10% of 1 km chainage "
        "bins. The value in brackets is the same share for flags placed at random (sparse "
        "flags cluster by chance); p is how often random placement is at least as concentrated.",
        "",
    ]
    return "\n".join(lines)


def write_outputs(
    result: TrackExperimentResult,
    config: TrackExperimentConfig,
    out: Path,
    elapsed_s: float,
    sha: str,
) -> None:
    out.mkdir(parents=True, exist_ok=True)
    (out / "quality.json").write_text(result.quality.to_json() + "\n", encoding="utf-8")
    (out / "metrics.json").write_text(result.to_json() + "\n", encoding="utf-8")
    (out / "results.md").write_text(results_markdown(result), encoding="utf-8")
    columns = [
        "segment_id",
        "lat",
        "lon",
        "chainage_m",
        "gps_age_s",
        "location_confidence",
        *MODELS,
    ]
    result.scores[columns].to_csv(out / "scores.csv", float_format="%.6g")
    info = {
        "dataset": config.dataset_path,
        "dataset_sha256": sha,
        "git_commit": _git_commit(),
        "git_dirty": _git_dirty(),
        "elapsed_s": round(elapsed_s, 1),
    }
    (out / "run_info.json").write_text(
        json.dumps(info, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0] if __doc__ else None)
    parser.add_argument("--config", default="configs/exp003_track_vibration.yaml")
    parser.add_argument("--data", help="override the dataset path from the config")
    parser.add_argument("--out", default="docs/experiments/exp003")
    parser.add_argument("--no-checksum", action="store_true", help="skip the SHA-256 check")
    parser.add_argument("--mlflow-uri", help="also log the outputs to this MLflow tracking URI")
    args = parser.parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    config = load_track_experiment_config(args.config)
    path = Path(args.data or config.dataset_path)
    if not path.exists():
        print(f"dataset not found: {path} (see datasets/metadata/dataset-register.md)")
        return 2
    start = time.monotonic()
    df, meta, cmap = load_track_vibration(
        path, None if args.no_checksum else config.sha256, config.column_overrides
    )
    print(f"mapped columns: {cmap.mapping}; unmapped: {list(cmap.unmapped)}")
    result = run_track_experiment(df, cmap, config)
    write_outputs(result, config, Path(args.out), time.monotonic() - start, meta.sha256)
    print(results_markdown(result))
    if args.mlflow_uri:
        from railguard.tracking import CARDS, log_experiment

        log_experiment(Path(args.out), CARDS["exp003"], tracking_uri=args.mlflow_uri)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
