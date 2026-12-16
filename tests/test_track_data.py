"""Loader, column mapping, timestamps and quality report for track vibration (spec 003)."""

from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from railguard.data.errors import ChecksumMismatchError, SchemaValidationError
from railguard.data.metadata import sha256_file
from railguard.data.track_vibration import (
    load_track_vibration,
    normalise,
    parse_timestamps,
    resolve_columns,
)
from railguard.track.geo import haversine_m, valid_fix_mask
from railguard.track.quality import gps_quality, track_quality_report
from tests.track_synthetic import GAP_LEN_S, RATE_HZ, SPEED_MPS, write_track_csv


@pytest.fixture
def csv(tmp_path: Path) -> Path:
    return write_track_csv(tmp_path / "vib.csv", seconds=120.0)


def test_normalise_strips_case_and_punctuation() -> None:
    assert normalise("Acc X (m/s²)") == "accxms"
    assert normalise("Timestamp (ms)") == "timestampms"


def test_resolve_columns_maps_aliases_and_reports_unmapped() -> None:
    cmap = resolve_columns(["Time", "AccX", "acc y", "ACC_Z", "Latitude", "lng", "extra"])
    assert cmap.mapping["timestamp"] == "Time"
    assert cmap.mapping["acc_x"] == "AccX"
    assert cmap.mapping["acc_y"] == "acc y"
    assert cmap.mapping["lon"] == "lng"
    assert cmap.unmapped == ("extra",)


def test_resolve_columns_override_wins_and_is_validated() -> None:
    cmap = resolve_columns(
        ["t", "ax", "ay", "az", "foo"],
        {"timestamp": "t", "acc_x": "ax", "acc_y": "ay", "acc_z": "az"},
    )
    assert cmap.mapping["timestamp"] == "t"
    with pytest.raises(SchemaValidationError, match="missing source"):
        resolve_columns(["t"], {"timestamp": "nope"})
    with pytest.raises(SchemaValidationError, match="unknown canonical"):
        resolve_columns(["t"], {"wheel": "t"})


def test_resolve_columns_requires_accelerometer() -> None:
    with pytest.raises(SchemaValidationError, match="acc_x"):
        resolve_columns(["timestamp", "lat", "lon"])


@pytest.mark.parametrize(
    ("raw", "first"),
    [
        (
            pd.Series([1_700_000_000_000.0, 1_700_000_000_025.0]),
            pd.Timestamp(1_700_000_000, unit="s"),
        ),
        (pd.Series([1_700_000_000.0, 1_700_000_000.025]), pd.Timestamp(1_700_000_000, unit="s")),
        (pd.Series([0.0, 0.025]), pd.Timestamp(0, unit="s")),
        (
            pd.Series(["2025-03-01 10:00:00", "2025-03-01 10:00:00.025"]),
            pd.Timestamp("2025-03-01 10:00"),
        ),
    ],
)
def test_parse_timestamps_detects_units(raw: pd.Series, first: pd.Timestamp) -> None:
    parsed = parse_timestamps(raw)
    assert parsed.iloc[0] == first
    assert (parsed.iloc[1] - parsed.iloc[0]).total_seconds() == pytest.approx(0.025, abs=1e-6)


def test_load_renames_sorts_and_keeps_unmapped(csv: Path) -> None:
    raw = pd.read_csv(csv)
    shuffled = raw.sample(frac=1.0, random_state=1)
    shuffled.to_csv(csv, index=False)
    df, meta, cmap = load_track_vibration(csv, sha256_file(csv))
    assert df["timestamp"].is_monotonic_increasing
    assert {"acc_x", "acc_y", "acc_z", "gyro_x", "lat", "lon", "temperature"} <= set(df.columns)
    assert "sensor_id" in df.columns and "sensor_id" in cmap.unmapped
    assert meta.rows == len(raw) and meta.sha256 == sha256_file(csv)


def test_load_rejects_bad_checksum(csv: Path) -> None:
    with pytest.raises(ChecksumMismatchError):
        load_track_vibration(csv, "0" * 64)


def test_geo_helpers() -> None:
    d = haversine_m(np.array([0.0]), np.array([0.0]), np.array([0.0]), np.array([1.0]))
    assert d[0] == pytest.approx(111_195, rel=1e-3)
    mask = valid_fix_mask(np.array([40.0, 0.0, np.nan, 95.0]), np.array([-3.0, 0.0, 1.0, 1.0]))
    assert mask.tolist() == [True, False, False, False]


def test_quality_report_counts_gap_rate_and_gps(csv: Path) -> None:
    df, _, cmap = load_track_vibration(csv)
    report = track_quality_report(df, cmap, gap_threshold_s=1.0)
    assert report.nominal_rate_hz == pytest.approx(RATE_HZ, rel=1e-3)
    assert report.gap_count == 0  # 120 s recording ends before the synthetic gap
    assert report.gps.present and report.gps.valid_fraction == 1.0
    assert report.gps.implausible_jumps == 0
    assert report.gps.path_length_km == pytest.approx(SPEED_MPS * 119 / 1000, rel=1e-2)
    assert not report.saturation["acc_x"]["flagged"]
    assert report.to_json() == track_quality_report(df, cmap, 1.0).to_json()


def test_quality_report_flags_gaps_duplicates_saturation_and_jumps(tmp_path: Path) -> None:
    path = write_track_csv(tmp_path / "v.csv", seconds=400.0)
    df, _, cmap = load_track_vibration(path)
    df = (
        pd.concat([df, df.iloc[[10]]])
        .sort_values("timestamp", kind="stable")
        .reset_index(drop=True)
    )
    df.loc[df.index[:200], "acc_y"] = df["acc_y"].max()
    df.loc[df.index[5000], "lat"] = 41.5  # one fix about 120 km away
    report = track_quality_report(df, cmap)
    assert report.gap_count == 1 and report.total_gap_s == pytest.approx(
        GAP_LEN_S + 1 / RATE_HZ, abs=0.01
    )
    assert report.duplicate_timestamps == 1
    assert report.saturation["acc_y"]["flagged"]
    assert report.gps.implausible_jumps >= 1
    assert '"flagged": true' in report.to_json()


def test_gps_quality_without_columns_or_valid_fixes() -> None:
    ts = pd.to_datetime([0, 1], unit="s")
    assert not gps_quality(pd.DataFrame({"timestamp": ts})).present
    empty = gps_quality(pd.DataFrame({"timestamp": ts, "lat": [0.0, 0.0], "lon": [0.0, 0.0]}))
    assert empty.present and empty.valid_fraction == 0.0
