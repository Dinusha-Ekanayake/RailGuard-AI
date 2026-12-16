"""Loader for the Zenodo 17607068 train-track environmental dataset (``vibration_raw.csv``).

The published record does not document the CSV header, so columns are resolved by a
documented alias table (case, spaces and punctuation ignored) and can be overridden from
config. Loading never modifies the raw file.
"""

import re
from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from pathlib import Path
from typing import Literal, cast

import numpy as np
import pandas as pd

from railguard.data.errors import ChecksumMismatchError, SchemaValidationError
from railguard.data.metadata import DatasetMetadata, sha256_file
from railguard.logging_utils import log_rows

DATASET_NAME = "Zenodo 17607068 track environmental"
TIMESTAMP_COL = "timestamp"
ACC_COLUMNS: tuple[str, ...] = ("acc_x", "acc_y", "acc_z")
GYRO_COLUMNS: tuple[str, ...] = ("gyro_x", "gyro_y", "gyro_z")
MAG_COLUMNS: tuple[str, ...] = ("mag_x", "mag_y", "mag_z")
GPS_COLUMNS: tuple[str, ...] = ("lat", "lon")
ENV_COLUMNS: tuple[str, ...] = ("temperature", "humidity", "pressure", "lux")
REQUIRED: tuple[str, ...] = (TIMESTAMP_COL, *ACC_COLUMNS)

_AXES = ("x", "y", "z")


def _axis_aliases(prefixes: Iterable[str], axis: str) -> tuple[str, ...]:
    return tuple(f"{p}{axis}" for p in prefixes)


_ACC_PREFIXES = ("acc", "accel", "acceleration", "accelerometer", "a", "linacc", "imuacc")
_GYRO_PREFIXES = ("gyro", "gyroscope", "g", "angvel", "imugyro")
_MAG_PREFIXES = ("mag", "magnetometer", "m", "magnetic", "imumag")

# Canonical name -> normalised aliases (lower-case, letters and digits only).
ALIASES: dict[str, tuple[str, ...]] = {
    TIMESTAMP_COL: (
        "timestamp",
        "time",
        "datetime",
        "ts",
        "times",
        "timems",
        "epoch",
        "unixtime",
        "date",
    ),
    **{f"acc_{a}": _axis_aliases(_ACC_PREFIXES, a) for a in _AXES},
    **{f"gyro_{a}": _axis_aliases(_GYRO_PREFIXES, a) for a in _AXES},
    **{f"mag_{a}": _axis_aliases(_MAG_PREFIXES, a) for a in _AXES},
    "heading": ("heading", "yaw", "bearing", "course", "compass"),
    "lat": ("lat", "latitude", "gpslat", "gpslatitude"),
    "lon": ("lon", "lng", "long", "longitude", "gpslon", "gpslng", "gpslongitude"),
    "altitude": ("alt", "altitude", "gpsalt", "gpsaltitude", "elevation"),
    "gps_speed": ("speed", "gpsspeed", "velocity", "speedkmh", "speedms"),
    "temperature": ("temp", "temperature", "tempc", "temperaturec"),
    "humidity": ("hum", "humidity", "rh", "relativehumidity"),
    "pressure": ("pressure", "press", "baro", "barometer", "pressurehpa"),
    "lux": ("lux", "light", "illuminance", "ambientlight"),
}


# Unit suffixes that may follow a name, e.g. "Timestamp (ms)" or "AccX [m/s^2]".
UNIT_SUFFIXES: tuple[str, ...] = (
    "ms2",
    "mss",
    "ms",
    "s",
    "us",
    "ns",
    "utc",
    "g",
    "degs",
    "deg",
    "rads",
    "rad",
    "dps",
    "ut",
    "hpa",
    "pa",
    "c",
    "pct",
    "kmh",
    "m",
)


def normalise(name: str) -> str:
    return re.sub(r"[^a-z0-9]", "", name.lower())


@dataclass(frozen=True)
class ColumnMap:
    """Canonical column name -> source column name, plus unmapped source columns."""

    mapping: dict[str, str]
    unmapped: tuple[str, ...]


