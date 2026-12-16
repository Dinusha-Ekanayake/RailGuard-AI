"""Loader for FRA Rail Equipment Accident/Incident Data (Form 54, data.transportation.gov
view 85tf-25kj).

Form 54 has one row per *report*. When several railroads are involved, each files its own
report, linked through the "Other Railroad" and "Maintenance Railroad" fields. The loader
keeps reports as they are; :mod:`railguard.fra.accidents` turns them into accidents.
"""

from collections.abc import Mapping
from enum import StrEnum
from pathlib import Path

import numpy as np
import pandas as pd

from railguard.data.columns import ColumnMap, resolve_aliases
from railguard.data.errors import ChecksumMismatchError
from railguard.data.metadata import DatasetMetadata, sha256_file
from railguard.logging_utils import log_rows

DATASET_NAME = "FRA Form 54 (85tf-25kj)"


class FieldRole(StrEnum):
    """When a field becomes known, relative to the accident (master doc §7.4, R04)."""

    IDENTIFIER = "identifier"
    CONTEXT = "context"  # known before the event: conditions, track, train make-up
    AT_EVENT = "at_event"  # describes the event itself: when, where, what kind, speed
    POST_EVENT = "post_event"  # only known afterwards: damage, casualties, cause, releases


# canonical: (role, aliases after normalisation)
FIELDS: dict[str, tuple[FieldRole, tuple[str, ...]]] = {
    "railroad": (FieldRole.IDENTIFIER, ("reportingrailroadcode", "railroad", "railroadcode")),
    "railroad_name": (FieldRole.IDENTIFIER, ("reportingrailroadname", "railroadname")),
    "accident_number": (FieldRole.IDENTIFIER, ("accidentnumber", "incdtno", "accidentno")),
    "accident_year": (FieldRole.IDENTIFIER, ("accidentyear", "year4")),
    "other_railroad": (FieldRole.IDENTIFIER, ("otherrailroadcode", "othrr", "otherrailroad")),
    "other_accident_number": (FieldRole.IDENTIFIER, ("otheraccidentnumber", "othincdt")),
    "other_accident_year": (FieldRole.IDENTIFIER, ("otheraccidentyear",)),
    "maintenance_railroad": (FieldRole.IDENTIFIER, ("maintenancerailroadcode", "mainrr")),
    "maintenance_accident_number": (
        FieldRole.IDENTIFIER,
        ("maintenanceaccidentnumber", "mainincdt"),
    ),
    "maintenance_accident_year": (FieldRole.IDENTIFIER, ("maintenanceaccidentyear",)),
    "date": (FieldRole.AT_EVENT, ("date", "accidentdate", "incidentdate", "eventdate")),
    "time": (FieldRole.AT_EVENT, ("time", "accidenttime")),
    "accident_type": (FieldRole.AT_EVENT, ("accidenttype", "typeofaccident")),
    "accident_type_code": (FieldRole.AT_EVENT, ("accidenttypecode", "type")),
    "state": (FieldRole.AT_EVENT, ("statename", "state")),
    "state_abbreviation": (FieldRole.AT_EVENT, ("stateabbreviation", "stateabbr")),
    "county": (FieldRole.AT_EVENT, ("countyname", "county")),
    "lat": (FieldRole.AT_EVENT, ("latitude", "lat")),
    "lon": (FieldRole.AT_EVENT, ("longitude", "lon", "long")),
    "train_speed": (FieldRole.AT_EVENT, ("trainspeed", "speed", "trnspd")),
    "temperature": (FieldRole.CONTEXT, ("temperature", "temp")),
    "visibility": (FieldRole.CONTEXT, ("visibility",)),
    "weather": (FieldRole.CONTEXT, ("weathercondition", "weather")),
    "track_type": (FieldRole.CONTEXT, ("tracktype",)),
    "track_class": (FieldRole.CONTEXT, ("trackclass", "trkclas")),
    "track_density": (FieldRole.CONTEXT, ("trackdensity", "trkdnsty")),
    "train_direction": (FieldRole.CONTEXT, ("traindirection",)),
    "equipment_type": (FieldRole.CONTEXT, ("equipmenttype",)),
    "max_speed": (FieldRole.CONTEXT, ("maximumspeed", "maxspeed", "tymaxspd")),
    "gross_tonnage": (FieldRole.CONTEXT, ("grosstonnage", "tons")),
    "signalization": (FieldRole.CONTEXT, ("signalization",)),
    "method_of_operation": (FieldRole.CONTEXT, ("methodofoperation",)),
    "remote_control": (FieldRole.CONTEXT, ("remotecontrollocomotive",)),
    "hazmat_cars": (FieldRole.CONTEXT, ("hazmatcars",)),
    "total_damage": (
        FieldRole.POST_EVENT,
        (
            "totaldamagecost",
            "totalreportabledamage",
            "totaldamage",
            "reportabledamage",
            "accdmg",
            "totaldamages",
        ),
    ),
    "equipment_damage": (
        FieldRole.POST_EVENT,
        ("equipmentdamagecost", "equipmentdamage", "eqpdmg"),
    ),
    "track_damage": (FieldRole.POST_EVENT, ("trackdamagecost", "trackdamage", "trkdmg")),
    "killed": (
        FieldRole.POST_EVENT,
        ("totalpersonskilled", "totalkilled", "personskilled", "totkld", "killed"),
    ),
    "injured": (
        FieldRole.POST_EVENT,
        ("totalpersonsinjured", "totalinjured", "personsinjured", "totinj", "injured"),
    ),
    "cause_code": (
        FieldRole.POST_EVENT,
        ("primaryaccidentcausecode", "primarycausecode", "causecode", "cause"),
    ),
    "cause": (FieldRole.POST_EVENT, ("primaryaccidentcause", "primarycause", "accidentcause")),
    "hazmat_cars_damaged": (FieldRole.POST_EVENT, ("hazmatcarsdamaged",)),
    "hazmat_released_cars": (FieldRole.POST_EVENT, ("hazmatreleasedcars", "hazmatreleased")),
    "persons_evacuated": (FieldRole.POST_EVENT, ("personsevacuated", "evacuated")),
}
ALIASES: dict[str, tuple[str, ...]] = {k: v[1] for k, v in FIELDS.items()}
REQUIRED: tuple[str, ...] = ("railroad", "accident_number", "date")
NUMERIC: tuple[str, ...] = (
    "lat",
    "lon",
    "train_speed",
    "temperature",
    "max_speed",
    "gross_tonnage",
    "hazmat_cars",
    "total_damage",
    "equipment_damage",
    "track_damage",
    "killed",
    "injured",
    "hazmat_cars_damaged",
    "hazmat_released_cars",
    "persons_evacuated",
)
TEXT_IDS: tuple[str, ...] = (
    "railroad",
    "accident_number",
    "other_railroad",
    "other_accident_number",
    "maintenance_railroad",
    "maintenance_accident_number",
)


