"""Windowed features, GPS alignment, stability and experiment 003 on synthetic data."""

import json
import math
from pathlib import Path

import numpy as np
import pandas as pd
import pytest
from scipy import stats  # type: ignore[import-untyped]

from railguard.data.track_vibration import load_track_vibration
from railguard.evaluation.experiment_config import IsolationForestParams
from railguard.models.baselines import RobustZScore
from railguard.track.experiment import (
    TrackExperimentConfig,
    TrackScoringConfig,
    load_track_experiment_config,
    run_track_experiment,
    scoring_columns,
)
from railguard.track.features import (
    ACC_MAG,
    SEGMENT_COL,
    TrackFeatureConfig,
    _moments,
    feature_columns,
    prepare,
    track_window_features,
)
from railguard.track.gps import GpsAlignConfig, LocationConfidence, align_gps, gps_fixes
from railguard.track.stability import (
    anomaly_density,
    cross_window_consistency,
    seed_stability,
    spearman,
    split_half,
    top_fraction_jaccard,
)
from tests.conftest import ROOT
from tests.track_synthetic import (
    BURST_LEN_S,
    BURST_START_S,
    GAP_AT_S,
    RATE_HZ,
    SPEED_MPS,
    make_track_frame,
    write_track_csv,
)

CONFIG = TrackFeatureConfig()


@pytest.fixture(scope="module")
def loaded(tmp_path_factory: pytest.TempPathFactory) -> tuple[pd.DataFrame, object]:
    path = write_track_csv(tmp_path_factory.mktemp("track") / "v.csv", seconds=600.0)
    df, _, cmap = load_track_vibration(path)
    return df, cmap


@pytest.fixture(scope="module")
def features(loaded: tuple[pd.DataFrame, object]) -> pd.DataFrame:
    return track_window_features(prepare(loaded[0], CONFIG), CONFIG)


def test_feature_config_validation() -> None:
    with pytest.raises(ValueError, match="window_s"):
        TrackFeatureConfig(window_s=())
    with pytest.raises(ValueError, match="positive"):
        TrackFeatureConfig(stride_s=0)
    with pytest.raises(ValueError, match="min_coverage"):
        TrackFeatureConfig(min_coverage=0)
    with pytest.raises(ValueError, match="max_gap_s"):
        TrackFeatureConfig(max_gap_s=-1)
    with pytest.raises(ValueError, match="band"):
        TrackFeatureConfig(fft_bands_hz=((5.0, 30.0),))


def test_moments_match_reference_statistics() -> None:
    x = np.random.default_rng(3).normal(size=200) ** 3
    got = _moments(x, np.array([0, 50]), np.array([200, 120]))
    for i, (lo, hi) in enumerate(((0, 200), (50, 120))):
        seg = x[lo:hi]
        assert got["mean"][i] == pytest.approx(seg.mean())
        assert got["std"][i] == pytest.approx(seg.std())
        assert got["rms"][i] == pytest.approx(np.sqrt((seg**2).mean()))
        assert got["p2p"][i] == pytest.approx(seg.max() - seg.min())
        assert got["skew"][i] == pytest.approx(stats.skew(seg), rel=1e-6)
        assert got["kurtosis"][i] == pytest.approx(stats.kurtosis(seg), rel=1e-6)
        peak = max(seg.max() - seg.mean(), seg.mean() - seg.min())
        assert got["crest"][i] == pytest.approx(peak / seg.std())


def test_constant_window_gives_zero_shape_statistics() -> None:
    got = _moments(np.ones(10), np.array([0]), np.array([10]))
    assert got["std"][0] == 0 and got["skew"][0] == 0 and got["kurtosis"][0] == 0
    assert got["crest"][0] == 0


def test_prepare_drops_bad_rows_and_adds_segments(loaded: tuple[pd.DataFrame, object]) -> None:
    df = loaded[0].copy()
    df = pd.concat([df, df.iloc[[3]]]).sort_values("timestamp", kind="stable")
    df.loc[df.index[7], "acc_x"] = np.nan
    out = prepare(df, CONFIG)
    assert len(out) == len(loaded[0]) - 1
    assert out["timestamp"].is_unique
    assert out[SEGMENT_COL].nunique() == 2  # the synthetic 5 s gap splits the recording
    assert out[ACC_MAG].iloc[0] == pytest.approx(
        np.linalg.norm(out[["acc_x", "acc_y", "acc_z"]].iloc[0])
    )


def test_features_are_on_grid_inside_segments_and_columns_fixed(features: pd.DataFrame) -> None:
    assert list(features.columns[1:]) == feature_columns(
        ["acc_x", "acc_y", "acc_z", ACC_MAG, "gyro_x", "gyro_y", "gyro_z"], CONFIG
    )
    seconds = features.index.asi8 / 1e9
    assert np.allclose(seconds, np.round(seconds))  # 1 s stride grid
    rel = seconds - 1_700_000_000
    # No scoring window (5 s max) may straddle the gap at 300-305 s.
    assert not ((rel > GAP_AT_S) & (rel < GAP_AT_S + 5 + 5)).any()
    assert features.drop(columns=SEGMENT_COL).notna().all().all()


