"""Deterministic, time-stepped train-operation simulator (master doc §5.4, §8).

The simulator only generates state. It does not judge it: rule evaluation lives in
``railguard.safety_rules`` so that generation and evaluation stay separate (§8.3).
"""

import dataclasses
from dataclasses import dataclass

import numpy as np

from railguard.simulation.model import (
    Aspect,
    Direction,
    MovementAuthority,
    Signal,
    Snapshot,
    TrackSection,
    TrainReport,
    span_occupies,
)
from railguard.simulation.scenario import (
    SIMULATOR_VERSION,
    ClearTrackCircuitFault,
    Event,
    ForceAspect,
    InvalidTelemetry,
    Scenario,
    SetAcceleration,
    SetAuthority,
    SetSpeed,
    TelemetryLoss,
    TelemetryRestore,
    TrackCircuitFault,
)

_EPS = 1e-9


@dataclass
class _TrainState:
    train_id: str
    route_id: str
    position_m: float
    speed_mps: float
    acceleration_mps2: float
    direction: Direction
    length_m: float
    telemetry_on: bool = True
    telemetry_valid: bool = True
    status: str = "running"
    last_report: TrainReport | None = None

    def tail_span(self) -> tuple[float, float]:
        tail = self.position_m - int(self.direction) * self.length_m
        return (min(self.position_m, tail), max(self.position_m, tail))


@dataclass(frozen=True)
class SimulationResult:
    scenario: Scenario
    snapshots: tuple[Snapshot, ...]
    simulator_version: str = SIMULATOR_VERSION