def columns_for_role(role: FieldRole) -> tuple[str, ...]:
    return tuple(name for name, (r, _) in FIELDS.items() if r is role)


def to_number(series: pd.Series) -> pd.Series:
    """Numbers that may carry ``$``, thousands separators or spaces; blanks become NaN."""
    if pd.api.types.is_numeric_dtype(series):
        return series.astype("float64")
    cleaned = series.astype("string").str.replace(r"[$,\s]", "", regex=True)
    cleaned = cleaned.mask(cleaned == "")
    return pd.Series(pd.to_numeric(cleaned, errors="coerce"), index=series.index).astype("float64")


def _clean_id(series: pd.Series) -> pd.Series:
    text = series.astype("string").str.strip().str.upper()
    return text.replace({"": pd.NA, "NAN": pd.NA})


def load_form54(
    path: str | Path,
    expected_sha256: str | None = None,
    overrides: Mapping[str, str] | None = None,
) -> tuple[pd.DataFrame, DatasetMetadata, ColumnMap]:
    """Load the CSV (all columns as text first), rename mapped columns, parse types.

    Mapped columns get canonical names; unmapped ones are kept unchanged. No row is
    dropped here.
    """
    file_path = Path(path)
    actual = sha256_file(file_path)
    if expected_sha256 is not None and actual != expected_sha256.lower():
        raise ChecksumMismatchError(str(file_path), expected_sha256, actual)
    raw = pd.read_csv(file_path, dtype="string", keep_default_na=False, na_values=[""])
    cmap = resolve_aliases([str(c) for c in raw.columns], ALIASES, REQUIRED, overrides)
    df = raw.rename(columns={v: k for k, v in cmap.mapping.items()})
    df["date"] = pd.to_datetime(df["date"], errors="coerce", format="mixed")
    for col in NUMERIC:
        if col in df.columns:
            df[col] = to_number(df[col])
    for col in TEXT_IDS:
        if col in df.columns:
            df[col] = _clean_id(df[col])
    for col in ("accident_year", "other_accident_year", "maintenance_accident_year"):
        if col in df.columns:
            df[col] = to_number(df[col])
    if {"lat", "lon"} <= set(df.columns):
        bad = (
            (df["lat"].abs() > 90) | (df["lon"].abs() > 180) | ((df["lat"] == 0) & (df["lon"] == 0))
        )
        df.loc[bad, ["lat", "lon"]] = np.nan
    log_rows("load_form54", len(raw), len(df))
    metadata = DatasetMetadata(
        name=DATASET_NAME,
        path=str(file_path),
        sha256=actual,
        rows=len(df),
        columns=tuple(str(c) for c in df.columns),
        loaded_at=DatasetMetadata.now(),
    )
    return df, metadata, cmap
