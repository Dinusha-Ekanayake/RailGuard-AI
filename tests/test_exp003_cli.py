"""CLI for experiment 003 on a synthetic CSV, plus the slow run on the real file."""

import json
from pathlib import Path

import pytest
import yaml

from railguard.data.track_vibration import load_track_vibration
from railguard.track.experiment import load_track_experiment_config, run_track_experiment
from scripts.run_exp003 import main
from tests.conftest import ROOT
from tests.track_synthetic import write_track_csv

REAL_TRACK = ROOT / "datasets" / "raw" / "vibration_raw.csv"


def _small_config(tmp_path: Path, data: Path) -> Path:
    raw = yaml.safe_load((ROOT / "configs" / "exp003_track_vibration.yaml").read_text())
    raw["dataset"]["path"] = str(data)
    raw["dataset"]["sha256"] = None
    raw["scoring"]["stability_seeds"] = [1, 2]
    raw["scoring"]["isolation_forest"]["n_estimators"] = 50
    raw["scoring"]["isolation_forest"]["max_samples"] = 64
    path = tmp_path / "cfg.yaml"
    path.write_text(yaml.safe_dump(raw))
    return path


def test_cli_writes_all_outputs(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    data = write_track_csv(tmp_path / "v.csv", seconds=300.0)
    out = tmp_path / "out"
    assert main(["--config", str(_small_config(tmp_path, data)), "--out", str(out)]) == 0
    for name in ("quality.json", "metrics.json", "results.md", "run_info.json", "scores.csv"):
        assert (out / name).exists(), name
    metrics = json.loads((out / "metrics.json").read_text())
    assert set(metrics["models"]) == {"E0_robust_z", "E1_isolation_forest"}
    text = (out / "results.md").read_text()
    assert "not inspected track defects" in text
    assert "EXP-003" in capsys.readouterr().out


def test_cli_reports_missing_dataset(tmp_path: Path) -> None:
    data = tmp_path / "missing.csv"
    assert main(["--config", str(_small_config(tmp_path, data)), "--out", str(tmp_path)]) == 2


@pytest.mark.slow
@pytest.mark.skipif(not REAL_TRACK.exists(), reason="raw data absent")
def test_exp003_on_real_track_csv() -> None:
    config = load_track_experiment_config(ROOT / "configs" / "exp003_track_vibration.yaml")
    df, _, cmap = load_track_vibration(REAL_TRACK, config.sha256, config.column_overrides)
    result = run_track_experiment(df, cmap, config)
    assert result.quality.rows > 100_000
    assert 30 <= result.quality.nominal_rate_hz <= 50
    assert result.feature_rows > 1000
    assert all(run.threshold > 0 for run in result.runs)
