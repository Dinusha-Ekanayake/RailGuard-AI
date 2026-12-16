"""Trailing-window vibration features (REQ-003-03).

Each scoring time ``t`` lies on a fixed stride grid; a window of length ``w`` uses the rows
with timestamp in ``(t - w, t]`` from the same gap segment only, so no window reaches across
a gap or into the future. Statistics are vectorised with cumulative sums and ``reduceat``;
spectra assume the nominal sampling rate (documented in the spec), which is why windows
with too few rows are dropped by the coverage rule.
"""

import logging
from dataclasses import dataclass

import numpy as np
import pandas as pd

from railguard.data.track_vibration import ACC_COLUMNS, GYRO_COLUMNS, TIMESTAMP_COL
from railguard.logging_utils import log_rows
from railguard.preprocessing.segments import assign_segments

SEGMENT_COL = "segment_id"
TIME_STATS: tuple[str, ...] = ("mean", "std", "rms", "peak", "p2p", "skew", "kurtosis", "crest")
ACC_MAG = "acc_mag"
_EPS = 1e-12
_NS = 1e9

_logger = logging.getLogger("railguard")


@dataclass(frozen=True)
class TrackFeatureConfig:
    window_s: tuple[float, ...] = (1.0, 2.0, 5.0)
    sample_rate_hz: float = 40.0
    stride_s: float = 1.0
    min_coverage: float = 0.8
    max_gap_s: float = 1.0
    fft_bands_hz: tuple[tuple[float, float], ...] = (
        (0.5, 2.0),
        (2.0, 5.0),
        (5.0, 10.0),
        (10.0, 20.0),
    )
    include_gyro: bool = True

    def __post_init__(self) -> None:
        if not self.window_s or any(w <= 0 for w in self.window_s):
            raise ValueError("window_s must be non-empty and positive")
        if self.sample_rate_hz <= 0 or self.stride_s <= 0:
            raise ValueError("sample_rate_hz and stride_s must be positive")
        if not 0.0 < self.min_coverage <= 1.0:
            raise ValueError("min_coverage must be in (0, 1]")
        if self.max_gap_s < 0:
            raise ValueError("max_gap_s must not be negative")
        nyquist = self.sample_rate_hz / 2
        for lo, hi in self.fft_bands_hz:
            if not 0 <= lo < hi <= nyquist:
                raise ValueError(f"band ({lo}, {hi}) must satisfy 0 <= lo < hi <= {nyquist}")


def window_label(window_s: float) -> str:
    return f"{window_s:g}s"


def band_label(band: tuple[float, float]) -> str:
    return f"band_{band[0]:g}_{band[1]:g}hz"


def channels_for(df: pd.DataFrame, config: TrackFeatureConfig) -> list[str]:
    """Accelerometer axes, their vector magnitude, then gyro axes when present and enabled."""
    channels = [*ACC_COLUMNS, ACC_MAG]
    if config.include_gyro and all(c in df.columns for c in GYRO_COLUMNS):
        channels += list(GYRO_COLUMNS)
    return channels


def feature_columns(channels: list[str], config: TrackFeatureConfig) -> list[str]:
    names: list[str] = []
    for w in config.window_s:
        label = window_label(w)
        stats = [*TIME_STATS, *(band_label(b) for b in config.fft_bands_hz)]
        names += [f"{c}__{s}__{label}" for c in channels for s in stats]
    return names


def prepare(df: pd.DataFrame, config: TrackFeatureConfig) -> pd.DataFrame:
    """Drop unparseable and duplicate timestamps and rows with missing accelerometer values,
    add the vector magnitude and gap segments. Counts are logged; the input is not changed."""
    rows_in = len(df)
    out = df[df[TIMESTAMP_COL].notna()]
    out = out.drop_duplicates(subset=TIMESTAMP_COL, keep="first")
    out = out.dropna(subset=list(ACC_COLUMNS)).sort_values(TIMESTAMP_COL, kind="stable")
    out = out.reset_index(drop=True)
    acc = out[list(ACC_COLUMNS)].to_numpy(dtype="float64")
    out[ACC_MAG] = np.sqrt((acc**2).sum(axis=1))
    out[SEGMENT_COL] = assign_segments(out[TIMESTAMP_COL], config.max_gap_s)
    log_rows("track_prepare", rows_in, len(out))
    return out


def _grid(start_s: float, end_s: float, first_offset_s: float, stride_s: float) -> np.ndarray:
    first = np.ceil((start_s + first_offset_s) / stride_s) * stride_s
    if first > end_s:
        return np.empty(0)
    count = int(np.floor((end_s - first) / stride_s + 1e-9)) + 1
    return np.asarray(first + stride_s * np.arange(count), dtype="float64")


def _range_reduce(func: np.ufunc, x: np.ndarray, left: np.ndarray, right: np.ndarray) -> np.ndarray:
    """``func.reduce`` of ``x[left:right]`` for every pair (all ranges non-empty)."""
    padded = np.append(x, x[-1])
    idx = np.empty(2 * left.size, dtype=np.int64)
    idx[0::2], idx[1::2] = left, right
    return np.asarray(func.reduceat(padded, idx)[0::2], dtype="float64")


