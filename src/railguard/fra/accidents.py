"""From Form 54 reports to unique accidents (REQ-004-02).

Each railroad involved in an accident files its own report. Reports are linked when one
names the other in its "Other Railroad" or "Maintenance Railroad" fields; linked reports
form one accident (connected components, so A-B and B-C make one accident A-B-C).
"""

import logging
from dataclasses import asdict, dataclass

import numpy as np
import pandas as pd

from railguard.logging_utils import log_rows

_logger = logging.getLogger("railguard")

SUM_FIELDS: tuple[str, ...] = ("total_damage", "equipment_damage", "track_damage")
MAX_FIELDS: tuple[str, ...] = (
    "killed",
    "injured",
    "hazmat_cars_damaged",
    "hazmat_released_cars",
    "persons_evacuated",
)
LINKS: tuple[tuple[str, str, str], ...] = (
    ("other_railroad", "other_accident_number", "other_accident_year"),
    ("maintenance_railroad", "maintenance_accident_number", "maintenance_accident_year"),
)
PLACE_TIME_KEY: tuple[str, ...] = ("date", "time", "state", "county", "accident_type")


@dataclass(frozen=True)
class DedupeReport:
    rows_in: int
    exact_duplicates: int
    repeated_report_keys: int
    missing_date: int
    reports_used: int
    accidents: int
    joint_accidents: int
    reports_in_joint_accidents: int
    max_reports_per_accident: int
    linked_by_reference: int
    linked_by_place_time: int

    def to_dict(self) -> dict[str, int]:
        return asdict(self)


def full_year(value: float, fallback: int) -> int:
    """Four-digit year from a 2- or 4-digit value; ``fallback`` when missing."""
    if value is None or not np.isfinite(value):
        return fallback
    year = int(value)
    if year < 100:
        return 2000 + year if year <= 50 else 1900 + year
    return year


class _UnionFind:
    def __init__(self, n: int) -> None:
        self.parent = list(range(n))

    def find(self, i: int) -> int:
        while self.parent[i] != i:
            self.parent[i] = self.parent[self.parent[i]]
            i = self.parent[i]
        return i

    def union(self, a: int, b: int) -> bool:
        ra, rb = self.find(a), self.find(b)
        if ra == rb:
            return False
        self.parent[max(ra, rb)] = min(ra, rb)
        return True


def report_keys(reports: pd.DataFrame) -> pd.Series:
    """``RAILROAD-NUMBER-YEAR`` per report, year from the accident year or the date."""
    own_year = reports["date"].dt.year.fillna(0).astype("int64")
    years = (
        [
            full_year(v, int(f))
            for v, f in zip(
                reports["accident_year"].to_numpy(dtype="float64"), own_year, strict=True
            )
        ]
        if "accident_year" in reports.columns
        else own_year.tolist()
    )
    return pd.Series(
        [
            f"{r}-{n}-{y}"
            for r, n, y in zip(reports["railroad"], reports["accident_number"], years, strict=True)
        ],
        index=reports.index,
    )


def build_accidents(
    reports: pd.DataFrame, match_by_place_time: bool = False
) -> tuple[pd.DataFrame, DedupeReport]:
    """Return one row per accident and counts of every row removed or merged.

    Damage is summed over an accident's reports (each railroad reports its own equipment and
    track damage). Casualties, hazmat and evacuation counts take the maximum, because the
    same people or cars can appear in more than one report. Descriptive fields come from
    the primary report: highest total damage, then railroad code.
    """
    rows_in = len(reports)
    df = reports.drop_duplicates()
    exact = rows_in - len(df)
    missing_date = int(df["date"].isna().sum())
    df = df[df["date"].notna()].copy()
    df["report_key"] = report_keys(df)
    before = len(df)
    df = df.drop_duplicates(subset="report_key", keep="first").reset_index(drop=True)
    repeated = before - len(df)

    position = {key: i for i, key in enumerate(df["report_key"])}
    uf = _UnionFind(len(df))
    own_year = df["date"].dt.year.astype("int64").to_numpy()
    by_reference = 0
    for rr_col, num_col, year_col in LINKS:
        if rr_col not in df.columns or num_col not in df.columns:
            continue
        years = (
            df[year_col].to_numpy(dtype="float64")
            if year_col in df.columns
            else np.full(len(df), np.nan)
        )
        for i, (rr, num) in enumerate(zip(df[rr_col], df[num_col], strict=True)):
            if pd.isna(rr) or pd.isna(num):
                continue
            target = position.get(f"{rr}-{num}-{full_year(years[i], int(own_year[i]))}")
            if target is not None and uf.union(i, target):
                by_reference += 1
    by_place = 0
    if match_by_place_time and all(c in df.columns for c in PLACE_TIME_KEY):
        complete = df[list(PLACE_TIME_KEY)].notna().all(axis=1)
        for _, group in df[complete].groupby(list(PLACE_TIME_KEY), sort=False):
            idx = group.index.to_list()
            if group["railroad"].nunique() < 2:
                continue
            for j in idx[1:]:
                if uf.union(idx[0], j):
                    by_place += 1
    df["_component"] = [uf.find(i) for i in range(len(df))]
    accidents = _aggregate(df)
    sizes = accidents["reports"]
    report = DedupeReport(
        rows_in=rows_in,
        exact_duplicates=exact,
        repeated_report_keys=repeated,
        missing_date=missing_date,
        reports_used=len(df),
        accidents=len(accidents),
        joint_accidents=int((sizes > 1).sum()),
        reports_in_joint_accidents=int(sizes[sizes > 1].sum()),
        max_reports_per_accident=int(sizes.max()) if len(sizes) else 0,
        linked_by_reference=by_reference,
        linked_by_place_time=by_place,
    )
    _logger.info("build_accidents: %s", report.to_dict())
    log_rows("build_accidents", rows_in, len(accidents))
    return accidents, report


def _aggregate(df: pd.DataFrame) -> pd.DataFrame:
    damage = (
        df["total_damage"] if "total_damage" in df.columns else pd.Series(np.nan, index=df.index)
    )
    ordered = df.assign(_damage=damage.fillna(-1.0)).sort_values(
        ["_component", "_damage", "railroad", "report_key"],
        ascending=[True, False, True, True],
        kind="stable",
    )
    groups = ordered.groupby("_component", sort=False)
    skip = {"_component", "_damage", "report_key", *SUM_FIELDS, *MAX_FIELDS}
    first_cols = [c for c in ordered.columns if c not in skip]
    out = groups[first_cols].first()  # first non-null in primary-report order
    out["date"] = groups["date"].min()
    for col in SUM_FIELDS:
        if col in ordered.columns:
            out[col] = groups[col].sum(min_count=1)
    for col in MAX_FIELDS:
        if col in ordered.columns:
            out[col] = groups[col].max()
    out["reports"] = groups.size()
    out["railroads"] = groups["railroad"].agg(lambda s: ";".join(sorted(set(s.dropna()))))
    out["accident_id"] = groups["report_key"].first()
    out["year"] = out["date"].dt.year.astype("int64")
    out = out.sort_values(["date", "accident_id"], kind="stable").reset_index(drop=True)
    lead = ["accident_id", "date", "year", "reports", "railroads"]
    return out[lead + [c for c in out.columns if c not in lead]]
