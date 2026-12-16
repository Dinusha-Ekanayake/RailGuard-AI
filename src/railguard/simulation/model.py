"""Core simulator objects (master doc §8.1). Every record is synthetic.

Units are SI throughout: metres, seconds, metres per second and metres per second squared.
Positions are measured along one line. A train's ``position_m`` is its head (front) position;
its tail is ``train_length_m`` behind the head, against the direction of travel.
"""

from dataclasses import dataclass, field
from enum import IntEnum, StrEnum

SYNTHETIC_LABEL = "synthetic"


class Direction(IntEnum):
    """Travel direction along the line: ``UP`` increases position, ``DOWN`` decreases it."""

    UP = 1
    DOWN = -1


class Aspect(StrEnum):
    """Simulated signal aspect. These are simulation states, not real signalling semantics."""

    PROCEED = "proceed"
    CAUTION = "caution"
    STOP = "stop"


@dataclass(frozen=True)
class TrackSection:
    """An exclusive block ``[start_m, end_m)`` with a permitted speed."""

    section_id: str
    start_m: float
    end_m: float
    permitted_speed_mps: float

    def __post_init__(self) -> None:
        if self.end_m <= self.start_m:
            raise ValueError(f"section {self.section_id}: end_m must exceed start_m")
        if self.permitted_speed_mps <= 0:
            raise ValueError(f"section {self.section_id}: permitted speed must be positive")


@dataclass(frozen=True)
class Signal:
    """A directional signal at ``position_m`` protecting ``protects_section_id``.

    A train travelling in ``direction`` passes the signal when its head crosses
    ``position_m``. ``auto`` signals take their aspect from track-circuit occupancy.
    """

    signal_id: str
    position_m: float
    direction: Direction
    protects_section_id: str
    auto: bool = True


@dataclass(frozen=True)
class MovementAuthority:
    """Simulated permission for ``train_id`` to travel up to ``limit_m`` in its direction."""

    train_id: str
    limit_m: float
    issued_at_s: float = 0.0
    source: str = "scenario"


@dataclass(frozen=True)
class TrainReport:
    """What the simulated control centre sees for one train at one time step.

    ``speed_mps`` and ``position_m`` may be ``None`` when telemetry is invalid; rules must
    raise an event in that case rather than treat the train as safe.
    """

    train_id: str
    route_id: str
    position_m: float | None
    speed_mps: float | None
    acceleration_mps2: float
    direction: Direction
    train_length_m: float
    status: str
    reported_at_s: float
    true_position_m: float

    def heartbeat_age_s(self, now_s: float) -> float:
        return now_s - self.reported_at_s

    def span(self, position_m: float | None = None) -> tuple[float, float] | None:
        """Return ``(low, high)`` of the occupied span using ``position_m`` or the report."""
        head = self.position_m if position_m is None else position_m
        if head is None:
            return None
        tail = head - int(self.direction) * self.train_length_m
        return (min(head, tail), max(head, tail))


@dataclass(frozen=True)
class Snapshot:
    """The full simulated state at time ``t_s`` (seconds from scenario start)."""

    scenario_id: str
    t_s: float
    trains: tuple[TrainReport, ...]
    sections: tuple[TrackSection, ...]
    track_circuit_occupied: dict[str, bool]
    aspects: dict[str, Aspect]
    signals: tuple[Signal, ...]
    authorities: dict[str, MovementAuthority]
    data_label: str = SYNTHETIC_LABEL
    meta: dict[str, str] = field(default_factory=dict)

    def train(self, train_id: str) -> TrainReport:
        for report in self.trains:
            if report.train_id == train_id:
                return report
        raise KeyError(train_id)

    def section(self, section_id: str) -> TrackSection:
        for section in self.sections:
            if section.section_id == section_id:
                return section
        raise KeyError(section_id)


def span_occupies(span: tuple[float, float], section: TrackSection) -> bool:
    """True when a closed span ``[low, high]`` touches the half-open section ``[start, end)``.

    A head exactly on a boundary occupies the section it is entering; a tail exactly on the
    section's end does not occupy it. This is a deliberate, conservative convention.
    """
    low, high = span
    return low < section.end_m and high >= section.start_m


def sections_occupied(span: tuple[float, float], sections: tuple[TrackSection, ...]) -> list[str]:
    return [s.section_id for s in sections if span_occupies(span, s)]