def test_band_energy_shares_sum_to_at_most_one(features: pd.DataFrame) -> None:
    bands = [c for c in features.columns if c.startswith("acc_z__band_") and c.endswith("__5s")]
    total = features[bands].sum(axis=1)
    assert (total <= 1 + 1e-9).all() and (total > 0.5).all()


def test_burst_shows_in_high_frequency_band(features: pd.DataFrame) -> None:
    rel = features.index.asi8 / 1e9 - 1_700_000_000
    in_burst = (rel >= BURST_START_S + 1) & (rel <= BURST_START_S + BURST_LEN_S)
    col = "acc_z__band_10_20hz__1s"
    assert features.loc[in_burst, col].min() > 0.8
    assert (
        features.loc[~in_burst, "acc_z__std__1s"].max()
        < features.loc[in_burst, "acc_z__std__1s"].min()
    )


def test_features_are_trailing_only(loaded: tuple[pd.DataFrame, object]) -> None:
    df = loaded[0]
    cut = df["timestamp"].iloc[0] + pd.Timedelta(seconds=200)
    full = track_window_features(prepare(df, CONFIG), CONFIG)
    early = track_window_features(prepare(df[df["timestamp"] <= cut], CONFIG), CONFIG)
    shared = early.index.intersection(full.index)
    pd.testing.assert_frame_equal(early.loc[shared], full.loc[shared])


def test_coverage_rule_drops_thin_windows(loaded: tuple[pd.DataFrame, object]) -> None:
    thin = loaded[0].iloc[::4]  # 10 Hz instead of 40 Hz
    assert track_window_features(prepare(thin, CONFIG), CONFIG).empty
    ok = track_window_features(prepare(thin, TrackFeatureConfig(min_coverage=0.2)), CONFIG)
    assert ok.empty  # the config passed to features decides, not prepare's
    kept = track_window_features(prepare(thin, CONFIG), TrackFeatureConfig(min_coverage=0.2))
    assert len(kept) > 0


def test_no_gyro_when_disabled(loaded: tuple[pd.DataFrame, object]) -> None:
    cfg = TrackFeatureConfig(include_gyro=False, window_s=(1.0,))
    out = track_window_features(prepare(loaded[0], cfg), cfg)
    assert not any(c.startswith("gyro") for c in out.columns)


def test_gps_alignment_confidence_and_chainage(loaded: tuple[pd.DataFrame, object]) -> None:
    df = loaded[0]
    cfg = GpsAlignConfig()
    fixes = gps_fixes(df, cfg)
    assert fixes["chainage_m"].is_monotonic_increasing
    t0 = df["timestamp"].iloc[0]
    times = pd.DatetimeIndex([t0 + pd.Timedelta(seconds=s) for s in (10.5, 100.0, 302.0, 1000.0)])
    out = align_gps(times, fixes, cfg)
    assert out["location_confidence"].tolist() == ["high", "high", "medium", "none"]
    assert out["chainage_m"].iloc[0] == pytest.approx(
        SPEED_MPS * 10.5, rel=5e-3
    )  # synthetic uses a flat-earth degree length
    assert math.isnan(out["lat"].iloc[3])
    sparse = fixes.iloc[::20].reset_index(drop=True)
    far = align_gps(pd.DatetimeIndex([t0 + pd.Timedelta(seconds=599.5)]), sparse, cfg)
    assert far["location_confidence"].iloc[0] == LocationConfidence.LOW.value


def test_gps_fixes_skip_jumps_and_handle_missing_columns(
    loaded: tuple[pd.DataFrame, object],
) -> None:
    df = loaded[0].copy()
    df.loc[df.index[4000], "lat"] = 45.0
    fixes = gps_fixes(df, GpsAlignConfig())
    assert fixes["lat"].max() < 41
    assert gps_fixes(df.drop(columns=["lat"]), GpsAlignConfig()).empty
    df["lat"] = np.nan
    assert gps_fixes(df, GpsAlignConfig()).empty
    out = align_gps(
        pd.DatetimeIndex(df["timestamp"].iloc[:3]),
        gps_fixes(df, GpsAlignConfig()),
        GpsAlignConfig(),
    )
    assert (out["location_confidence"] == "none").all()


def test_spearman_and_jaccard() -> None:
    a = np.arange(10.0)
    assert spearman(a, a**2) == pytest.approx(1.0)
    assert spearman(a, -a) == pytest.approx(-1.0)
    assert math.isnan(spearman(a, np.ones(10)))
    assert math.isnan(spearman(a[:1], a[:1]))
    with pytest.raises(ValueError, match="same length"):
        spearman(a, a[:3])
    assert top_fraction_jaccard(a, a, 0.2) == 1.0
    assert top_fraction_jaccard(a, -a, 0.2) == 0.0
    with pytest.raises(ValueError, match="fraction"):
        top_fraction_jaccard(a, a, 0)


