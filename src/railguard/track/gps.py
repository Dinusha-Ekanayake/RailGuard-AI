"""Align scoring times with GPS fixes and label how far the position can be trusted
(REQ-003-04)."""

from dataclasses import dataclass
from enum import StrEnum

import numpy as np
import pandas as pd

from railguard.data.track_vibration import TIMESTAMP_COL
from railguard.track.geo import haversine_m, valid_fix_mask
from railguard.track.quality import DEFAULT_MAX_PLAUSIBLE_SPEED_MPS

_NS = 1e9


class LocationConfidence(StrEnum):
    HIGH = "high"  # interpolated between fixes, one of them within fix_age_high_s
    MEDIUM = "medium"  # interpolated between fixes at most interp_max_s apart
    LOW = "low"  # nearest fix within nearest_max_s, no interpolation possible
    NONE = "none"  # no usable fix nearby; position left empty


@dataclass(frozen=True)
class GpsAlignConfig:
    fix_age_high_s: float = 1.0
    interp_max_s: float = 10.0
    nearest_max_s: float = 30.0
    max_plausible_speed_mps: float = DEFAULT_MAX_PLAUSIBLE_SPEED_MPS


ALIGN_COLUMNS: tuple[str, ...] = ("lat", "lon", "chainage_m", "gps_age_s", "location_confidence")


def gps_fixes(df: pd.DataFrame, config: GpsAlignConfig) -> pd.DataFrame:
    """Distinct valid fixes (first sample of each new position) with cumulative chainage.

    A step implying more than ``max_plausible_speed_mps`` adds no distance and its fix is
    dropped, so a single bad fix cannot shift all later chainage.
    """
    empty = pd.DataFrame({"t": [], "lat": [], "lon": [], "chainage_m": []})
    if "lat" not in df.columns or "lon" not in df.columns:
        return empty
    lat = df["lat"].to_numpy(dtype="float64")
    lon = df["lon"].to_numpy(dtype="float64")
    valid = valid_fix_mask(lat, lon) & df[TIMESTAMP_COL].notna().to_numpy()
    if not valid.any():
        return empty
    t = df[TIMESTAMP_COL].to_numpy()[valid].astype("datetime64[ns]").astype("int64") / _NS
    lat, lon = lat[valid], lon[valid]
    keep_t: list[float] = [float(t[0])]
    keep_lat, keep_lon, chain = [float(lat[0])], [float(lon[0])], [0.0]
    for i in range(1, t.size):
        if lat[i] == keep_lat[-1] and lon[i] == keep_lon[-1]:
            continue
        d = float(
            haversine_m(
                np.array([keep_lat[-1]]),
                np.array([keep_lon[-1]]),
                np.array([lat[i]]),
                np.array([lon[i]]),
            )[0]
        )
        dt = float(t[i]) - keep_t[-1]
        if dt <= 0 or d / dt > config.max_plausible_speed_mps:
            continue
        keep_t.append(float(t[i]))
        keep_lat.append(float(lat[i]))
        keep_lon.append(float(lon[i]))
        chain.append(chain[-1] + d)
    return pd.DataFrame({"t": keep_t, "lat": keep_lat, "lon": keep_lon, "chainage_m": chain})


def align_gps(times: pd.DatetimeIndex, fixes: pd.DataFrame, config: GpsAlignConfig) -> pd.DataFrame:
    """Return one row per time with lat, lon, chainage, age of the nearest fix and confidence."""
    q = np.asarray(times.as_unit("ns").asi8, dtype="float64") / _NS
    n = q.size
    lat = np.full(n, np.nan)
    lon = np.full(n, np.nan)
    chain = np.full(n, np.nan)
    age = np.full(n, np.nan)
    label = np.full(n, LocationConfidence.NONE.value, dtype=object)
    if len(fixes) and n:
        ft = fixes["t"].to_numpy(dtype="float64")
        flat, flon, fch = (fixes[c].to_numpy(dtype="float64") for c in ("lat", "lon", "chainage_m"))
        prev = np.searchsorted(ft, q, side="right") - 1
        nxt = prev + 1
        has_prev = prev >= 0
        has_next = nxt < ft.size
        p, nx = np.clip(prev, 0, ft.size - 1), np.clip(nxt, 0, ft.size - 1)
        age_prev = np.where(has_prev, q - ft[p], np.inf)
        age_next = np.where(has_next, ft[nx] - q, np.inf)
        nearest_age = np.minimum(age_prev, age_next)
        span = np.where(has_prev & has_next, ft[nx] - ft[p], np.inf)
        interp = has_prev & has_next & (span <= config.interp_max_s)
        frac = np.where(interp & (span > 0), (q - ft[p]) / np.where(span > 0, span, 1.0), 0.0)
        near_is_prev = age_prev <= age_next
        near = np.where(near_is_prev, p, nx)
        nearest_ok = ~interp & (nearest_age <= config.nearest_max_s)
        for target, src in ((lat, flat), (lon, flon), (chain, fch)):
            target[interp] = src[p][interp] + frac[interp] * (src[nx][interp] - src[p][interp])
            target[nearest_ok] = src[near][nearest_ok]
        age[interp | nearest_ok] = nearest_age[interp | nearest_ok]
        label[interp] = LocationConfidence.MEDIUM.value
        label[interp & (nearest_age <= config.fix_age_high_s)] = LocationConfidence.HIGH.value
        label[nearest_ok] = LocationConfidence.LOW.value
    return pd.DataFrame(
        {
            "lat": lat,
            "lon": lon,
            "chainage_m": chain,
            "gps_age_s": age,
            "location_confidence": label,
        },
        index=times,
    )
