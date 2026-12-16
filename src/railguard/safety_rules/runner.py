"""Run a scenario through the simulator and rule engine and compare with its expectations."""

import json
from dataclasses import dataclass

from railguard.safety_rules.config import RuleConfig
from railguard.safety_rules.engine import EventStatus, RuleEngine, SafetyEvent
from railguard.simulation.model import SYNTHETIC_LABEL
from railguard.simulation.scenario import SIMULATOR_VERSION, Scenario
from railguard.simulation.simulator import SimulationResult, simulate


@dataclass(frozen=True)
class ScenarioOutcome:
    scenario: Scenario
    simulation: SimulationResult
    events: tuple[SafetyEvent, ...]
    fired: frozenset[str]
    open_at_end: frozenset[str]

    @property
    def unexpected(self) -> frozenset[str]:
        return self.fired - self.scenario.expected.rules

    @property
    def missing(self) -> frozenset[str]:
        return self.scenario.expected.rules - self.fired

    @property
    def passed(self) -> bool:
        expected_open = self.scenario.expected.open_at_end
        open_ok = expected_open is None or expected_open == self.open_at_end
        return not self.unexpected and not self.missing and open_ok

    def summary(self) -> dict[str, object]:
        s = self.scenario
        return {
            "scenario_id": s.scenario_id,
            "name": s.name,
            "scenario_type": s.scenario_type,
            "seed": s.seed,
            "simulator_version": SIMULATOR_VERSION,
            "data_label": SYNTHETIC_LABEL,
            "expected_rules": sorted(s.expected.rules),
            "fired_rules": sorted(self.fired),
            "open_at_end": sorted(self.open_at_end),
            "expected_open_at_end": (
                None if s.expected.open_at_end is None else sorted(s.expected.open_at_end)
            ),
            "passed": self.passed,
            "events": [e.to_dict() for e in self.events],
        }


def run_scenario(scenario: Scenario, config: RuleConfig) -> ScenarioOutcome:
    simulation = simulate(scenario)
    engine = RuleEngine(config)
    for snapshot in simulation.snapshots:
        engine.step(snapshot)
    events = tuple(engine.history)
    return ScenarioOutcome(
        scenario=scenario,
        simulation=simulation,
        events=events,
        fired=frozenset(str(e.rule_id) for e in events),
        open_at_end=frozenset(str(e.rule_id) for e in events if e.status is EventStatus.OPEN),
    )


def outcomes_to_json(outcomes: list[ScenarioOutcome], config: RuleConfig) -> str:
    """Deterministic JSON report (sorted keys, no run time)."""
    payload = {
        "data_label": SYNTHETIC_LABEL,
        "simulator_version": SIMULATOR_VERSION,
        "rule_config": config.model_dump(),
        "scenarios": [o.summary() for o in outcomes],
        "all_passed": all(o.passed for o in outcomes),
    }
    return json.dumps(payload, indent=2, sort_keys=True) + "\n"
