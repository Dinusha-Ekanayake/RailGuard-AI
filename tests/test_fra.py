"""FRA Form 54 loader, report-to-accident grain and descriptive analysis (spec 004)."""

import json
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from railguard.data.columns import normalise, resolve_aliases
from railguard.data.errors import ChecksumMismatchError, SchemaValidationError
from railguard.data.fra_form54 import (
    FIELDS,
    FieldRole,
    columns_for_role,
    load_form54,
    to_number,
)
from railguard.fra.accidents import build_accidents, full_year
from railguard.fra.analysis import cause_group, describe, results_markdown, to_json
from tests.fra_synthetic import write_form54


@pytest.fixture
def loaded(tmp_path: Path) -> tuple[pd.DataFrame, object]:
    df, _, cmap = load_form54(write_form54(tmp_path / "f54.csv"))
    return df, cmap


def test_resolve_aliases_generic() -> None:
    cmap = resolve_aliases(["A b", "c"], {"ab": ("ab",), "x": ("x",)}, required=("ab",))
    assert cmap.mapping == {"ab": "A b"} and cmap.unmapped == ("c",)
    assert normalise("Total Damage ($)") == "totaldamage"
    with pytest.raises(SchemaValidationError, match="required"):
        resolve_aliases(["c"], {"ab": ("ab",)}, required=("ab",))
    with pytest.raises(SchemaValidationError, match="unknown canonical"):
        resolve_aliases(["c"], {"ab": ("ab",)}, overrides={"zz": "c"})
    with pytest.raises(SchemaValidationError, match="missing source"):
        resolve_aliases(["c"], {"ab": ("ab",)}, overrides={"ab": "q"})


def test_field_roles_keep_post_event_out_of_context() -> None:
    post = set(columns_for_role(FieldRole.POST_EVENT))
    context = set(columns_for_role(FieldRole.CONTEXT))
    assert {"total_damage", "killed", "injured", "cause_code", "hazmat_released_cars"} <= post
    assert not post & context
    assert "weather" in context and "train_speed" not in context
    assert all(len(aliases) for _, aliases in FIELDS.values())


def test_to_number_strips_currency_and_blanks() -> None:
    out = to_number(pd.Series(["$1,200", " 30 ", "", None, "x"], dtype="string"))
    assert out.iloc[0] == 1200 and out.iloc[1] == 30
    assert out.iloc[2:].isna().all()
    assert to_number(pd.Series([1, 2])).dtype == "float64"


def test_load_maps_columns_and_parses_types(loaded: tuple[pd.DataFrame, object]) -> None:
    df, cmap = loaded
    assert len(df) == 12
    assert df["total_damage"].iloc[0] == 120_000
    assert df["date"].iloc[0] == pd.Timestamp("2020-01-05")
    assert df["date"].isna().sum() == 1
    assert df["railroad"].iloc[0] == "BNSF"
    assert "Narrative Ref" in cmap.unmapped  # type: ignore[attr-defined]
    assert np.isnan(df.loc[df["railroad"] == "CN", "lat"]).all()  # (0, 0) is not a place


def test_load_checksum(tmp_path: Path) -> None:
    path = write_form54(tmp_path / "f.csv")
    with pytest.raises(ChecksumMismatchError):
        load_form54(path, "0" * 64)


def test_full_year() -> None:
    assert full_year(20, 1999) == 2020
    assert full_year(98, 2000) == 1998
    assert full_year(2021, 0) == 2021
    assert full_year(float("nan"), 2005) == 2005


