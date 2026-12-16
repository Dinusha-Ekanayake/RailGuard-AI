"""Deterministic quality report for the track vibration recording (REQ-003-02)."""

import json
import math
from dataclasses import asdict, dataclass, field
from typing import Any

import numpy as np
import pandas as pd

from railguard.data.track_vibration import (
    ACC_COLUMNS,
    GYRO_COLUMNS,
    MAG_COLUMNS,
    TIMESTAMP_COL,
    ColumnMap,
)
from railguard.track.geo import haversine_m, valid_fix_mask

DEFAULT_GAP_THRESHOLD_S = 1.0
DEFAULT_MAX_PLAUSIBLE_SPEED_MPS = 120.0  # above any Madrid-Barcelona line speed (~83 m/s)
SATURATION_FLAG_FRACTION = 0.001
_MAX_LISTED = 50


def _clean(value: Any) -> Any:
    if isinstance(value, float) and (math.isnan(value) or math.isinf(value)):
        return None
    if isinstance(value, dict):
        return {k: _clean(v) for k, v in value.items()}
    if isinstance(value, list):
        return [_clean(v) for v in value]
    return value


@dataclass(frozen=True)
class GpsQuality:
    present: bool
    valid_fraction: float = 0.0
    bbox: dict[str, float] = field(default_factory=dict)
    path_length_km: float = 0.0
    distinct_fixes: int = 0
    implausible_jumps: int = 0
    max_implied_speed_mps: float = 0.0
    jumps: list[dict[str, Any]] = field(default_factory=list)


@dataclass(frozen=True)
class TrackQualityReport:
    rows: int
    mapped_columns: dict[str, str]
    unmapped_columns: list[str]
    timestamp_parse_rate: float
    duplicate_timestamps: int
    nominal_rate_hz: float
    interval_seconds: dict[str, float]
    gap_threshold_s: float
    gap_count: int
    total_gap_s: float
    gaps: list[dict[str, Any]]
    duration_s: float
    nulls: dict[str, int]
    value_ranges: dict[str, dict[str, float]]
    saturation: dict[str, dict[str, float | bool]]
    gps: GpsQuality

    def to_json(self) -> str:
        return json.dumps(_clean(asdict(self)), indent=2, sort_keys=True, allow_nan=False)


def _saturation(series: pd.Series) -> dict[str, float | bool]:
    """Share of samples sitting exactly on the recorded min or max (clipping indicator)."""
    values = series.dropna().to_numpy(dtype="float64")
    if values.size == 0:
        return {"at_min": 0.0, "at_max": 0.0, "flagged": False}
    at_min = float(np.mean(values == values.min()))
    at_max = float(np.mean(values == values.max()))
    flagged = values.min() != values.max() and max(at_min, at_max) > SATURATION_FLAG_FRACTION
    return {"at_min": round(at_min, 6), "at_max": round(at_max, 6), "flagged": bool(flagged)}


