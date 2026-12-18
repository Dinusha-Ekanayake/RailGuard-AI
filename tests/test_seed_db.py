"""Seeder in real mode, fed by the real pipelines run on synthetic inputs (spec 006)."""

import json
from pathlib import Path

import pandas as pd
import pytest
import yaml

from railguard.api.services import ingest
from railguard.data.metadata import sha256_file
from scripts import run_exp002, run_exp003, run_fra_analysis, seed_db
from tests.api_helpers import api_client
from tests.conftest import ROOT
from tests.fra_synthetic import write_form54
from tests.test_exp003_cli import _small_config
from tests.test_run_exp002 import _inputs
from tests.track_synthetic import write_track_csv


@pytest.fixture(scope="module")
def outputs(tmp_path_factory: pytest.TempPathFactory) -> dict[str, Path]:
    tmp = tmp_path_factory.mktemp("seed")
    args = _inputs(tmp)
    exp002 = tmp / "exp002"
    run_exp002.main([*args, "--out", str(exp002)])
    track = write_track_csv(tmp / "v.csv", seconds=300.0)
    exp003 = tmp / "exp003"
    assert run_exp003.main(["--config", str(_small_config(tmp, track)), "--out", str(exp003)]) == 0
    raw = yaml.safe_load((ROOT / "configs" / "fra_form54.yaml").read_text())
    cfg = tmp / "fra.yaml"
    cfg.write_text(yaml.safe_dump(raw))
    extract = tmp / "fra.parquet"
    code = run_fra_analysis.main(
        ["--config", str(cfg), "--data", str(write_form54(tmp / "f54.csv")), "--no-checksum",
         "--out", str(tmp / "fra"), "--extract", str(extract)]
    )  # fmt: skip
    assert code == 0
    csv = Path(args[args.index("--csv") + 1])
    return {"tmp": tmp, "csv": csv, "exp002": exp002, "exp003": exp003, "fra": extract}


def test_exp002_writes_scores(outputs: dict[str, Path]) -> None:
    scores = pd.read_csv(outputs["exp002"] / "scores.csv")
    assert {"timestamp", "model", "variant", "score", "segment_id", "split"} <= set(scores.columns)
    assert set(scores["model"]) == {"E0", "E1"}
    assert set(scores["split"]) == {"validation", "test"}


def test_seed_real_mode_end_to_end(outputs: dict[str, Path]) -> None:
    url = f"sqlite:///{outputs['tmp'] / 'rg.db'}"
    report = seed_db.main(
        ["--database-url", url, "--reset", "--metropt-csv", str(outputs["csv"]),
         "--metropt-sha256", sha256_file(outputs["csv"]), "--reading-interval", "10min",
         "--exp002-dir", str(outputs["exp002"]), "--exp003-dir", str(outputs["exp003"]),
         "--fra-extract", str(outputs["fra"])]
    )  # fmt: skip
    loaded = report["loaded"]
    assert isinstance(loaded, dict)
    assert loaded["equipment"] == 1
    assert loaded["sensor_readings"] > 0
    assert loaded["model_versions"] == 4  # E0 and E1 for equipment, two track models
    assert loaded["historical_incidents"] > 0
    assert loaded["simulation_runs"] == 10
    assert report["skipped"] == {}

    with api_client(url) as (client, _):
        equipment = client.get("/api/equipment").json()
        assert equipment[0]["code"] == "APU-01" and equipment[0]["data_label"] == "real"
        assert "TP2" in equipment[0]["signals"]
        models = {m["model_name"] for m in client.get("/api/models").json()}
        assert {"E0_robust_z/all", "E1_isolation_forest/all"} <= models
        incidents = client.get("/api/incidents/summary").json()
        assert incidents["data_labels"] == ["real"]
        assert incidents["accidents"] == loaded["historical_incidents"]
        track = client.get("/api/track/summary").json()
        assert track["total"] == loaded.get("track_anomalies", 0)
        segments = client.get("/api/track/segments").json()
        with_chainage = [
            a
            for a in client.get("/api/track/anomalies", params={"limit": 1000}).json()["items"]
            if a["chainage_m"] is not None
        ]
        assert sum(s["anomalies"] for s in segments) == len(with_chainage)
        assert all(s["route_id"] == ingest.TRACK_ROUTE for s in segments)
        datasets = {d["name"] for d in client.get("/api/datasets").json()}
        assert {"MetroPT-3", "FRA Form 54", "Synthetic simulator"} <= datasets
        alerts = client.get("/api/alerts", params={"data_label": "real", "limit": 500}).json()
        sources = {a["source_type"] for a in alerts["items"]}
        assert sources <= {"equipment_anomaly", "track_anomaly"}


def test_seed_skips_missing_inputs(tmp_path: Path) -> None:
    url = f"sqlite:///{tmp_path / 'rg.db'}"
    report = seed_db.main(
        ["--database-url", url, "--no-scenarios", "--metropt-csv", str(tmp_path / "none.csv"),
         "--exp002-dir", str(tmp_path), "--exp003-dir", str(tmp_path),
         "--fra-extract", str(tmp_path / "none.parquet")]
    )  # fmt: skip
    assert report["loaded"] == {}
    skipped = report["skipped"]
    assert isinstance(skipped, dict)
    assert set(skipped) == {
        "metropt_readings", "equipment_anomalies", "track_anomalies", "historical_incidents"
    }  # fmt: skip


def test_seed_demo_mode_reset_is_repeatable(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    url = f"sqlite:///{tmp_path / 'rg.db'}"
    first = seed_db.main(["--database-url", url, "--reset", "--demo"])
    capsys.readouterr()
    second = seed_db.main(["--database-url", url, "--reset", "--demo"])
    assert first == second
    assert json.loads(capsys.readouterr().out) == second
    with api_client(url) as (client, _):
        assert client.get("/api/overview").json()["equipment"] == 3
