"""Experiment 003: unsupervised anomaly scoring of track vibration with stability checks.

Pipeline: prepare -> windowed features -> chronological fit block -> robust z-score (E0)
and Isolation Forest (E1) -> threshold at a quantile of fit-block scores -> GPS alignment
-> density and stability metrics. Results are statistical anomaly scores, not defects.
"""

import json
from dataclasses import dataclass, field
from functools import partial
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
import yaml

from railguard.data.track_vibration import ColumnMap
from railguard.evaluation.experiment_config import IsolationForestParams
from railguard.models.baselines import IsolationForestScorer, RobustZScore, Scorer
from railguard.track.features import (
    SEGMENT_COL,
    TrackFeatureConfig,
    prepare,
    track_window_features,
    window_label,
)
from railguard.track.gps import GpsAlignConfig, align_gps, gps_fixes
from railguard.track.quality import TrackQualityReport, track_quality_report
from railguard.track.stability import (
    anomaly_density,
    cross_window_consistency,
    seed_stability,
    split_half,
)

MODELS: tuple[str, ...] = ("E0_robust_z", "E1_isolation_forest")
_TOP_WINDOWS = 20


@dataclass(frozen=True)
class TrackScoringConfig:
    fit_fraction: float = 0.5
    threshold_quantile: float = 0.99
    exclude_stats: tuple[str, ...] = ("mean", "rms")
    seed: int = 42
    stability_seeds: tuple[int, ...] = (1, 2, 3, 4, 5)
    top_fraction: float = 0.01
    chainage_bin_m: float = 1000.0
    isolation_forest: IsolationForestParams = field(
        default_factory=lambda: IsolationForestParams(200, 256, "auto")
    )

    def __post_init__(self) -> None:
        if not 0 < self.fit_fraction < 1:
            raise ValueError("fit_fraction must be in (0, 1)")
        if not 0 < self.threshold_quantile < 1:
            raise ValueError("threshold_quantile must be in (0, 1)")
        if not 0 < self.top_fraction <= 1:
            raise ValueError("top_fraction must be in (0, 1]")
        if self.chainage_bin_m <= 0:
            raise ValueError("chainage_bin_m must be positive")


@dataclass(frozen=True)
class TrackExperimentConfig:
    dataset_path: str
    sha256: str | None
    column_overrides: dict[str, str]
    gap_threshold_s: float
    features: TrackFeatureConfig
    gps: GpsAlignConfig
    scoring: TrackScoringConfig

    @classmethod
    def from_dict(cls, raw: dict[str, Any]) -> "TrackExperimentConfig":
        data = raw.get("dataset", {})
        feat = dict(raw.get("features", {}))
        if "window_s" in feat:
            feat["window_s"] = tuple(float(w) for w in feat["window_s"])
        if "fft_bands_hz" in feat:
            feat["fft_bands_hz"] = tuple((float(a), float(b)) for a, b in feat["fft_bands_hz"])
        score = dict(raw.get("scoring", {}))
        if "isolation_forest" in score:
            score["isolation_forest"] = IsolationForestParams(**score["isolation_forest"])
        for key in ("exclude_stats", "stability_seeds"):
            if key in score:
                score[key] = tuple(score[key])
        return cls(
            dataset_path=str(data["path"]),
            sha256=data.get("sha256"),
            column_overrides=dict(data.get("column_overrides") or {}),
            gap_threshold_s=float(raw.get("quality", {}).get("gap_threshold_s", 1.0)),
            features=TrackFeatureConfig(**feat),
            gps=GpsAlignConfig(**raw.get("gps", {})),
            scoring=TrackScoringConfig(**score),
        )


def load_track_experiment_config(path: str | Path) -> TrackExperimentConfig:
    with Path(path).open(encoding="utf-8") as handle:
        return TrackExperimentConfig.from_dict(yaml.safe_load(handle))


@dataclass
class TrackModelRun:
    model: str
    threshold: float
    density: dict[str, Any]
    top_windows: list[dict[str, Any]]
    split_half: dict[str, float | None]


