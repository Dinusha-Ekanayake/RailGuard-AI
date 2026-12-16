"""Synthetic track-vibration recordings for tests (never presented as real data)."""

from pathlib import Path

import numpy as np
import pandas as pd

RATE_HZ = 40
BURST_START_S = 400.0
BURST_LEN_S = 3.0
GAP_AT_S = 300.0
GAP_LEN_S = 5.0
SPEED_MPS = 50.0
LAT0, LON0 = 40.4, -3.7


def make_track_frame(seconds: float = 600.0, seed: int = 0, burst: bool = True) -> pd.DataFrame:
    """40 Hz IMU with gravity on z, light noise, a gap, and an optional vibration burst.

    GPS updates at 1 Hz and moves east at a steady speed, so chainage is about
    ``SPEED_MPS * t`` metres.
    """
    rng = np.random.default_rng(seed)
    t = np.arange(0.0, seconds, 1.0 / RATE_HZ)
    t = t[(t < GAP_AT_S) | (t >= GAP_AT_S + GAP_LEN_S)]
    n = t.size
    acc = rng.normal(0.0, 0.05, size=(n, 3))
    acc[:, 2] += 9.81
    acc[:, 0] += 0.02 * np.sin(2 * np.pi * 1.0 * t)
    if burst:
        hit = (t >= BURST_START_S) & (t < BURST_START_S + BURST_LEN_S)
        acc[hit, 2] += 2.0 * np.sin(2 * np.pi * 15.0 * t[hit])
        acc[hit, 0] += rng.normal(0.0, 0.8, size=hit.sum())
    gyro = rng.normal(0.0, 0.01, size=(n, 3))
    gps_t = np.floor(t)
    metres = SPEED_MPS * gps_t
    lat = np.full(n, LAT0)
    lon = LON0 + metres / (111_320.0 * np.cos(np.radians(LAT0)))
    return pd.DataFrame(
        {
            "Timestamp (ms)": (1_700_000_000.0 + t) * 1000.0,
            "AccX": acc[:, 0],
            "Acc Y": acc[:, 1],
            "acc_z": acc[:, 2],
            "GyroX": gyro[:, 0],
            "GyroY": gyro[:, 1],
            "GyroZ": gyro[:, 2],
            "Latitude": lat,
            "Longitude": lon,
            "Temp": 21.0,
            "sensor_id": 7,
        }
    )


def write_track_csv(path: Path, **kwargs: float | int | bool) -> Path:
    make_track_frame(**kwargs).to_csv(path, index=False)  # type: ignore[arg-type]
    return path