def test_build_accidents_grain(loaded: tuple[pd.DataFrame, object]) -> None:
    accidents, rep = build_accidents(loaded[0])
    assert rep.rows_in == 12
    assert rep.exact_duplicates == 1
    assert rep.repeated_report_keys == 1
    assert rep.missing_date == 1
    assert rep.reports_used == 9
    assert rep.accidents == 6  # BNSF+UP, CSX, AMTK, AA+BB+CC, KCS, CN
    assert rep.joint_accidents == 2 and rep.max_reports_per_accident == 3
    assert rep.linked_by_reference == 3 and rep.linked_by_place_time == 0

    joint = accidents[accidents["railroads"] == "BNSF;UP"].iloc[0]
    assert joint["total_damage"] == 170_000  # summed across railroads
    assert joint["injured"] == 1  # max, the same person is in both reports
    assert joint["cause_code"] == "T110"  # from the primary (highest-damage) report
    assert joint["accident_id"] == "BNSF-001-2020"

    chain = accidents[accidents["railroads"] == "AA;BB;CC"].iloc[0]
    assert chain["reports"] == 3 and chain["date"] == pd.Timestamp("2022-02-02")
    assert chain["total_damage"] == 30_000 and chain["accident_id"] == "BB-1-2022"

    csx = accidents[accidents["railroads"] == "CSX"].iloc[0]
    assert csx["total_damage"] == 200_000  # first report kept, not the repeat
    assert accidents["date"].is_monotonic_increasing


def test_place_time_matching_is_opt_in(loaded: tuple[pd.DataFrame, object]) -> None:
    accidents, rep = build_accidents(loaded[0], match_by_place_time=True)
    assert rep.accidents == 5 and rep.linked_by_place_time == 1
    merged = accidents[accidents["railroads"] == "CN;KCS"].iloc[0]
    assert merged["total_damage"] == 120_000 and merged["injured"] == 3


def test_build_accidents_without_link_or_damage_columns(
    loaded: tuple[pd.DataFrame, object],
) -> None:
    df = loaded[0].drop(
        columns=["other_railroad", "maintenance_railroad", "total_damage", "accident_year"]
    )
    accidents, rep = build_accidents(df)
    assert rep.linked_by_reference == 0 and rep.accidents == 9
    assert "total_damage" not in accidents.columns


def test_describe_and_markdown(loaded: tuple[pd.DataFrame, object]) -> None:
    accidents, rep = build_accidents(loaded[0])
    summary = describe(accidents, rep, loaded[1], top=2)  # type: ignore[arg-type]
    assert [r["year"] for r in summary["by_year"]] == [2020, 2021, 2022]
    assert summary["by_year"][0]["accidents"] == 2
    assert summary["by_year"][0]["killed"] == 1
    assert summary["by_type"][0] == {
        "value": "Derailment",
        "accidents": 2,
        "share": pytest.approx(1 / 3, rel=1e-4),
    }
    assert summary["by_state_top"][-1]["value"] == "Other"
    groups = {r["value"]: r["accidents"] for r in summary["by_cause_group"]}
    assert groups["Human factors"] == 2 and groups["Track, roadbed and structures"] == 2
    assert summary["damage_usd_nominal"]["total"] == 820_000
    assert summary["casualties"]["accidents_with_fatality"] == 2
    speeds = {r["range"]: r["accidents"] for r in summary["train_speed_mph"]}
    assert speeds["50-80"] == 1 and speeds["unknown"] == 0
    text = to_json(summary)
    assert json.loads(text)["grain"]["accidents"] == 6
    assert to_json(describe(accidents, rep, loaded[1])) == to_json(
        describe(accidents, rep, loaded[1])
    )  # type: ignore[arg-type]
    md = results_markdown(summary)
    assert "not risk rates" in md and "| 2020 | 2 |" in md


def test_describe_minimal_columns(loaded: tuple[pd.DataFrame, object]) -> None:
    df = loaded[0][["railroad", "accident_number", "date"]]
    accidents, rep = build_accidents(df)
    summary = describe(accidents, rep, loaded[1])  # type: ignore[arg-type]
    assert "by_type" not in summary and "casualties" not in summary
    assert "n/a" in results_markdown(summary)


def test_cause_group() -> None:
    assert cause_group("T110") == "Track, roadbed and structures"
    assert cause_group("e4") == "Mechanical and electrical"
    assert cause_group("") == "Unknown" and cause_group(None) == "Unknown"
    assert cause_group("Z1") == "Unknown"
