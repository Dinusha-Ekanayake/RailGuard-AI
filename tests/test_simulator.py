from typing import Any

import pytest

from railguard.simulation.model import SYNTHETIC_LABEL, Aspect
from railguard.simulation.scenario import Scenario
from railguard.simulation.simulator import simulate


def _scenario(**overrides: Any) -> Scenario:
    data: dict[str, Any] = {
        "scenario_id": "S99",
        "name": "t",
        "scenario_type": "t",
        "description": "t",
        "duration_s": 10,
        "line": {"n_sections": 5, "section_length_m": 1000, "default_speed_mps": 30},
        "trains": [
            {
                "train_id": "T1",
                "position_m": 1000,
                "speed_mps": 10,
                "direction": "up",
                "train_length_m": 100,
                "authority_limit_m": 4000,
            }
        ],
        "expected": {"rules": []},
    }
    data.update(overrides)
    return Scenario.model_validate(data)


def test_constant_speed_moves_train() -> None:
    result = simulate(_scenario())
    assert len(result.snapshots) == 11
    assert result.snapshots[-1].train("T1").position_m == pytest.approx(1100.0)


def test_down_train_moves_toward_zero() -> None:
    trains = [
        {
            "train_id": "T1",
            "position_m": 3000,
            "speed_mps": 10,
            "direction": "down",
            "train_length_m": 100,
            "authority_limit_m": 1000,
        }
    ]
    result = simulate(_scenario(trains=trains))
    assert result.snapshots[-1].train("T1").position_m == pytest.approx(2900.0)


def test_braking_stops_at_zero_and_never_reverses() -> None:
    events = [{"kind": "set_acceleration", "at_s": 0, "train_id": "T1", "acceleration_mps2": -5}]
    result = simulate(_scenario(events=events))
    final = result.snapshots[-1].train("T1")
    assert final.speed_mps == 0.0
    assert final.status == "stopped"
    assert final.position_m == pytest.approx(1010.0)


def test_end_of_line_clamps() -> None:
    trains = [
        {
            "train_id": "T1",
            "position_m": 4990,
            "speed_mps": 10,
            "direction": "up",
            "train_length_m": 100,
            "authority_limit_m": 5000,
        }
    ]
    final = simulate(_scenario(trains=trains)).snapshots[-1].train("T1")
    assert final.position_m == 5000.0
    assert final.status == "end_of_line"


def test_telemetry_loss_freezes_reports_and_restore_resumes() -> None:
    events = [
        {"kind": "telemetry_loss", "at_s": 3, "train_id": "T1"},
        {"kind": "telemetry_restore", "at_s": 8, "train_id": "T1"},
    ]
    snaps = simulate(_scenario(events=events)).snapshots
    frozen = snaps[6].train("T1")  # the loss applies from t=3, so the last report is t=2
    assert frozen.reported_at_s == 2.0
    assert frozen.position_m == pytest.approx(1020.0)
    assert frozen.true_position_m == pytest.approx(1060.0)
    assert snaps[8].train("T1").reported_at_s == 8.0


def test_invalid_telemetry_reports_missing_speed() -> None:
    events = [{"kind": "invalid_telemetry", "at_s": 2, "train_id": "T1"}]
    snaps = simulate(_scenario(events=events)).snapshots
    assert snaps[1].train("T1").speed_mps == 10.0
    assert snaps[2].train("T1").speed_mps is None


def test_auto_aspects_follow_occupancy() -> None:
    snap = simulate(_scenario()).snapshots[0]  # T1 head at 1000 occupies B000 and B001
    assert snap.track_circuit_occupied["B001"]
    assert snap.aspects["SIG-U001"] is Aspect.STOP  # protects B001
    assert snap.aspects["SIG-U002"] is Aspect.PROCEED
    assert snap.aspects["SIG-D002"] is Aspect.STOP  # protects B001 from the other side
    assert snap.aspects["SIG-D003"] is Aspect.CAUTION  # B002 clear, B001 beyond occupied


def test_forced_aspect_and_circuit_fault() -> None:
    events = [
        {"kind": "force_aspect", "at_s": 0, "signal_id": "SIG-U003", "aspect": "stop"},
        {"kind": "track_circuit_fault", "at_s": 0, "section_id": "B004", "occupied": True},
        {"kind": "clear_track_circuit_fault", "at_s": 5, "section_id": "B004"},
    ]
    snaps = simulate(_scenario(events=events)).snapshots
    assert snaps[0].aspects["SIG-U003"] is Aspect.STOP
    assert snaps[0].track_circuit_occupied["B004"]
    assert not snaps[5].track_circuit_occupied["B004"]


def test_set_speed_and_authority_events() -> None:
    events = [
        {"kind": "set_speed", "at_s": 1, "train_id": "T1", "speed_mps": 0},
        {"kind": "set_authority", "at_s": 2, "train_id": "T1", "limit_m": 1500},
    ]
    snaps = simulate(_scenario(events=events)).snapshots
    assert snaps[-1].train("T1").position_m == pytest.approx(1010.0)
    assert snaps[-1].authorities["T1"].limit_m == 1500
    assert snaps[-1].authorities["T1"].issued_at_s == 2.0


def test_same_seed_with_noise_is_repeatable_and_differs_by_seed() -> None:
    a = simulate(_scenario(speed_noise_mps=0.5, seed=1)).snapshots[-1].train("T1")
    b = simulate(_scenario(speed_noise_mps=0.5, seed=1)).snapshots[-1].train("T1")
    c = simulate(_scenario(speed_noise_mps=0.5, seed=2)).snapshots[-1].train("T1")
    assert a == b
    assert a.position_m != c.position_m


def test_every_snapshot_is_labelled_synthetic() -> None:
    snaps = simulate(_scenario()).snapshots
    assert {s.data_label for s in snaps} == {SYNTHETIC_LABEL}
    assert snaps[0].meta["simulator_version"]