def _moments(x: np.ndarray, left: np.ndarray, right: np.ndarray) -> dict[str, np.ndarray]:
    n = (right - left).astype("float64")
    cs = [np.concatenate(([0.0], np.cumsum(x**k))) for k in (1, 2, 3, 4)]
    s1, s2, s3, s4 = (c[right] - c[left] for c in cs)
    mean = s1 / n
    ex2 = s2 / n
    m2 = np.maximum(ex2 - mean**2, 0.0)
    m3 = s3 / n - 3 * mean * ex2 + 2 * mean**3
    m4 = s4 / n - 4 * mean * s3 / n + 6 * mean**2 * ex2 - 3 * mean**4
    std = np.sqrt(m2)
    ok = m2 > _EPS
    skew = np.where(ok, m3 / np.where(ok, m2, 1.0) ** 1.5, 0.0)
    kurt = np.where(ok, m4 / np.where(ok, m2, 1.0) ** 2 - 3.0, 0.0)
    hi = _range_reduce(np.maximum, x, left, right)
    lo = _range_reduce(np.minimum, x, left, right)
    peak = np.maximum(hi - mean, mean - lo)
    return {
        "mean": mean,
        "std": std,
        "rms": np.sqrt(ex2),
        "peak": peak,
        "p2p": hi - lo,
        "skew": skew,
        "kurtosis": kurt,
        "crest": np.where(ok, peak / np.where(ok, std, 1.0), 0.0),
    }


def _band_fractions(
    x: np.ndarray, left: np.ndarray, right: np.ndarray, config: TrackFeatureConfig
) -> dict[str, np.ndarray]:
    """Share of non-DC spectral power in each band, windows grouped by length for speed."""
    out = {band_label(b): np.zeros(left.size) for b in config.fft_bands_hz}
    lengths = right - left
    for n in np.unique(lengths):
        rows = np.flatnonzero(lengths == n)
        if n < 2:
            continue
        block = x[left[rows, None] + np.arange(n)[None, :]]
        block = block - block.mean(axis=1, keepdims=True)
        power = np.abs(np.fft.rfft(block, axis=1)) ** 2
        freqs = np.fft.rfftfreq(int(n), d=1.0 / config.sample_rate_hz)
        total = power[:, 1:].sum(axis=1)
        safe = np.where(total > _EPS, total, 1.0)
        for band in config.fft_bands_hz:
            in_band = (freqs >= band[0]) & (freqs < band[1]) & (freqs > 0)
            if band[1] >= config.sample_rate_hz / 2:
                in_band |= np.isclose(freqs, band[1])
            share = power[:, in_band].sum(axis=1) / safe
            out[band_label(band)][rows] = np.where(total > _EPS, share, 0.0)
    return out


def _segment_features(
    seg: pd.DataFrame, channels: list[str], config: TrackFeatureConfig
) -> tuple[pd.DataFrame, np.ndarray]:
    t = seg[TIMESTAMP_COL].to_numpy().astype("datetime64[ns]").astype("int64") / _NS
    ends = _grid(float(t[0]), float(t[-1]), max(config.window_s), config.stride_s)
    if ends.size == 0:
        return pd.DataFrame(), np.zeros(0, dtype=bool)
    right = np.searchsorted(t, ends, side="right")
    columns: dict[str, np.ndarray] = {}
    enough = np.ones(ends.size, dtype=bool)
    for w in config.window_s:
        left = np.searchsorted(t, ends - w, side="right")
        count = right - left
        enough &= count >= config.min_coverage * w * config.sample_rate_hz - 1e-9
        usable = count > 0
        lft, rgt = np.where(usable, left, 0), np.where(usable, right, 1)
        label = window_label(w)
        for channel in channels:
            x = seg[channel].to_numpy(dtype="float64")
            stats = {**_moments(x, lft, rgt), **_band_fractions(x, lft, rgt, config)}
            for name, values in stats.items():
                columns[f"{channel}__{name}__{label}"] = values
    index = pd.DatetimeIndex(
        pd.to_datetime(np.round(ends * _NS).astype("int64")), name=TIMESTAMP_COL
    )
    frame = pd.DataFrame(columns, index=index)[feature_columns(channels, config)]
    frame.insert(0, SEGMENT_COL, int(seg[SEGMENT_COL].iloc[0]))
    return frame, enough


def track_window_features(prepared: pd.DataFrame, config: TrackFeatureConfig) -> pd.DataFrame:
    """One row per scoring time with enough coverage in every window size, indexed by time."""
    channels = channels_for(prepared, config)
    columns = [SEGMENT_COL, *feature_columns(channels, config)]
    parts: list[pd.DataFrame] = []
    scored = 0
    for _, seg in prepared.groupby(SEGMENT_COL, sort=True):
        frame, enough = _segment_features(seg, channels, config)
        scored += len(frame)
        if len(frame):
            parts.append(frame[enough])
    if not parts:
        log_rows("track_window_features", len(prepared), 0)
        return pd.DataFrame(columns=columns).rename_axis(TIMESTAMP_COL)
    result = pd.concat(parts)[columns]
    _logger.info(
        "track_window_features: dropped %d of %d scoring rows below min coverage %.2f",
        scored - len(result),
        scored,
        config.min_coverage,
    )
    log_rows("track_window_features", len(prepared), len(result))
    return result