def test_stability_metrics_on_features(features: pd.DataFrame) -> None:
    x = features[scoring_columns(features, ("mean", "rms"))]
    params = IsolationForestParams(50, 128, "auto")
    seeds = seed_stability(x, len(x) // 2, params, (1, 2, 3), 0.02)
    assert seeds["mean_spearman"] is not None and seeds["mean_spearman"] > 0.5
    assert seed_stability(x, 10, params, (1,), 0.02)["mean_spearman"] is None
    half = split_half(x, RobustZScore, 0.02)
    assert half["spearman"] is not None and half["spearman"] > 0.3
    assert split_half(x.iloc[:3], RobustZScore, 0.02)["spearman"] is None
    cross = cross_window_consistency(x, len(x) // 2, ("1s", "2s", "5s"))
    assert set(cross) == {"1s_vs_2s", "1s_vs_5s", "2s_vs_5s"}


def test_anomaly_density_concentration() -> None:
    scores = np.zeros(100)
    scores[40:45] = 5.0
    chain = np.arange(100) * 100.0
    out = anomaly_density(scores, 1.0, np.zeros(100), chain, 1000.0)
    assert out["flagged"] == 5 and out["concentration"] == 1.0
    assert out["concentration_baseline"] < 1.0 and out["concentration_p"] < 0.05
    assert out["top_bins"][0] == {"from_km": 4.0, "to_km": 5.0, "windows": 10, "flagged": 5}
    none = anomaly_density(scores, 10.0, np.zeros(100), np.full(100, np.nan), 1000.0)
    assert "top_bins" not in none and none["flagged"] == 0


def test_experiment_finds_burst_and_is_deterministic(loaded: tuple[pd.DataFrame, object]) -> None:
    df, cmap = loaded
    raw = {
        "dataset": {"path": "unused.csv"},
        "scoring": {
            "isolation_forest": {"n_estimators": 50, "max_samples": 128, "contamination": "auto"},
            "stability_seeds": [1, 2],
        },
    }
    config = TrackExperimentConfig.from_dict(raw)
    first = run_track_experiment(df, cmap, config)  # type: ignore[arg-type]
    second = run_track_experiment(df, cmap, config)  # type: ignore[arg-type]
    assert first.to_json() == second.to_json()
    metrics = json.loads(first.to_json())
    for model in ("E0_robust_z", "E1_isolation_forest"):
        top = metrics["models"][model]["top_windows"][0]
        rel = (pd.Timestamp(top["time"]).value / 1e9) - 1_700_000_000
        assert BURST_START_S < rel <= BURST_START_S + BURST_LEN_S + 5
        assert top["location_confidence"] == "high"
        assert top["chainage_km"] == pytest.approx(SPEED_MPS * rel / 1000, abs=0.1)
    assert metrics["fit_rows"] == metrics["feature_rows"] // 2
    assert sum(metrics["location_confidence"].values()) == metrics["feature_rows"]


def test_experiment_rejects_tiny_input(loaded: tuple[pd.DataFrame, object]) -> None:
    df, cmap = loaded
    config = TrackExperimentConfig.from_dict({"dataset": {"path": "x"}})
    with pytest.raises(ValueError, match="scoring windows"):
        run_track_experiment(df.iloc[: RATE_HZ * 8], cmap, config)  # type: ignore[arg-type]


def test_scoring_config_validation() -> None:
    for bad in (
        {"fit_fraction": 1.0},
        {"threshold_quantile": 0},
        {"top_fraction": 2},
        {"chainage_bin_m": 0},
    ):
        with pytest.raises(ValueError):
            TrackScoringConfig(**bad)  # type: ignore[arg-type]


def test_repo_config_loads() -> None:
    config = load_track_experiment_config(ROOT / "configs" / "exp003_track_vibration.yaml")
    assert config.features.sample_rate_hz == RATE_HZ
    assert config.features.window_s == (1.0, 2.0, 5.0)
    assert config.sha256 == "fcd58729a7c3bee7e970c3b5a29133d6be39f953fcbb98358f4ea5c187830abd"


def test_synthetic_frame_shape() -> None:
    frame = make_track_frame(seconds=10.0, burst=False)
    assert len(frame) == 10 * RATE_HZ


def test_track_window_features_on_empty_input(loaded: tuple[pd.DataFrame, object]) -> None:
    out = track_window_features(prepare(loaded[0].iloc[:5], CONFIG), CONFIG)
    assert out.empty and SEGMENT_COL in out.columns


def test_unused_path_is_fine(tmp_path: Path) -> None:
    assert not (tmp_path / "unused.csv").exists()
