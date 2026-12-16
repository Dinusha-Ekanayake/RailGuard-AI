"""CLI for the FRA analysis on a synthetic extract, plus the slow run on the real file."""

import json
from pathlib import Path

import pandas as pd
import pytest
import yaml

from railguard.data.fra_form54 import load_form54
from railguard.fra.accidents import build_accidents
from scripts.run_fra_analysis import main
from tests.conftest import ROOT
from tests.fra_synthetic import write_form54

REAL_FRA = (
    ROOT / "datasets" / "raw" / "Rail_Equipment_Accident_Incident_Data_(Form_54)_20261101.csv"
)


def test_cli_writes_summary_and_extract(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    data = write_form54(tmp_path / "f54.csv")
    raw = yaml.safe_load((ROOT / "configs" / "fra_form54.yaml").read_text())
    raw["grain"]["match_by_place_time"] = True
    cfg = tmp_path / "cfg.yaml"
    cfg.write_text(yaml.safe_dump(raw))
    out, extract = tmp_path / "out", tmp_path / "proc" / "acc.parquet"
    code = main(
        ["--config", str(cfg), "--data", str(data), "--no-checksum", "--out", str(out),
         "--extract", str(extract)]
    )  # fmt: skip
    assert code == 0
    summary = json.loads((out / "summary.json").read_text())
    assert summary["grain"]["accidents"] == 5
    assert len(pd.read_parquet(extract)) == 5
    assert "accident summary" in capsys.readouterr().out


def test_cli_missing_dataset(tmp_path: Path) -> None:
    assert main(["--data", str(tmp_path / "none.csv")]) == 2


@pytest.mark.slow
@pytest.mark.skipif(not REAL_FRA.exists(), reason="raw data absent")
def test_fra_on_real_file() -> None:
    raw = yaml.safe_load((ROOT / "configs" / "fra_form54.yaml").read_text())
    reports, _, _ = load_form54(REAL_FRA, raw["dataset"]["sha256"])
    assert len(reports) > 200_000
    accidents, rep = build_accidents(reports)
    assert rep.accidents < rep.rows_in
    assert accidents["year"].min() <= 1980
