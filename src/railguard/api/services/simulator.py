"""Run simulator scenarios, persist their output and stream them step by step.

Everything here is synthetic. Runs are stored so the dashboard can replay them; the rule
engine decides every event, and an alert is raised for each event it opens.
"""

from collections.abc import Iterator
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Any

from sqlalchemy.orm import Session

from railguard.api.db.models import (
    SYNTHETIC,
    Alert,
    SafetyEventRow,
    SimulationRun,
    SimulatorSnapshot,
    Train,
)
from railguard.safety_rules.config import RuleConfig, load_rule_config
from railguard.safety_rules.engine import RuleEngine, SafetyEvent
from railguard.safety_rules.runner import run_scenario
from railguard.simulation.model import Snapshot
from railguard.simulation.scenario import Scenario, load_scenarios
from railguard.simulation.simulator import simulate

NOTICE = "Synthetic simulation. Not a railway control or safety system."


class ScenarioNotFoundError(KeyError):
    pass


@dataclass(frozen=True)
class ScenarioLibrary:
    """Scenarios and rule thresholds loaded once from the config directory."""

    scenarios: dict[str, Scenario]
    rules: RuleConfig

    @classmethod
    def load(cls, scenarios_dir: Path, rules_config: Path) -> "ScenarioLibrary":
        scenarios = {s.scenario_id: s for s in load_scenarios(scenarios_dir)}
        return cls(scenarios=scenarios, rules=load_rule_config(rules_config))

    def get(self, scenario_id: str) -> Scenario:
        try:
            return self.scenarios[scenario_id.upper()]
        except KeyError as error:
            raise ScenarioNotFoundError(scenario_id) from error


def line_json(scenario: Scenario) -> dict[str, Any]:
    line = scenario.line
    return {
        "length_m": line.length_m,
        "sections": [
            {
                "section_id": s.section_id,
                "start_m": s.start_m,
                "end_m": s.end_m,
                "permitted_speed_mps": s.permitted_speed_mps,
            }
            for s in line.build_sections()
        ],
        "signals": [
            {
                "signal_id": s.signal_id,
                "position_m": s.position_m,
                "direction": "up" if int(s.direction) > 0 else "down",
                "protects_section_id": s.protects_section_id,
            }
            for s in line.build_signals()
        ],
    }


def _num(value: float | None) -> float | None:
    return None if value is None else round(float(value), 3)


def snapshot_state(snapshot: Snapshot) -> dict[str, Any]:
    """A compact JSON view of one snapshot for replay and streaming."""
    return {
        "t_s": snapshot.t_s,
        "trains": [
            {
                "train_id": t.train_id,
                "route_id": t.route_id,
                "position_m": _num(t.position_m),
                "speed_mps": _num(t.speed_mps),
                "acceleration_mps2": _num(t.acceleration_mps2),
                "direction": "up" if int(t.direction) > 0 else "down",
                "train_length_m": t.train_length_m,
                "status": t.status,
                "reported_at_s": t.reported_at_s,
                "true_position_m": _num(t.true_position_m),
            }
            for t in snapshot.trains
        ],
        "occupied_sections": sorted(k for k, v in snapshot.track_circuit_occupied.items() if v),
        "aspects": {k: str(v) for k, v in sorted(snapshot.aspects.items())},
        "authorities": {k: _num(a.limit_m) for k, a in sorted(snapshot.authorities.items())},
        "data_label": snapshot.data_label,
    }


def alert_for_event(event: SafetyEvent, run_id: int, created_at: datetime) -> Alert:
    trains = ", ".join(event.train_ids) or "no train"
    return Alert(
        source_type="safety_rule",
        source_id=f"run{run_id}:{event.event_id}",
        severity=str(event.severity),
        title=f"Simulated rule conflict: {event.rule_id} ({trains})",
        detail={
            "run_id": run_id,
            "scenario_id": event.scenario_id,
            "rule_id": str(event.rule_id),
            "message": event.message,
            "detected_at_s": event.detected_at_s,
            "section_id": event.section_id,
            "signal_id": event.signal_id,
        },
        status="open",
        created_at=created_at,
        data_label=SYNTHETIC,
    )


def run_and_store(
    session: Session,
    library: ScenarioLibrary,
    scenario_id: str,
    seed: int | None = None,
    now: datetime | None = None,
) -> SimulationRun:
    """Run one scenario through the rule engine and store run, trains, snapshots and events."""
    scenario = library.get(scenario_id)
    if seed is not None:
        scenario = scenario.model_copy(update={"seed": seed})
    outcome = run_scenario(scenario, library.rules)
    created = now or datetime.now().replace(microsecond=0)
    snapshots = outcome.simulation.snapshots
    run = SimulationRun(
        scenario_id=scenario.scenario_id,
        name=scenario.name,
        seed=scenario.seed,
        simulator_version=outcome.simulation.simulator_version,
        created_at=created,
        steps=len(snapshots),
        passed=outcome.passed,
        line_json=line_json(scenario),
    )
    session.add(run)
    session.flush()
    last = snapshots[-1]
    for cfg in scenario.trains:
        final = last.train(cfg.train_id)
        session.add(
            Train(
                run_id=run.id,
                scenario_id=scenario.scenario_id,
                train_code=cfg.train_id,
                length_m=cfg.train_length_m,
                direction=cfg.direction,
                state={
                    "route_id": cfg.route_id,
                    "start_position_m": cfg.position_m,
                    "final_position_m": _num(final.position_m),
                    "final_speed_mps": _num(final.speed_mps),
                    "status": final.status,
                },
            )
        )
    session.add_all(
        SimulatorSnapshot(
            run_id=run.id, scenario_id=scenario.scenario_id, t_s=s.t_s, state_json=snapshot_state(s)
        )
        for s in snapshots
    )
    for event in outcome.events:
        session.add(
            SafetyEventRow(
                run_id=run.id,
                event_key=event.event_id,
                scenario_id=event.scenario_id,
                rule_id=str(event.rule_id),
                severity=str(event.severity),
                message=event.message,
                train_ids=list(event.train_ids),
                section_id=event.section_id,
                signal_id=event.signal_id,
                detected_at_s=event.detected_at_s,
                last_seen_at_s=event.last_seen_at_s,
                resolved_at_s=event.resolved_at_s,
                status=str(event.status),
                evidence_json=dict(event.to_dict()["evidence"]),  # type: ignore[call-overload]
            )
        )
        session.add(alert_for_event(event, run.id, created))
    session.flush()
    return run


def stream_scenario(library: ScenarioLibrary, scenario_id: str) -> Iterator[dict[str, Any]]:
    """Yield one message per step: the snapshot plus the events open after the step."""
    scenario = library.get(scenario_id)
    simulation = simulate(scenario)
    engine = RuleEngine(library.rules)
    yield {
        "type": "start",
        "scenario_id": scenario.scenario_id,
        "name": scenario.name,
        "steps": len(simulation.snapshots),
        "line": line_json(scenario),
        "notice": NOTICE,
        "data_label": SYNTHETIC,
    }
    for snapshot in simulation.snapshots:
        engine.step(snapshot)
        yield {
            "type": "step",
            "snapshot": snapshot_state(snapshot),
            "open_events": [e.to_dict() for e in engine.open_events],
        }
    yield {
        "type": "end",
        "scenario_id": scenario.scenario_id,
        "events": [e.to_dict() for e in engine.history],
    }