@dataclass
class TrackExperimentResult:
    quality: TrackQualityReport
    feature_rows: int
    feature_count: int
    fit_rows: int
    location_confidence: dict[str, int]
    runs: list[TrackModelRun]
    seed_stability: dict[str, float | None]
    cross_window: dict[str, float | None]
    scores: pd.DataFrame = field(repr=False)

    def metrics(self) -> dict[str, Any]:
        return {
            "feature_rows": self.feature_rows,
            "feature_count": self.feature_count,
            "fit_rows": self.fit_rows,
            "location_confidence": self.location_confidence,
            "models": {
                r.model: {
                    "threshold": round(r.threshold, 6),
                    "density": r.density,
                    "split_half": r.split_half,
                    "top_windows": r.top_windows,
                }
                for r in self.runs
            },
            "seed_stability_E1": self.seed_stability,
            "cross_window_consistency_E0": self.cross_window,
        }

    def to_json(self) -> str:
        return json.dumps(self.metrics(), indent=2, sort_keys=True, allow_nan=False)


def scoring_columns(features: pd.DataFrame, exclude_stats: tuple[str, ...]) -> list[str]:
    cols = [c for c in features.columns if c != SEGMENT_COL]
    return [c for c in cols if c.split("__")[1] not in exclude_stats]


def _scorer(model: str, config: TrackScoringConfig) -> Scorer:
    if model == "E0_robust_z":
        return RobustZScore()
    return IsolationForestScorer(config.isolation_forest, config.seed)


def _top_windows(scores: pd.DataFrame, model: str, n: int) -> list[dict[str, Any]]:
    top = scores.sort_values(model, ascending=False, kind="stable").head(n)
    rows = []
    for ts, row in top.iterrows():
        rows.append(
            {
                "time": str(ts),
                "segment": int(row[SEGMENT_COL]),
                "anomaly_score": round(float(row[model]), 6),
                "lat": None if pd.isna(row["lat"]) else round(float(row["lat"]), 6),
                "lon": None if pd.isna(row["lon"]) else round(float(row["lon"]), 6),
                "chainage_km": (
                    None
                    if pd.isna(row["chainage_m"])
                    else round(float(row["chainage_m"]) / 1000, 3)
                ),
                "location_confidence": str(row["location_confidence"]),
            }
        )
    return rows


def run_track_experiment(
    df: pd.DataFrame, column_map: ColumnMap, config: TrackExperimentConfig
) -> TrackExperimentResult:
    """Run the whole experiment on a loaded frame (see ``load_track_vibration``)."""
    quality = track_quality_report(
        df, column_map, config.gap_threshold_s, config.gps.max_plausible_speed_mps
    )
    prepared = prepare(df, config.features)
    features = track_window_features(prepared, config.features)
    if len(features) < 10:
        raise ValueError(f"only {len(features)} scoring windows; need at least 10")
    cols = scoring_columns(features, config.scoring.exclude_stats)
    x = features[cols]
    fit_rows = max(2, int(len(x) * config.scoring.fit_fraction))
    located = align_gps(pd.DatetimeIndex(features.index), gps_fixes(df, config.gps), config.gps)
    scores = pd.concat([features[[SEGMENT_COL]], located], axis=1)
    runs: list[TrackModelRun] = []
    for model in MODELS:
        scorer = _scorer(model, config.scoring).fit(x.iloc[:fit_rows])
        values = scorer.score(x)
        scores[model] = values
        threshold = float(np.quantile(values[:fit_rows], config.scoring.threshold_quantile))
        runs.append(
            TrackModelRun(
                model=model,
                threshold=threshold,
                density=anomaly_density(
                    values,
                    threshold,
                    scores[SEGMENT_COL].to_numpy(),
                    scores["chainage_m"].to_numpy(dtype="float64"),
                    config.scoring.chainage_bin_m,
                ),
                top_windows=_top_windows(scores, model, _TOP_WINDOWS),
                split_half=split_half(
                    x, partial(_scorer, model, config.scoring), config.scoring.top_fraction
                ),
            )
        )
    labels = tuple(window_label(w) for w in config.features.window_s)
    return TrackExperimentResult(
        quality=quality,
        feature_rows=len(features),
        feature_count=len(cols),
        fit_rows=fit_rows,
        location_confidence={
            str(k): int(v) for k, v in sorted(scores["location_confidence"].value_counts().items())
        },
        runs=runs,
        seed_stability=seed_stability(
            x,
            fit_rows,
            config.scoring.isolation_forest,
            config.scoring.stability_seeds,
            config.scoring.top_fraction,
        ),
        cross_window=cross_window_consistency(x, fit_rows, labels),
        scores=scores,
    )
