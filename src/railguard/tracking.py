"""Record experiment outputs in MLflow (master doc §11.1).

The experiment runners write ``metrics.json`` and ``run_info.json`` to an output
folder. :func:`log_experiment` copies them into one MLflow run: configuration,
seed, dataset checksum and commit as parameters; every number in the metrics
file as a metric; the folder's files (except the large ``scores.csv``) as
artefacts; and the task and limitations as tags, so a run is never read
without them.

MLflow is optional (``pip install -e ".[mlops]"``). Nothing here is imported
by the pipelines themselves.
"""

from __future__ import annotations

import json
import os
import re
from collections.abc import Iterator, Mapping
from dataclasses import dataclass
from pathlib import Path
from typing import Any

# Keys that name an item in a list of results, used instead of its position.
_ID_KEYS = ("model", "variant", "name", "split", "event_id", "rule_id", "scenario_id")
_UNSAFE = re.compile(r"[^0-9A-Za-z_\-./ ]")
SKIP_ARTIFACTS = frozenset({"scores.csv"})
NOTICE = "Research prototype; not an operational railway system."


@dataclass(frozen=True)
class ExperimentCard:
    """What an experiment measures and what it must not be read as."""

    experiment: str
    task: str
    limitations: str
    data_label: str = "real"


CARDS: dict[str, ExperimentCard] = {
    "exp002": ExperimentCard(
        "EXP-002 MetroPT-3 baselines",
        "unsupervised anomaly detection on compressor sensor windows",
        "Four documented failure events; scores are anomalies, not failure forecasts. "
        "Thresholds are frozen on validation; report event counts, not accuracy.",
    ),
    "exp003": ExperimentCard(
        "EXP-003 track vibration",
        "unsupervised anomaly scoring of in-service vibration windows",
        "Unlabelled data; anomalies are leads for inspection, not inspected defects. "
        "Location depends on GPS quality (location confidence).",
    ),
}


def _key(part: str) -> str:
    return _UNSAFE.sub("_", part)


def _item_name(item: Any, index: int) -> str:
    if isinstance(item, Mapping):
        named = [str(item[k]) for k in _ID_KEYS if k in item and item[k] is not None]
        if named:
            return "_".join(named)
    return str(index)


def flatten(value: Any, prefix: str = "") -> Iterator[tuple[str, Any]]:
    """Yield ``(dotted.key, leaf)`` for every scalar leaf of nested dicts and lists."""
    if isinstance(value, Mapping):
        for k, v in value.items():
            if k in _ID_KEYS and prefix:
                continue  # already part of the key
            yield from flatten(v, f"{prefix}.{_key(str(k))}" if prefix else _key(str(k)))
    elif isinstance(value, list | tuple):
        if value and all(isinstance(v, str) for v in value):
            yield prefix, ",".join(value)
            return
        for i, item in enumerate(value):
            yield from flatten(item, f"{prefix}.{_key(_item_name(item, i))}")
    else:
        yield prefix, value


def split_leaves(value: Any, prefix: str = "") -> tuple[dict[str, float], dict[str, str]]:
    """Numbers become metrics; strings and booleans become parameters; None is dropped."""
    metrics: dict[str, float] = {}
    params: dict[str, str] = {}
    for key, leaf in flatten(value, prefix):
        if leaf is None or not key:
            continue
        if isinstance(leaf, bool) or not isinstance(leaf, int | float):
            params[key] = str(leaf)
        else:
            metrics[key] = float(leaf)
    return metrics, params


def _read_json(path: Path) -> Any:
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}


def collect(out_dir: Path) -> tuple[dict[str, float], dict[str, str]]:
    """Metrics and parameters of one experiment output folder."""
    run_info = _read_json(out_dir / "run_info.json")
    metrics_doc = _read_json(out_dir / "metrics.json")
    if not run_info and not metrics_doc:
        raise FileNotFoundError(f"no metrics.json or run_info.json in {out_dir}")
    if isinstance(metrics_doc, Mapping):
        # Feature name lists are long and already in run_info; count them instead.
        metrics_doc = {k: v for k, v in metrics_doc.items() if k != "features"}
    metrics, extra_params = split_leaves(metrics_doc)
    info_metrics, params = split_leaves(run_info)
    params.update(extra_params)
    # Numbers in run_info (config values, seed, row counts) describe the run.
    params.update({k: f"{v:g}" for k, v in info_metrics.items() if k != "run_seconds"})
    if "run_seconds" in info_metrics:
        metrics["run_seconds"] = info_metrics["run_seconds"]
    return metrics, {k: v[:5000] for k, v in params.items()}


def log_experiment(
    out_dir: Path,
    card: ExperimentCard,
    *,
    tracking_uri: str | None = None,
    run_name: str | None = None,
) -> str:
    """Log one output folder as an MLflow run and return its run id."""
    # Keep runs local: no usage reporting unless the user turns it back on.
    os.environ.setdefault("MLFLOW_DISABLE_TELEMETRY", "true")
    os.environ.setdefault("MLFLOW_DISABLE_AGENT_HINT", "1")
    import mlflow  # optional dependency

    metrics, params = collect(out_dir)
    if tracking_uri:
        mlflow.set_tracking_uri(tracking_uri)
    mlflow.set_experiment(card.experiment)
    with mlflow.start_run(run_name=run_name or out_dir.name) as run:
        mlflow.set_tags(
            {
                "railguard.task": card.task,
                "railguard.limitations": card.limitations,
                "railguard.data_label": card.data_label,
                "railguard.notice": NOTICE,
                "mlflow.source.git.commit": params.get("git_commit", "unknown"),
            }
        )
        items = sorted(params.items())
        for start in range(0, len(items), 100):
            mlflow.log_params(dict(items[start : start + 100]))
        mlflow.log_metrics(metrics)
        for path in sorted(out_dir.rglob("*")):
            if path.is_file() and path.name not in SKIP_ARTIFACTS:
                parent = path.parent.relative_to(out_dir).as_posix()
                mlflow.log_artifact(str(path), None if parent == "." else parent)
        return str(run.info.run_id)