class Simulator:
    """Run a :class:`Scenario` step by step and return every snapshot."""

    def __init__(self, scenario: Scenario) -> None:
        self.scenario = scenario
        self.sections: tuple[TrackSection, ...] = scenario.line.build_sections()
        self.signals: tuple[Signal, ...] = scenario.line.build_signals()
        self._rng = np.random.default_rng(scenario.seed)
        self._trains = {
            t.train_id: _TrainState(
                train_id=t.train_id,
                route_id=t.route_id,
                position_m=t.position_m,
                speed_mps=t.speed_mps,
                acceleration_mps2=t.acceleration_mps2,
                direction=t.direction_enum,
                length_m=t.train_length_m,
            )
            for t in scenario.trains
        }
        self._authorities = {
            t.train_id: MovementAuthority(t.train_id, t.authority_limit_m) for t in scenario.trains
        }
        self._forced_aspects: dict[str, Aspect] = {}
        self._circuit_faults: dict[str, bool] = {}
        self._pending: list[Event] = sorted(scenario.events, key=lambda e: e.at_s)

    def run(self) -> SimulationResult:
        n_steps = int(round(self.scenario.duration_s / self.scenario.dt_s))
        snapshots = []
        for step in range(n_steps + 1):
            t_s = round(step * self.scenario.dt_s, 9)
            if step > 0:
                self._integrate(self.scenario.dt_s)
            self._apply_events(t_s)
            snapshots.append(self._snapshot(t_s))
        return SimulationResult(self.scenario, tuple(snapshots))

    def _apply_events(self, t_s: float) -> None:
        while self._pending and self._pending[0].at_s <= t_s + _EPS:
            self._apply(self._pending.pop(0), t_s)

    def _apply(self, event: Event, t_s: float) -> None:
        if isinstance(event, ForceAspect):
            self._forced_aspects[event.signal_id] = event.aspect
        elif isinstance(event, TrackCircuitFault):
            self._circuit_faults[event.section_id] = event.occupied
        elif isinstance(event, ClearTrackCircuitFault):
            self._circuit_faults.pop(event.section_id, None)
        else:
            train = self._trains[event.train_id]
            if isinstance(event, SetSpeed):
                train.speed_mps = event.speed_mps
                train.acceleration_mps2 = 0.0
            elif isinstance(event, SetAcceleration):
                train.acceleration_mps2 = event.acceleration_mps2
            elif isinstance(event, TelemetryLoss):
                train.telemetry_on = False
            elif isinstance(event, TelemetryRestore):
                train.telemetry_on = True
            elif isinstance(event, InvalidTelemetry):
                train.telemetry_valid = False
            elif isinstance(event, SetAuthority):
                self._authorities[train.train_id] = MovementAuthority(
                    train.train_id, event.limit_m, issued_at_s=t_s
                )

    def _integrate(self, dt: float) -> None:
        length = self.scenario.line.length_m
        for train in self._trains.values():
            start_speed = train.speed_mps
            end_speed = max(0.0, start_speed + train.acceleration_mps2 * dt)
            if self.scenario.speed_noise_mps > 0 and end_speed > 0:
                noise = float(self._rng.normal(0.0, self.scenario.speed_noise_mps))
                end_speed = max(0.0, end_speed + noise)
            distance = (start_speed + end_speed) / 2.0 * dt
            train.position_m += int(train.direction) * distance
            train.speed_mps = end_speed
            if end_speed == 0.0 and train.acceleration_mps2 < 0:
                train.acceleration_mps2 = 0.0
            if not 0.0 <= train.position_m <= length:
                train.position_m = min(max(train.position_m, 0.0), length)
                train.speed_mps = 0.0
                train.acceleration_mps2 = 0.0
                train.status = "end_of_line"
            elif train.status == "end_of_line" and train.speed_mps == 0.0:
                continue
            elif train.speed_mps == 0.0:
                train.status = "stopped"
            else:
                train.status = "running"

    def _report(self, train: _TrainState, t_s: float) -> TrainReport:
        if train.telemetry_on or train.last_report is None:
            report = TrainReport(
                train_id=train.train_id,
                route_id=train.route_id,
                position_m=train.position_m,
                speed_mps=train.speed_mps if train.telemetry_valid else None,
                acceleration_mps2=train.acceleration_mps2,
                direction=train.direction,
                train_length_m=train.length_m,
                status=train.status,
                reported_at_s=t_s,
                true_position_m=train.position_m,
            )
            train.last_report = report
            return report
        return dataclasses.replace(train.last_report, true_position_m=train.position_m)

    def _snapshot(self, t_s: float) -> Snapshot:
        reports = tuple(self._report(self._trains[k], t_s) for k in sorted(self._trains))
        circuits = {
            s.section_id: any(span_occupies(t.tail_span(), s) for t in self._trains.values())
            for s in self.sections
        }
        circuits.update(self._circuit_faults)
        return Snapshot(
            scenario_id=self.scenario.scenario_id,
            t_s=t_s,
            trains=reports,
            sections=self.sections,
            track_circuit_occupied=circuits,
            aspects=self._aspects(circuits),
            signals=self.signals,
            authorities=dict(self._authorities),
            meta={"simulator_version": SIMULATOR_VERSION, "seed": str(self.scenario.seed)},
        )

    def _aspects(self, circuits: dict[str, bool]) -> dict[str, Aspect]:
        index = {s.section_id: i for i, s in enumerate(self.sections)}
        aspects: dict[str, Aspect] = {}
        for signal in self.signals:
            if signal.signal_id in self._forced_aspects:
                aspects[signal.signal_id] = self._forced_aspects[signal.signal_id]
                continue
            protected = index[signal.protects_section_id]
            beyond = protected + int(signal.direction)
            if circuits[signal.protects_section_id]:
                aspects[signal.signal_id] = Aspect.STOP
            elif 0 <= beyond < len(self.sections) and circuits[self.sections[beyond].section_id]:
                aspects[signal.signal_id] = Aspect.CAUTION
            else:
                aspects[signal.signal_id] = Aspect.PROCEED
        return aspects


def simulate(scenario: Scenario) -> SimulationResult:
    return Simulator(scenario).run()