def resolve_columns(header: Iterable[str], overrides: Mapping[str, str] | None = None) -> ColumnMap:
    """Match source columns to canonical names. ``overrides`` (canonical -> source) wins.

    Raises :class:`SchemaValidationError` when a required column cannot be found or a source
    column would be used twice.
    """
    columns = list(header)
    overrides = dict(overrides or {})
    for canonical, source in overrides.items():
        if canonical not in ALIASES:
            raise SchemaValidationError(canonical, "unknown canonical column in override")
        if source not in columns:
            raise SchemaValidationError(source, "override refers to a missing source column")
    by_norm: dict[str, str] = {}
    for col in columns:
        by_norm.setdefault(normalise(col), col)
    mapping: dict[str, str] = dict(overrides)
    used = set(mapping.values())
    for canonical, aliases in ALIASES.items():
        if canonical in mapping:
            continue
        found = _match(aliases, by_norm, used)
        if found is not None:
            mapping[canonical] = found
            used.add(found)
    for required in REQUIRED:
        if required not in mapping:
            raise SchemaValidationError(required, "required column not found; add an override")
    unmapped = tuple(c for c in columns if c not in used)
    return ColumnMap(mapping=mapping, unmapped=unmapped)


def _match(aliases: tuple[str, ...], by_norm: dict[str, str], used: set[str]) -> str | None:
    """Exact alias match first, then an alias followed only by a unit suffix."""
    for alias in aliases:
        source = by_norm.get(alias)
        if source is not None and source not in used:
            return source
    for alias in aliases:
        for norm, source in by_norm.items():
            if source in used or not norm.startswith(alias):
                continue
            if norm[len(alias) :] in UNIT_SUFFIXES:
                return source
    return None


def parse_timestamps(raw: pd.Series) -> pd.Series:
    """Parse datetime strings or numeric times (epoch s, epoch ms, or relative seconds).

    Relative seconds (values below 1e9) are anchored at 1970-01-01 so that only differences
    matter; this is recorded in the quality report.
    """
    if pd.api.types.is_numeric_dtype(raw):
        values = raw.astype("float64")
        median = float(np.nanmedian(values.to_numpy())) if len(values) else 0.0
        unit: Literal["ms", "s"] = "ms" if median > 1e11 else "s"
        parsed = pd.to_datetime(values.to_numpy(), unit=unit, errors="coerce")
        return pd.Series(parsed, index=raw.index, name=raw.name)
    return cast(pd.Series, pd.to_datetime(raw, errors="coerce", format="mixed"))


def load_track_vibration(
    path: str | Path,
    expected_sha256: str | None = None,
    overrides: Mapping[str, str] | None = None,
) -> tuple[pd.DataFrame, DatasetMetadata, ColumnMap]:
    """Load the CSV, rename mapped columns to canonical names and sort by timestamp.

    Unmapped source columns are kept unchanged. Rows are sorted with a stable sort so the
    original order of duplicate timestamps is preserved; nothing is dropped here.
    """
    file_path = Path(path)
    actual = sha256_file(file_path)
    if expected_sha256 is not None and actual != expected_sha256.lower():
        raise ChecksumMismatchError(str(file_path), expected_sha256, actual)
    raw = pd.read_csv(file_path, low_memory=False)
    column_map = resolve_columns([str(c) for c in raw.columns], overrides)
    df = raw.rename(columns={v: k for k, v in column_map.mapping.items()})
    df[TIMESTAMP_COL] = parse_timestamps(df[TIMESTAMP_COL])
    for canonical in column_map.mapping:
        if canonical != TIMESTAMP_COL:
            df[canonical] = pd.to_numeric(df[canonical], errors="coerce")
    df = df.sort_values(TIMESTAMP_COL, kind="stable").reset_index(drop=True)
    log_rows("load_track_vibration", len(raw), len(df))
    metadata = DatasetMetadata(
        name=DATASET_NAME,
        path=str(file_path),
        sha256=actual,
        rows=len(df),
        columns=tuple(str(c) for c in df.columns),
        loaded_at=DatasetMetadata.now(),
    )
    return df, metadata, column_map
