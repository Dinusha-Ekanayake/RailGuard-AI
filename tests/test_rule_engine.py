import json
from pathlib import Path

import pytest

from railguard.safety_rules.config import RuleConfig, load_rule_config
from railguard.safety_rules.engine import EventStatus, RuleEngine
from railguard.safety_rules.rules import RULE_PRECEDENCE, RuleId
from railguard.safety_rules.runner import outcomes_to_json, run_scenario
from railguard.simulation.model import Aspect
from railguard.simulation.scenario import load_scenarios
from scripts.run_scenarios import main
from tests.sim_helpers import report, snapshot

ROOT = Path(__file__).parent.parent
SCENARIOS = load_scenarios(ROOT / "configs" / "scenarios")
CONFIG = load_rule_config(ROOT / "configs" / "safety_rules.yaml")


@pytest.mark.parametrize("scenario", SCENARIOS, ids=lambda s: s.scenario_id)
def test_scenario_matches_expected_outcome(scenario) -> None:  # type: ignore[no-untyped-def]
    outcome = run_scenario(scenario, CONFIG)
    assert outcome.passed, (sorted(outcome.missing), sorted(outcome.unexpected))


def test_report_is_byte_identical_across_runs() -> None:
    first = outcomes_to_json([run_scenario(s, CONFIG) for s in SCENARIOS], CONFIG)
    second = outcomes_to_json([run_scenario(s, CONFIG) for s in SCENARIOS], CONFIG)
    assert first == second
    payload = json.loads(first)
    assert payload["all_passed"] is True
    assert payload["data_label"] == "synthetic"


def test_recovery_keeps_history() -> None:
    s10 = next(s for s in SCENARIOS if s.scenario_id == "S10")
    outcome = run_scenario(s10, CONFIG)
    (event,) = outcome.events
    assert event.status is EventStatus.RESOLVED
    assert event.resolved_at_s is not None and event.resolved_at_s > event.detected_at_s


def test_lifecycle_open_resolve_reopen() -> None:
    engine = RuleEngine(RuleConfig())
    fast = report("T1", 1500.0, speed_mps=40.0)
    slow = report("T1", 1500.0, speed_mps=10.0)
    assert [e.rule_id for e in engine.step(snapshot([fast]))] == [RuleId.OVERSPEED]
    assert engine.step(snapshot([fast], t_s=1.0))[0].last_seen_at_s == 1.0
    assert engine.step(snapshot([slow], t_s=2.0)) == []
    engine.step(snapshot([fast], t_s=3.0))
    statuses = [(e.status, e.detected_at_s, e.resolved_at_s) for e in engine.history]
    assert statuses == [(EventStatus.RESOLVED, 0.0, 2.0), (EventStatus.OPEN, 3.0, None)]


def test_signal_pass_latches_until_acknowledged() -> None:
    engine = RuleEngine(RuleConfig())
    engine.step(snapshot([report("T1", 1990.0)], aspects={"SIG-U002": Aspect.STOP}))
    engine.step(snapshot([report("T1", 2010.0)], t_s=1.0))
    engine.step(snapshot([report("T1", 2030.0)], t_s=2.0))
    (event,) = engine.open_events
    assert event.rule_id is RuleId.SIGNAL_PASS
    acked = engine.acknowledge(event.event_id, at_s=3.0)
    assert acked.status is EventStatus.ACKNOWLEDGED
    assert engine.open_events == []
    with pytest.raises(KeyError):
        engine.acknowledge("nope", 1.0)


def test_ml_scores_annotate_but_never_suppress() -> None:
    snaps = [snapshot([report("T1", 1500.0, speed_mps=40.0)], t_s=float(t)) for t in range(3)]
    plain, annotated = RuleEngine(RuleConfig()), RuleEngine(RuleConfig())
    for snap in snaps:
        plain.step(snap)
        annotated.step(snap, ml_scores={"T1": 0.0})  # a "looks normal" model score
    assert [e.rule_id for e in plain.history] == [e.rule_id for e in annotated.history]
    assert [e.status for e in plain.history] == [e.status for e in annotated.history]
    assert annotated.history[0].ml_annotation == {"T1": 0.0}
    assert plain.history[0].ml_annotation == {}


def test_events_ordered_by_time_then_severity_precedence() -> None:
    engine = RuleEngine(RuleConfig())
    trains = [report("T1", 2150.0, speed_mps=40.0), report("T2", 2000.0, speed_mps=0.0)]
    engine.step(snapshot(trains))
    ranks = [RULE_PRECEDENCE.index(e.rule_id) for e in engine.open_events]
    assert ranks == sorted(ranks)
    assert engine.open_events[0].rule_id is RuleId.OCC_CONFLICT


def test_event_dict_is_json_ready() -> None:
    engine = RuleEngine(RuleConfig())
    engine.step(snapshot([report("T1", 1500.0, speed_mps=40.0)]))
    data = engine.history[0].to_dict()
    assert data["rule_id"] == "OVERSPEED"
    assert data["data_label"] == "synthetic"
    json.dumps(data)


def test_cli_passes_and_writes_report(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    out = tmp_path / "report.json"
    assert main(["--out", str(out)]) == 0
    assert json.loads(out.read_text())["all_passed"] is True
    assert "10/10" in capsys.readouterr().out


def test_cli_fails_when_expectation_breaks(tmp_path: Path) -> None:
    src = (ROOT / "configs" / "scenarios" / "S04_authority_overrun.yaml").read_text()
    (tmp_path / "S04.yaml").write_text(src.replace("rules: [AUTH_OVERRUN]", "rules: []"))
    assert main(["--scenarios", str(tmp_path)]) == 1
