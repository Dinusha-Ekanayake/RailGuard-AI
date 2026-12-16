"""Scenario configuration: line layout, trains, timed events and expected rule outcomes.

Scenarios are plain YAML files validated with Pydantic. Generation (this module and
``simulator``) is kept separate from evaluation (``railguard.safety_rules``).
"""

from collections.abc import Iterable
from pathlib import Path
from typing import Annotated, Literal

import yaml
from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from railguard.simulation.model import Aspect, Direction, Signal, TrackSection

SIMULATOR_VERSION = "1.0.0"


class _Strict(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)


class SpeedZone(_Strict):
    """Override the permitted speed of sections ``from_index`` to ``to_index`` (inclusive)."""

    from_index: int = Field(ge=0)
    to_index: int = Field(ge=0)
    permitted_speed_mps: float = Field(gt=0)


class LineConfig(_Strict):
    """A single bidirectional line split into equal fixed blocks, with automatic signals."""

    n_sections: int = Field(ge=1, le=500)
    section_length_m: float = Field(gt=0)
    default_speed_mps: float = Field(gt=0)
    speed_zones: tuple[SpeedZone, ...] = ()

    def build_sections(self) -> tuple[TrackSection, ...]:
        speeds = [self.default_speed_mps] * self.n_sections
        for zone in self.speed_zones:
            if zone.to_index >= self.n_sections or zone.from_index > zone.to_index:
                raise ValueError("speed zone outside the line")
            for i in range(zone.from_index, zone.to_index + 1):
                speeds[i] = zone.permitted_speed_mps
        return tuple(
            TrackSection(
                section_id=section_id(i),
                start_m=i * self.section_length_m,
                end_m=(i + 1) * self.section_length_m,
                permitted_speed_mps=speeds[i],
            )
            for i in range(self.n_sections)
        )

    def build_signals(self) -> tuple[Signal, ...]:
        """One signal per direction at every internal block boundary.

        The UP signal at boundary ``i`` protects section ``i``; the DOWN signal protects
        section ``i - 1``.
        """
        signals: list[Signal] = []
        for i in range(1, self.n_sections):
            pos = i * self.section_length_m
            signals.append(Signal(signal_id(Direction.UP, i), pos, Direction.UP, section_id(i)))
            signals.append(
                Signal(signal_id(Direction.DOWN, i), pos, Direction.DOWN, section_id(i - 1))
            )
        return tuple(signals)

    @property
    def length_m(self) -> float:
        return self.n_sections * self.section_length_m


def section_id(index: int) -> str:
    return f"B{index:03d}"


def signal_id(direction: Direction, boundary: int) -> str:
    return f"SIG-{'U' if direction is Direction.UP else 'D'}{boundary:03d}"


class TrainConfig(_Strict):
    train_id: str = Field(min_length=1)
    route_id: str = "R1"
    position_m: float
    speed_mps: float = Field(ge=0)
    acceleration_mps2: float = 0.0
    direction: Literal["up", "down"]
    train_length_m: float = Field(gt=0)
    authority_limit_m: float

    @property
    def direction_enum(self) -> Direction:
        return Direction.UP if self.direction == "up" else Direction.DOWN

    @model_validator(mode="after")
    def _authority_ahead(self) -> "TrainConfig":
        ahead = (self.authority_limit_m - self.position_m) * int(self.direction_enum)
        if ahead < 0:
            raise ValueError(f"train {self.train_id}: authority limit is behind the train")
        return self


class SetSpeed(_Strict):
    kind: Literal["set_speed"]
    at_s: float = Field(ge=0)
    train_id: str
    speed_mps: float = Field(ge=0)


class SetAcceleration(_Strict):
    """Accelerate or brake; speed is clamped at zero and never reverses direction."""

    kind: Literal["set_acceleration"]
    at_s: float = Field(ge=0)
    train_id: str
    acceleration_mps2: float


class TelemetryLoss(_Strict):
    """Stop position reports from ``train_id`` (heartbeat stops)."""

    kind: Literal["telemetry_loss"]
    at_s: float = Field(ge=0)
    train_id: str


class TelemetryRestore(_Strict):
    kind: Literal["telemetry_restore"]
    at_s: float = Field(ge=0)
    train_id: str


