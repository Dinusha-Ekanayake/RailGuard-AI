"""Stability metrics for unsupervised track scores (REQ-003-06).

The track dataset has no labels, so we cannot measure detection. Instead we ask whether a
score is stable: does it survive a change of fit data, random seed or window size, and
does it concentrate in places rather than spread like noise.
"""

import math
from collections.abc import Callable
from itertools import combinations
from typing import Any

import numpy as np
import pandas as pd

from railguard.evaluation.experiment_config import IsolationForestParams
from railguard.models.baselines import IsolationForestScorer, RobustZScore, Scorer


def _ranks(x: np.ndarray) -> np.ndarray:
    return np.asarray(pd.Series(x).rank(method="average").to_numpy(), dtype="float64")


def spearman(a: np.ndarray, b: np.ndarray) -> float:
    """Spearman rank correlation; NaN when either input is constant or shorter than 2."""
    if a.size != b.size:
        raise ValueError("inputs must have the same length")
    if a.size < 2:
        return math.nan
    ra, rb = _ranks(a), _ranks(b)
    if ra.std() == 0 or rb.std() == 0:
        return math.nan
    return float(np.corrcoef(ra, rb)[0, 1])


def top_fraction_jaccard(a: np.ndarray, b: np.ndarray, fraction: float) -> float:
    """Overlap of the highest-scoring ``fraction`` of rows (ties broken by position)."""
    if not 0 < fraction <= 1:
        raise ValueError("fraction must be in (0, 1]")
    k = max(1, int(round(fraction * a.size)))
    top_a = set(np.argsort(-a, kind="stable")[:k].tolist())
    top_b = set(np.argsort(-b, kind="stable")[:k].tolist())
    return len(top_a & top_b) / len(top_a | top_b)


def _round(value: float) -> float | None:
    return None if math.isnan(value) else round(value, 6)


def split_half(
    features: pd.DataFrame, make_scorer: Callable[[], Scorer], top_fraction: float
) -> dict[str, float | None]:
    """Fit on the first and on the second chronological half, score everything with both."""
    half = len(features) // 2
    if half < 2:
        return {"spearman": None, "top_jaccard": None}
    first = make_scorer().fit(features.iloc[:half]).score(features)
    second = make_scorer().fit(features.iloc[half:]).score(features)
    return {
        "spearman": _round(spearman(first, second)),
        "top_jaccard": _round(top_fraction_jaccard(first, second, top_fraction)),
    }


def seed_stability(
    features: pd.DataFrame,
    fit_rows: int,
    params: IsolationForestParams,
    seeds: tuple[int, ...],
    top_fraction: float,
) -> dict[str, float | None]:
    """Pairwise agreement of Isolation Forest scores across random seeds."""
    if len(seeds) < 2:
        return {"mean_spearman": None, "min_spearman": None, "mean_top_jaccard": None}
    fit = features.iloc[:fit_rows]
    scores = [IsolationForestScorer(params, s).fit(fit).score(features) for s in seeds]
    rho = [spearman(a, b) for a, b in combinations(scores, 2)]
    jac = [top_fraction_jaccard(a, b, top_fraction) for a, b in combinations(scores, 2)]
    return {
        "mean_spearman": _round(float(np.nanmean(rho))),
        "min_spearman": _round(float(np.nanmin(rho))),
        "mean_top_jaccard": _round(float(np.mean(jac))),
    }


def cross_window_consistency(
    features: pd.DataFrame, fit_rows: int, window_labels: tuple[str, ...]
) -> dict[str, float | None]:
    """Spearman between robust z-scores built from one window size at a time."""
    scores: dict[str, np.ndarray] = {}
    for label in window_labels:
        cols = [c for c in features.columns if c.endswith(f"__{label}")]
        if cols:
            scores[label] = RobustZScore().fit(features[cols].iloc[:fit_rows]).score(features[cols])
    return {
        f"{a}_vs_{b}": _round(spearman(scores[a], scores[b]))
        for a, b in combinations(sorted(scores, key=lambda s: float(s[:-1])), 2)
    }


def anomaly_density(
    scores: np.ndarray,
    threshold: float,
    segments: np.ndarray,
    chainage_m: np.ndarray,
    bin_m: float,
    top_bins: int = 10,
    permutations: int = 200,
    seed: int = 0,
) -> dict[str, Any]:
    """Share of windows over the threshold overall, per segment and per chainage bin.

    ``concentration`` is the share of flagged windows that fall in the top 10% of chainage
    bins by flag count. Sparse flags concentrate by chance, so the same statistic is computed
    for ``permutations`` random placements of the same number of flags (fixed seed):
    ``concentration_baseline`` is their mean and ``concentration_p`` the share at least as
    concentrated as observed. A small p means flags cluster in place more than chance.
    """
    flagged = scores > threshold
    per_segment = (
        pd.DataFrame({"segment": segments, "flag": flagged})
        .groupby("segment")["flag"]
        .agg(["size", "mean"])
    )
    result: dict[str, Any] = {
        "windows": int(scores.size),
        "flagged": int(flagged.sum()),
        "flagged_fraction": round(float(flagged.mean()), 6) if scores.size else 0.0,
        "segments_with_flags": int((per_segment["mean"] > 0).sum()),
        "segments": len(per_segment),
    }
    located = np.isfinite(chainage_m)
    if located.any() and bin_m > 0:
        bins = np.floor(chainage_m[located] / bin_m).astype("int64")
        table = (
            pd.DataFrame({"bin": bins, "flag": flagged[located]})
            .groupby("bin")["flag"]
            .agg(["size", "sum"])
        )
        n_top = max(1, int(math.ceil(0.1 * len(table))))
        total_flags = float(table["sum"].sum())
        ranked = table.sort_values(["sum", "size"], ascending=[False, False], kind="stable")
        result["chainage_bin_m"] = bin_m
        result["located_windows"] = int(located.sum())
        result["concentration"] = None
        result["concentration_baseline"] = None
        result["concentration_p"] = None
        if total_flags:
            observed = float(ranked["sum"].iloc[:n_top].sum()) / total_flags
            codes = np.unique(bins, return_inverse=True)[1]
            rng = np.random.default_rng(seed)
            k = int(total_flags)
            null = np.empty(permutations)
            for i in range(permutations):
                picks = rng.choice(codes.size, size=k, replace=False)
                counts = np.sort(np.bincount(codes[picks], minlength=len(table)))[::-1]
                null[i] = counts[:n_top].sum() / k
            result["concentration"] = round(observed, 6)
            result["concentration_baseline"] = round(float(null.mean()), 6)
            result["concentration_p"] = round(
                float((1 + (null >= observed - 1e-12).sum()) / (permutations + 1)), 6
            )
        result["top_bins"] = [
            {
                "from_km": round(b * bin_m / 1000, 3),
                "to_km": round((b + 1) * bin_m / 1000, 3),
                "windows": int(size),
                "flagged": int(hits),
            }
            for b, size, hits in zip(
                ranked.index.to_numpy(dtype="int64").tolist()[:top_bins],
                ranked["size"].tolist()[:top_bins],
                ranked["sum"].tolist()[:top_bins],
                strict=True,
            )
            if hits > 0
        ]
    return result
