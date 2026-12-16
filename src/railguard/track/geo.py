"""Small geodesy helpers for GPS checks and chainage."""

import numpy as np

EARTH_RADIUS_M = 6_371_008.8


def haversine_m(
    lat1: np.ndarray, lon1: np.ndarray, lat2: np.ndarray, lon2: np.ndarray
) -> np.ndarray:
    """Great-circle distance in metres between paired points given in degrees."""
    p1, p2 = np.radians(lat1), np.radians(lat2)
    dphi = p2 - p1
    dlmb = np.radians(lon2) - np.radians(lon1)
    a = np.sin(dphi / 2) ** 2 + np.cos(p1) * np.cos(p2) * np.sin(dlmb / 2) ** 2
    return np.asarray(
        2 * EARTH_RADIUS_M * np.arcsin(np.sqrt(np.clip(a, 0.0, 1.0))), dtype="float64"
    )


def valid_fix_mask(lat: np.ndarray, lon: np.ndarray) -> np.ndarray:
    """A fix is valid when both values are finite, in range and not the (0, 0) null island."""
    finite = np.isfinite(lat) & np.isfinite(lon)
    with np.errstate(invalid="ignore"):
        in_range = (np.abs(lat) <= 90) & (np.abs(lon) <= 180)
        not_null = ~((lat == 0) & (lon == 0))
    return np.asarray(finite & in_range & not_null, dtype=bool)