class InvalidTelemetry(_Strict):
    """Make a train's reported speed missing (``null``) from ``at_s`` onwards."""

    kind: Literal["invalid_telemetry"]
    at_s: float = Field(ge=0)
    train_id: str


class ForceAspect(_Strict):
    """Hold a signal at a fixed aspect (for example STOP because no route is set)."""

    kind: Literal["force_aspect"]
    at_s: float = Field(ge=0)
    signal_id: str
    aspect: Aspect


class TrackCircuitFault(_Strict):
    """Force a section's track circuit to report ``occupied`` regardless of trains."""

    kind: Literal["track_circuit_fault"]
    at_s: float = Field(ge=0)
    section_id: str
    occupied: bool


class ClearTrackCircuitFault(_Strict):
    kind: Literal["clear_track_circuit_fault"]
    at_s: float = Field(ge=0)
    section_id: str


class SetAuthority(_Strict):
    kind: Literal["set_authority"]
    at_s: float = Field(ge=0)
    train_id: str
    limit_m: float


Event = Annotated[
    SetSpeed
    | SetAcceleration
    | TelemetryLoss
    | TelemetryRestore
    | InvalidTelemetry
    | ForceAspect
    | TrackCircuitFault
    | ClearTrackCircuitFault
    | SetAuthority,
    Field(discriminator="kind"),
]


class Expected(_Strict):
    """Expected rule-engine output. ``rules`` is the exact set of rule IDs that must fire."""

    rules: frozenset[str]
    open_at_end: frozenset[str] | None = None


class Scenario(_Strict):
    scenario_id: str = Field(pattern=r"^S\d{2}$")
    name: str
    scenario_type: str
    description: str
    seed: int = 0
    speed_noise_mps: float = Field(default=0.0, ge=0)
    dt_s: float = Field(default=1.0, gt=0)
    duration_s: float = Field(gt=0)
    line: LineConfig
    trains: tuple[TrainConfig, ...] = Field(min_length=1)
    events: tuple[Event, ...] = ()
    expected: Expected

    @field_validator("trains")
    @classmethod
    def _unique_trains(cls, trains: tuple[TrainConfig, ...]) -> tuple[TrainConfig, ...]:
        ids = [t.train_id for t in trains]
        duplicates = sorted({i for i in ids if ids.count(i) > 1})
        if duplicates:
            raise ValueError(f"duplicate train IDs: {duplicates}")
        return trains

    @model_validator(mode="after")
    def _references_exist(self) -> "Scenario":
        train_ids = {t.train_id for t in self.trains}
        sections = {s.section_id for s in self.line.build_sections()}
        signals = {s.signal_id for s in self.line.build_signals()}
        for t in self.trains:
            if not 0 <= t.position_m <= self.line.length_m:
                raise ValueError(f"train {t.train_id} starts outside the line")
        for event in self.events:
            if isinstance(event, ForceAspect):
                if event.signal_id not in signals:
                    raise ValueError(f"unknown signal {event.signal_id}")
            elif isinstance(event, TrackCircuitFault | ClearTrackCircuitFault):
                if event.section_id not in sections:
                    raise ValueError(f"unknown section {event.section_id}")
            elif event.train_id not in train_ids:
                raise ValueError(f"unknown train {event.train_id}")
            if event.at_s > self.duration_s:
                raise ValueError(f"event at {event.at_s}s is after the scenario ends")
        return self


def load_scenario(path: str | Path) -> Scenario:
    with Path(path).open(encoding="utf-8") as handle:
        return Scenario.model_validate(yaml.safe_load(handle))


def load_scenarios(directory: str | Path) -> list[Scenario]:
    """Load every ``S*.yaml`` in ``directory`` sorted by scenario ID; IDs must be unique."""
    scenarios = [load_scenario(p) for p in sorted(Path(directory).glob("S*.yaml"))]
    _check_unique(s.scenario_id for s in scenarios)
    return sorted(scenarios, key=lambda s: s.scenario_id)


def _check_unique(ids: Iterable[str]) -> None:
    seen: set[str] = set()
    for scenario_id in ids:
        if scenario_id in seen:
            raise ValueError(f"duplicate scenario ID {scenario_id}")
        seen.add(scenario_id)
