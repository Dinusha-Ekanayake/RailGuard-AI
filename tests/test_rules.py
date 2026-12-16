import pytest

from railguard.safety_rules.config import RuleConfig
from railguard.safety_rules.rules import (
    RuleId,
    check_authority_conflict,
    check_authority_overrun,
    check_head_on,
    check_invalid_telemetry,
    check_occupancy_conflict,
    check_occupancy_mismatch,
    check_overspeed,
    check_separation,
    check_signal_pass,
    check_stale_telemetry,
    effective_span,
)
from railguard.simulation.model import Aspect, Direction
from railguard.simulation.scenario import LineConfig
from tests.sim_helpers import report, snapshot

CFG = RuleConfig()


def test_occupancy_conflict_at_exact_block_boundary() -> None:
    # T2's head touches 2000 (so it enters B002) while T1 is wholly inside B002.
    snap = snapshot([report("T1", 2250.0), report("T2", 2000.0)])
    hits = check_occupancy_conflict(snap, None, CFG)
    assert [(h.section_id, h.train_ids) for h in hits] == [("B002", ("T1", "T2"))]


def test_no_conflict_when_tail_exactly_leaves_block() -> None:
    snap = snapshot([report("T1", 2200.0), report("T2", 1999.0)])  # T1 tail at 2000
    assert check_occupancy_conflict(snap, None, CFG) == []


def test_stale_train_span_is_widened_forward() -> None:
    stale = report("T1", 1000.0, reported_at_s=0.0)
    snap = snapshot([stale], t_s=20.0)
    assert effective_span(stale, snap, CFG) == (800.0, 1000.0 + 30.0 * 20.0)
    fresh = snapshot([stale], t_s=5.0)
    assert effective_span(stale, fresh, CFG) == (800.0, 1000.0)


def test_stale_down_train_widened_toward_zero() -> None:
    stale = report("T1", 3000.0, direction=Direction.DOWN)
    snap = snapshot([stale], t_s=20.0)
    assert effective_span(stale, snap, CFG) == (3000.0 - 600.0, 3200.0)


def test_stale_data_is_not_treated_as_safe() -> None:
    # T2 waits in B003; T1's last report is far behind but 60 s old, so it may be there now.
    t1 = report("T1", 1500.0, reported_at_s=0.0)
    t2 = report("T2", 3500.0, speed_mps=0.0, reported_at_s=60.0)
    snap = snapshot([t1, t2], t_s=60.0)
    assert {h.rule_id for h in check_stale_telemetry(snap, None, CFG)} == {RuleId.STALE_TELEMETRY}
    assert any(h.section_id == "B003" for h in check_occupancy_conflict(snap, None, CFG))


@pytest.mark.parametrize(
    ("position", "speed"), [(None, 10.0), (1000.0, None), (1000.0, -2.0), (1000.0, float("nan"))]
)
def test_missing_or_negative_values_raise_invalid_telemetry(
    position: float | None, speed: float | None
) -> None:
    snap = snapshot([report("T1", position, speed_mps=speed)], circuits={})
    hits = check_invalid_telemetry(snap, None, CFG)
    assert [h.rule_id for h in hits] == [RuleId.INVALID_TELEMETRY]


def test_invalid_trains_are_skipped_by_kinematic_rules() -> None:
    snap = snapshot([report("T1", 1000.0, speed_mps=None), report("T2", 1300.0)])
    assert check_separation(snap, None, CFG) == []
    assert check_overspeed(snap, None, CFG) == []


def test_mismatch_both_ways() -> None:
    snap = snapshot(
        [report("T1", 1500.0)],
        circuits={f"B{i:03d}": i in (1, 5) for i in range(10)},
    )
    hits = {h.section_id: h for h in check_occupancy_mismatch(snap, None, CFG)}
    assert set(hits) == {"B005"}
    assert "no train" in hits["B005"].message
    snap2 = snapshot([report("T1", 1500.0)], circuits={f"B{i:03d}": False for i in range(10)})
    assert [h.section_id for h in check_occupancy_mismatch(snap2, None, CFG)] == ["B001"]


def test_authority_overrun_only_beyond_limit() -> None:
    at_limit = snapshot([report("T1", 3000.0)], authorities={"T1": 3000.0})
    beyond = snapshot([report("T1", 3000.5)], authorities={"T1": 3000.0})
    down = snapshot([report("T1", 900.0, direction=Direction.DOWN)], authorities={"T1": 1000.0})
    assert check_authority_overrun(at_limit, None, CFG) == []
    assert len(check_authority_overrun(beyond, None, CFG)) == 1
    assert len(check_authority_overrun(down, None, CFG)) == 1


