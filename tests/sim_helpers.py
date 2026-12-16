"""Builders for hand-made simulator snapshots used by rule tests."""

from railguard.simulation.model import (
    Aspect,
    Direction,
    MovementAuthority,
    Snapshot,
    TrainReport,
    span_occupies,
)
from railguard.simulation.scenario import LineConfig

LINE = LineConfig(n_sections=10, section_length_m=1000, default_speed_mps=30)


def report(
    train_id: str,
    position_m: float | None,
    speed_mps: float | None = 10.0,
    direction: Direction = Direction.UP,
    length_m: float = 200.0,
    reported_at_s: float = 0.0,
) -> TrainReport:
    return TrainReport(
        train_id=train_id,
        route_id="R1",
        position_m=position_m,
        speed_mps=speed_mps,
        acceleration_mps2=0.0,
        direction=direction,
        train_length_m=length_m,
        status="running",
        reported_at_s=reported_at_s,
        true_position_m=position_m if position_m is not None else 0.0,
    )


def snapshot(
    trains: list[TrainReport],
    t_s: float = 0.0,
    line: LineConfig = LINE,
    circuits: dict[str, bool] | None = None,
    aspects: dict[str, Aspect] | None = None,
    authorities: dict[str, float] | None = None,
) -> Snapshot:
    sections = line.build_sections()
    signals = line.build_signals()
    if circuits is None:
        circuits = {
            s.section_id: any(
                (span := r.span()) is not None and span_occupies(span, s) for r in trains
            )
            for s in sections
        }
    return Snapshot(
        scenario_id="SXX",
        t_s=t_s,
        trains=tuple(trains),
        sections=sections,
        track_circuit_occupied=circuits,
        aspects=aspects or {s.signal_id: Aspect.PROCEED for s in signals},
        signals=signals,
        authorities={
            tid: MovementAuthority(tid, limit) for tid, limit in (authorities or {}).items()
        },
    )
