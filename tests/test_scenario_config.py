from pathlib import Path
from typing import Any

import pytest
import yaml
from pydantic import ValidationError

from railguard.simulation.scenario import LineConfig, Scenario, load_scenario, load_scenarios

ROOT = Path(__file__).parent.parent
SCENARIOS = ROOT / "configs" / "scenarios"


def _base() -> dict[str, Any]:
    return {
        "scenario_id": "S99",
        "name": "test",
        "scenario_type": "test",
        "description": "test",
        "duration_s": 10,
        "line": {"n_sections": 5, "section_length_m": 1000, "default_speed_mps": 30},
        "trains": [
            {
                "train_id": "T1",
                "position_m": 1000,
                "speed_mps": 10,
                "direction": "up",
                "train_length_m": 100,
                "authority_limit_m": 3000,
            }
        ],
        "expected": {"rules": []},
    }


def test_all_ten_required_scenarios_load() -> None:
    ids = [s.scenario_id for s in load_scenarios(SCENARIOS)]
    assert ids == [f"S{i:02d}" for i in range(1, 11)]


def test_duplicate_train_ids_rejected() -> None:
    data = _base()
    data["trains"].append(dict(data["trains"][0]))
    with pytest.raises(ValidationError, match="duplicate train IDs"):
        Scenario.model_validate(data)


def test_authority_behind_train_rejected() -> None:
    data = _base()
    data["trains"][0]["authority_limit_m"] = 500
    with pytest.raises(ValidationError, match="behind"):
        Scenario.model_validate(data)


def test_negative_speed_rejected() -> None:
    data = _base()
    data["trains"][0]["speed_mps"] = -1
    with pytest.raises(ValidationError):
        Scenario.model_validate(data)


@pytest.mark.parametrize(
    ("event", "match"),
    [
        ({"kind": "force_aspect", "at_s": 0, "signal_id": "SIG-X", "aspect": "stop"}, "signal"),
        (
            {"kind": "track_circuit_fault", "at_s": 0, "section_id": "B9", "occupied": True},
            "section",
        ),
        ({"kind": "telemetry_loss", "at_s": 0, "train_id": "T9"}, "train"),
        ({"kind": "telemetry_loss", "at_s": 99, "train_id": "T1"}, "after"),
    ],
)
def test_bad_event_references_rejected(event: dict[str, Any], match: str) -> None:
    data = _base()
    data["events"] = [event]
    with pytest.raises(ValidationError, match=match):
        Scenario.model_validate(data)


def test_train_outside_line_rejected() -> None:
    data = _base()
    data["trains"][0]["position_m"] = 9000
    data["trains"][0]["authority_limit_m"] = 9500
    with pytest.raises(ValidationError, match="outside"):
        Scenario.model_validate(data)


def test_unknown_field_rejected() -> None:
    data = _base()
    data["surprise"] = 1
    with pytest.raises(ValidationError):
        Scenario.model_validate(data)


def test_speed_zone_and_signals() -> None:
    line = LineConfig.model_validate(
        {
            "n_sections": 4,
            "section_length_m": 500,
            "default_speed_mps": 30,
            "speed_zones": [{"from_index": 1, "to_index": 2, "permitted_speed_mps": 10}],
        }
    )
    speeds = [s.permitted_speed_mps for s in line.build_sections()]
    assert speeds == [30, 10, 10, 30]
    signals = {s.signal_id: s for s in line.build_signals()}
    assert len(signals) == 6
    assert signals["SIG-U001"].protects_section_id == "B001"
    assert signals["SIG-D001"].protects_section_id == "B000"


def test_speed_zone_outside_line_rejected() -> None:
    line = LineConfig.model_validate(
        {
            "n_sections": 2,
            "section_length_m": 500,
            "default_speed_mps": 30,
            "speed_zones": [{"from_index": 1, "to_index": 5, "permitted_speed_mps": 10}],
        }
    )
    with pytest.raises(ValueError):
        line.build_sections()


def test_duplicate_scenario_ids_rejected(tmp_path: Path) -> None:
    for name in ("S01_a.yaml", "S01_b.yaml"):
        (tmp_path / name).write_text(yaml.safe_dump({**_base(), "scenario_id": "S01"}))
    with pytest.raises(ValueError, match="duplicate"):
        load_scenarios(tmp_path)


def test_load_single(tmp_path: Path) -> None:
    path = tmp_path / "S99.yaml"
    path.write_text(yaml.safe_dump(_base()))
    assert load_scenario(path).scenario_id == "S99"