def test_conflicting_authorities() -> None:
    trains = [report("T1", 1000.0), report("T2", 6000.0, direction=Direction.DOWN)]
    overlapping = snapshot(trains, authorities={"T1": 4000.0, "T2": 3000.0})
    disjoint = snapshot(trains, authorities={"T1": 2500.0, "T2": 3000.0})
    assert [h.train_ids for h in check_authority_conflict(overlapping, None, CFG)] == [("T1", "T2")]
    assert check_authority_conflict(disjoint, None, CFG) == []


def test_authority_into_occupied_span_conflicts() -> None:
    trains = [report("T1", 1000.0), report("T2", 3000.0)]  # T2 occupies 2800-3000
    snap = snapshot(trains, authorities={"T1": 2900.0, "T2": 8000.0})
    assert len(check_authority_conflict(snap, None, CFG)) == 1


def test_signal_pass_only_at_stop_and_in_direction() -> None:
    before = snapshot(
        [report("T1", 1990.0)], aspects={"SIG-U002": Aspect.STOP, "SIG-D002": Aspect.STOP}
    )
    after = snapshot([report("T1", 2010.0)], t_s=1.0)
    hits = check_signal_pass(after, before, CFG)
    assert [(h.signal_id, h.train_ids) for h in hits] == [("SIG-U002", ("T1",))]
    assert check_signal_pass(after, None, CFG) == []
    proceed = snapshot([report("T1", 1990.0)], aspects={"SIG-U002": Aspect.PROCEED})
    assert check_signal_pass(after, proceed, CFG) == []


def test_signal_reached_exactly_counts_as_passed() -> None:
    before = snapshot([report("T1", 1990.0)], aspects={"SIG-U002": Aspect.STOP})
    after = snapshot([report("T1", 2000.0)], t_s=1.0)
    assert len(check_signal_pass(after, before, CFG)) == 1


def test_overspeed_uses_most_restrictive_occupied_block() -> None:
    line = LineConfig.model_validate(
        {
            "n_sections": 5,
            "section_length_m": 1000,
            "default_speed_mps": 30,
            "speed_zones": [{"from_index": 1, "to_index": 1, "permitted_speed_mps": 15}],
        }
    )
    # Head already in B002 (30 m/s) but tail still in B001 (15 m/s).
    snap = snapshot([report("T1", 2100.0, speed_mps=20.0)], line=line)
    hits = check_overspeed(snap, None, CFG)
    assert [h.section_id for h in hits] == ["B001"]
    within = snapshot([report("T1", 2100.0, speed_mps=15.4)], line=line)
    assert check_overspeed(within, None, CFG) == []


def test_separation_zero_closing_speed_and_large_gap_is_quiet() -> None:
    snap = snapshot([report("T1", 1000.0, speed_mps=20.0), report("T2", 5000.0, speed_mps=20.0)])
    assert check_separation(snap, None, CFG) == []


def test_separation_warns_on_ttc_and_on_margin() -> None:
    closing = snapshot([report("T1", 1000.0, speed_mps=25.0), report("T2", 2900.0, speed_mps=10.0)])
    hits = check_separation(closing, None, CFG)
    assert [h.train_ids for h in hits] == [("T1", "T2")]
    assert hits[0].evidence["ttc_s"] == pytest.approx(1700.0 / 15.0)
    tight = snapshot([report("T1", 1000.0, speed_mps=20.0), report("T2", 1700.0, speed_mps=20.0)])
    hit = check_separation(tight, None, CFG)[0]
    assert hit.evidence["ttc_s"] is None
    assert hit.evidence["margin_m"] < CFG.min_separation_margin_m


def test_separation_down_direction() -> None:
    snap = snapshot(
        [
            report("T1", 5000.0, speed_mps=25.0, direction=Direction.DOWN),
            report("T2", 3500.0, speed_mps=10.0, direction=Direction.DOWN),
        ]
    )
    hits = check_separation(snap, None, CFG)
    assert [h.train_ids for h in hits] == [("T1", "T2")]
    assert hits[0].evidence["gap_m"] == pytest.approx(1300.0)


def test_head_on_requires_approach() -> None:
    approaching = snapshot(
        [
            report("T1", 1000.0, speed_mps=20.0),
            report("T2", 5000.0, speed_mps=20.0, direction=Direction.DOWN),
        ]
    )
    hits = check_head_on(approaching, None, CFG)
    assert [h.rule_id for h in hits] == [RuleId.HEAD_ON_CLOSING]
    assert hits[0].evidence["closing_speed_mps"] == 40.0
    receding = snapshot(
        [
            report("T1", 5000.0, speed_mps=20.0),
            report("T2", 1000.0, speed_mps=20.0, direction=Direction.DOWN),
        ]
    )
    assert check_head_on(receding, None, CFG) == []
    stopped = snapshot(
        [
            report("T1", 1000.0, speed_mps=0.0),
            report("T2", 9000.0, speed_mps=0.0, direction=Direction.DOWN),
        ]
    )
    assert check_head_on(stopped, None, CFG) == []