def gps_quality(
    df: pd.DataFrame, max_plausible_speed_mps: float = DEFAULT_MAX_PLAUSIBLE_SPEED_MPS
) -> GpsQuality:
    """Validity, bounding box, path length and implausible jumps between consecutive fixes.

    Repeated identical fixes (a GPS updating slower than the IMU) are collapsed first so the
    implied speed is measured between distinct positions.
    """
    if "lat" not in df.columns or "lon" not in df.columns:
        return GpsQuality(present=False)
    lat = df["lat"].to_numpy(dtype="float64")
    lon = df["lon"].to_numpy(dtype="float64")
    valid = valid_fix_mask(lat, lon)
    if not valid.any():
        return GpsQuality(present=True)
    fixes = pd.DataFrame(
        {"t": df[TIMESTAMP_COL][valid].to_numpy(), "lat": lat[valid], "lon": lon[valid]}
    )
    changed = (fixes["lat"].diff() != 0) | (fixes["lon"].diff() != 0)
    fixes = fixes[changed].reset_index(drop=True)
    dist = haversine_m(
        fixes["lat"].to_numpy()[:-1],
        fixes["lon"].to_numpy()[:-1],
        fixes["lat"].to_numpy()[1:],
        fixes["lon"].to_numpy()[1:],
    )
    dt = np.diff(fixes["t"].to_numpy()).astype("timedelta64[ns]").astype("float64") / 1e9
    with np.errstate(divide="ignore", invalid="ignore"):
        speed = np.where(dt > 0, dist / dt, np.inf)
    bad = np.flatnonzero(speed > max_plausible_speed_mps)
    jumps = [
        {
            "at": str(fixes["t"].iloc[i + 1]),
            "distance_m": round(float(dist[i]), 1),
            "seconds": round(float(dt[i]), 3),
        }
        for i in bad[:_MAX_LISTED]
    ]
    finite_speed = speed[np.isfinite(speed)]
    return GpsQuality(
        present=True,
        valid_fraction=round(float(valid.mean()), 6),
        bbox={
            "lat_min": float(fixes["lat"].min()),
            "lat_max": float(fixes["lat"].max()),
            "lon_min": float(fixes["lon"].min()),
            "lon_max": float(fixes["lon"].max()),
        },
        path_length_km=round(float(dist[speed <= max_plausible_speed_mps].sum()) / 1000.0, 3),
        distinct_fixes=len(fixes),
        implausible_jumps=int(bad.size),
        max_implied_speed_mps=round(float(finite_speed.max()), 3) if finite_speed.size else 0.0,
        jumps=jumps,
    )


def track_quality_report(
    df: pd.DataFrame,
    column_map: ColumnMap,
    gap_threshold_s: float = DEFAULT_GAP_THRESHOLD_S,
    max_plausible_speed_mps: float = DEFAULT_MAX_PLAUSIBLE_SPEED_MPS,
) -> TrackQualityReport:
    """Build the report on the loaded (sorted, canonical-named) frame. Nothing is modified."""
    ts = df[TIMESTAMP_COL]
    parsed = ts.dropna()
    deltas = parsed.diff().dt.total_seconds().dropna()
    positive = deltas[deltas > 0]
    gap_mask = deltas > gap_threshold_s
    previous = parsed.shift(1)
    gaps = [
        {"start": str(previous.loc[i]), "end": str(parsed.loc[i]), "seconds": float(s)}
        for i, s in deltas[gap_mask].items()
    ][:_MAX_LISTED]
    sensors = [c for c in (*ACC_COLUMNS, *GYRO_COLUMNS, *MAG_COLUMNS) if c in df.columns]
    numeric = df.drop(columns=[TIMESTAMP_COL]).select_dtypes("number")
    median_dt = float(positive.median()) if len(positive) else math.nan
    return TrackQualityReport(
        rows=len(df),
        mapped_columns=dict(sorted(column_map.mapping.items())),
        unmapped_columns=list(column_map.unmapped),
        timestamp_parse_rate=float(ts.notna().mean()) if len(df) else 1.0,
        duplicate_timestamps=int(parsed.duplicated().sum()),
        nominal_rate_hz=round(1.0 / median_dt, 3) if median_dt and median_dt > 0 else 0.0,
        interval_seconds={
            f"p{int(q * 100)}": float(deltas.quantile(q)) if len(deltas) else math.nan
            for q in (0.01, 0.5, 0.99)
        },
        gap_threshold_s=gap_threshold_s,
        gap_count=int(gap_mask.sum()),
        total_gap_s=round(float(deltas[gap_mask].sum()), 3),
        gaps=gaps,
        duration_s=(
            float((parsed.iloc[-1] - parsed.iloc[0]).total_seconds()) if len(parsed) > 1 else 0.0
        ),
        nulls={str(c): int(n) for c, n in df.isna().sum().items()},
        value_ranges={
            str(c): {"min": float(numeric[c].min()), "max": float(numeric[c].max())}
            for c in numeric.columns
        },
        saturation={c: _saturation(df[c]) for c in sensors},
        gps=gps_quality(df, max_plausible_speed_mps),
    )
