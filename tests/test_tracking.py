"""MLflow logging of experiment outputs (spec 008)."""

import json
from pathlib import Path

import pytest

from railguard.tracking import CARDS, ExperimentCard, collect, flatten, split_leaves
from scripts import log_experiment as cli
from scripts import run_exp002, run_exp003
from tests.test_exp003_cli import _small_config
from tests.test_run_exp002 import _inputs
from tests.track_synthetic import write_track_csv


def test_flatten_names_list_items_by_their_ids() -> None:
    doc = {
        "runs": [
            {"model": "E0", "variant": "all", "splits": {"test": {"detected": 2}}},
            {"model": "E1", "variant": "all", "threshold": 0.5},
        ],
        "features": ["a", "b"],
        "plain": [1.5, 2.5],
    }
    assert dict(flatten(doc)) == {
        "runs.E0_all.splits.test.detected": 2,
        "runs.E1_all.threshold": 0.5,
        "features": "a,b",
        "plain.0": 1.5,
        "plain.1": 2.5,
    }


def test_split_leaves_types_and_unsafe_keys() -> None:
    metrics, params = split_leaves({"a b(c)": 1, "ok": True, "s": "x", "none": None})
    assert metrics == {"a b_c_": 1.0}
    assert params == {"ok": "True", "s": "x"}


def test_collect_reads_metrics_and_run_info(tmp_path: Path) -> None:
    (tmp_path / "metrics.json").write_text(
        json.dumps({"features": {"all": ["x"]}, "models": {"E0": {"threshold": 3.5}}})
    )
    (tmp_path / "run_info.json").write_text(
        json.dumps({"seed": 42, "git_commit": "abc", "run_seconds": 1.25, "config": {"k": 2}})
    )
    metrics, params = collect(tmp_path)
    assert metrics == {"models.E0.threshold": 3.5, "run_seconds": 1.25}
    assert params == {"seed": "42", "git_commit": "abc", "config.k": "2"}


def test_collect_needs_outputs(tmp_path: Path) -> None:
    with pytest.raises(FileNotFoundError):
        collect(tmp_path)


def test_every_card_states_limitations() -> None:
    for card in CARDS.values():
        assert isinstance(card, ExperimentCard)
        assert "not" in card.limitations


mlflow = pytest.importorskip("mlflow")


@pytest.fixture
def tracking(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> str:
    monkeypatch.chdir(tmp_path)  # artefacts go under ./mlruns
    monkeypatch.setenv("MLFLOW_DISABLE_TELEMETRY", "true")
    return f"sqlite:///{tmp_path / 'mlflow.db'}"


def _run(tracking: str, run_id: str) -> "mlflow.entities.Run":
    mlflow.set_tracking_uri(tracking)
    return mlflow.get_run(run_id)


def test_runners_log_to_mlflow(tmp_path: Path, tracking: str) -> None:
    out2 = tmp_path / "exp002"
    run_exp002.main([*_inputs(tmp_path), "--out", str(out2), "--mlflow-uri", tracking])
    track = write_track_csv(tmp_path / "v.csv", seconds=300.0)
    out3 = tmp_path / "exp003"
    config = str(_small_config(tmp_path, track))
    assert run_exp003.main(["--config", config, "--out", str(out3), "--mlflow-uri", tracking]) == 0

    mlflow.set_tracking_uri(tracking)
    for key in ("exp002", "exp003"):
        experiment = mlflow.get_experiment_by_name(CARDS[key].experiment)
        assert experiment is not None
        runs = mlflow.search_runs([experiment.experiment_id], output_format="list")
        assert len(runs) == 1
        run = runs[0]
        assert run.data.tags["railguard.limitations"] == CARDS[key].limitations
        assert run.data.metrics and "git_commit" in run.data.params
        names = {a.path for a in mlflow.MlflowClient().list_artifacts(run.info.run_id)}
        assert {"metrics.json", "run_info.json"} <= names
        assert "scores.csv" not in names


def test_cli_logs_a_folder(tmp_path: Path, tracking: str) -> None:
    out = tmp_path / "out"
    out.mkdir()
    (out / "metrics.json").write_text(json.dumps({"models": {"E0": {"threshold": 2.0}}}))
    (out / "scores.csv").write_text("big\n")
    run_id = cli.main(["exp003", "--out", str(out), "--tracking-uri", tracking, "--run-name", "r1"])
    run = _run(tracking, run_id)
    assert run.info.run_name == "r1"
    assert run.data.metrics == {"models.E0.threshold": 2.0}
    assert run.data.tags["railguard.data_label"] == "real"
