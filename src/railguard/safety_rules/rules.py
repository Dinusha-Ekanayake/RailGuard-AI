"""Individual rule checks (master doc §7.5). Each returns zero or more :class:`RuleHit`.

Rules read only the *reported* state a control centre would see, plus track circuits and
signal aspects. Stale or invalid telemetry is never treated as safe: a stale train's
possible span grows with its heartbeat age.
"""

import math
from collections.abc import Callable
from dataclasses import dataclass, field
from enum import StrEnum
from itertools import combinations

from railguard.safety_rules.config import RuleConfig
from railguard.safety_rules.kinematics import stopping_distance_m, time_to_collision_s
from railguard.simulation.model import (
    Aspect,
    Snapshot,
    TrainReport,
    sections_occupied,
    span_occupies,
)


class Severity(StrEnum):
    CRITICAL = "critical"
    HIGH = "high"
    MEDIUM = "medium"


SEVERITY_RANK = {Severity.CRITICAL: 0, Severity.HIGH: 1, Severity.MEDIUM: 2}


class RuleId(StrEnum):
    OCC_CONFLICT = "OCC_CONFLICT"
    HEAD_ON_CLOSING = "HEAD_ON_CLOSING"
    AUTH_OVERRUN = "AUTH_OVERRUN"
    AUTH_CONFLICT = "AUTH_CONFLICT"
    SIGNAL_PASS = "SIGNAL_PASS"
    SEPARATION_WARNING = "SEPARATION_WARNING"
    OCC_MISMATCH = "OCC_MISMATCH"
    INVALID_TELEMETRY = "INVALID_TELEMETRY"
    STALE_TELEMETRY = "STALE_TELEMETRY"
    OVERSPEED = "OVERSPEED"


RULE_SEVERITY: dict[RuleId, Severity] = {
    RuleId.OCC_CONFLICT: Severity.CRITICAL,
    RuleId.HEAD_ON_CLOSING: Severity.CRITICAL,
    RuleId.AUTH_OVERRUN: Severity.HIGH,
    RuleId.AUTH_CONFLICT: Severity.HIGH,
    RuleId.SIGNAL_PASS: Severity.HIGH,
    RuleId.SEPARATION_WARNING: Severity.HIGH,
    RuleId.OCC_MISMATCH: Severity.HIGH,
    RuleId.INVALID_TELEMETRY: Severity.HIGH,
    RuleId.STALE_TELEMETRY: Severity.MEDIUM,
    RuleId.OVERSPEED: Severity.MEDIUM,
}

# Explicit precedence: events are listed in this order (severity first, then this order).
RULE_PRECEDENCE: tuple[RuleId, ...] = tuple(RuleId)

# Instantaneous violations stay open until acknowledged instead of resolving by themselves.
LATCHING_RULES: frozenset[RuleId] = frozenset({RuleId.SIGNAL_PASS})


@dataclass(frozen=True)
class RuleHit:
    rule_id: RuleId
    key: tuple[str, ...]
    train_ids: tuple[str, ...]
    message: str
    section_id: str | None = None
    signal_id: str | None = None
    evidence: dict[str, float | str | None] = field(default_factory=dict)

    @property
    def severity(self) -> Severity:
        return RULE_SEVERITY[self.rule_id]


def _valid(report: TrainReport) -> bool:
    return all(
        v is not None and not math.isnan(v) and (name != "speed" or v >= 0)
        for name, v in (("position", report.position_m), ("speed", report.speed_mps))
    )


def _max_line_speed(snapshot: Snapshot) -> float:
    return max(s.permitted_speed_mps for s in snapshot.sections)


def effective_span(
    report: TrainReport, snapshot: Snapshot, config: RuleConfig
) -> tuple[float, float] | None:
    """Reported span, widened forward by ``max line speed × age`` when telemetry is stale."""
    span = report.span()
    if span is None:
        return None
    age = report.heartbeat_age_s(snapshot.t_s)
    if age <= config.stale_after_s:
        return span
    reach = _max_line_speed(snapshot) * age
    low, high = span
    return (low, high + reach) if int(report.direction) > 0 else (low - reach, high)


def check_invalid_telemetry(
    snapshot: Snapshot, _prev: Snapshot | None, _c: RuleConfig
) -> list[RuleHit]:
    return [
        RuleHit(
            RuleId.INVALID_TELEMETRY,
            (r.train_id,),
            (r.train_id,),
            f"Train {r.train_id} reports missing or invalid position or speed",
            evidence={"position_m": r.position_m, "speed_mps": r.speed_mps},
        )
        for r in snapshot.trains
        if not _valid(r)
    ]


def check_stale_telemetry(
    snapshot: Snapshot, _prev: Snapshot | None, config: RuleConfig
) -> list[RuleHit]:
    hits = []
    for r in snapshot.trains:
        age = r.heartbeat_age_s(snapshot.t_s)
        if age > config.stale_after_s:
            hits.append(
                RuleHit(
                    RuleId.STALE_TELEMETRY,
                    (r.train_id,),
                    (r.train_id,),
                    f"Train {r.train_id} telemetry is {age:.0f} s old; position uncertain",
                    evidence={"heartbeat_age_s": age, "stale_after_s": config.stale_after_s},
                )
            )
    return hits


def check_occupancy_conflict(
    snapshot: Snapshot, _prev: Snapshot | None, config: RuleConfig
) -> list[RuleHit]:
    occupants: dict[str, list[str]] = {}
    for r in snapshot.trains:
        span = effective_span(r, snapshot, config)
        if span is None:
            continue
        for section_id in sections_occupied(span, snapshot.sections):
            occupants.setdefault(section_id, []).append(r.train_id)
    hits = []
    for section_id, trains in sorted(occupants.items()):
        if len(trains) > 1:
            ids = tuple(sorted(trains))
            hits.append(
                RuleHit(
                    RuleId.OCC_CONFLICT,
                    (section_id, *ids),
                    ids,
                    f"Simulated occupancy conflict: {', '.join(ids)} in block {section_id}",
                    section_id=section_id,
                )
            )
    return hits


def check_occupancy_mismatch(
    snapshot: Snapshot, _prev: Snapshot | None, config: RuleConfig
) -> list[RuleHit]:
    spans = [
        (r.train_id, s)
        for r in snapshot.trains
        if (s := effective_span(r, snapshot, config)) is not None
    ]
    hits = []
    for section in snapshot.sections:
        explained = [tid for tid, span in spans if span_occupies(span, section)]
        circuit = snapshot.track_circuit_occupied[section.section_id]
        stale = any(
            snapshot.train(tid).heartbeat_age_s(snapshot.t_s) > config.stale_after_s
            for tid in explained
        )
        if circuit and not explained:
            reason = "track circuit occupied but no train reported there"
        elif explained and not circuit and not stale:
            reason = "train reported there but track circuit clear"
        else:
            continue
        hits.append(
            RuleHit(
                RuleId.OCC_MISMATCH,
                (section.section_id,),
                tuple(sorted(explained)),
                f"Data-integrity conflict in block {section.section_id}: {reason}",
                section_id=section.section_id,
                evidence={"track_circuit_occupied": str(circuit)},
            )
        )
    return hits


def check_authority_overrun(
    snapshot: Snapshot, _prev: Snapshot | None, _c: RuleConfig
) -> list[RuleHit]:
    hits = []
    for r in snapshot.trains:
        authority = snapshot.authorities.get(r.train_id)
        if authority is None or r.position_m is None:
            continue
        beyond = (r.position_m - authority.limit_m) * int(r.direction)
        if beyond > 0:
            hits.append(
                RuleHit(
                    RuleId.AUTH_OVERRUN,
                    (r.train_id,),
                    (r.train_id,),
                    f"Train {r.train_id} is {beyond:.0f} m beyond its simulated authority",
                    evidence={"position_m": r.position_m, "limit_m": authority.limit_m},
                )
            )
    return hits


def _authority_region(report: TrainReport, snapshot: Snapshot) -> tuple[float, float] | None:
    authority = snapshot.authorities.get(report.train_id)
    if authority is None or report.position_m is None:
        return None
    return (min(report.position_m, authority.limit_m), max(report.position_m, authority.limit_m))


def _overlap(a: tuple[float, float], b: tuple[float, float]) -> bool:
    return max(a[0], b[0]) < min(a[1], b[1])


def check_authority_conflict(
    snapshot: Snapshot, _prev: Snapshot | None, config: RuleConfig
) -> list[RuleHit]:
    """Two authorities overlap, or an authority reaches into another train's span."""
    hits = []
    for a, b in combinations(snapshot.trains, 2):
        region_a, region_b = _authority_region(a, snapshot), _authority_region(b, snapshot)
        span_a, span_b = effective_span(a, snapshot, config), effective_span(b, snapshot, config)
        conflicts = (
            (region_a is not None and region_b is not None and _overlap(region_a, region_b))
            or (region_a is not None and span_b is not None and _overlap(region_a, span_b))
            or (region_b is not None and span_a is not None and _overlap(region_b, span_a))
        )
        if conflicts:
            ids = tuple(sorted((a.train_id, b.train_id)))
            hits.append(
                RuleHit(
                    RuleId.AUTH_CONFLICT,
                    ids,
                    ids,
                    f"Conflicting simulated authorities for {ids[0]} and {ids[1]}",
                )
            )
    return hits


def check_signal_pass(snapshot: Snapshot, prev: Snapshot | None, _c: RuleConfig) -> list[RuleHit]:
    """A head crossed a signal facing its direction that showed STOP at the previous step."""
    if prev is None:
        return []
    hits = []
    for r in snapshot.trains:
        try:
            before = prev.train(r.train_id)
        except KeyError:
            continue
        if r.position_m is None or before.position_m is None:
            continue
        sign = int(r.direction)
        for signal in snapshot.signals:
            if signal.direction != r.direction:
                continue
            crossed = (
                (before.position_m - signal.position_m) * sign
                < 0
                <= (r.position_m - signal.position_m) * sign
            )
            if crossed and prev.aspects.get(signal.signal_id) is Aspect.STOP:
                hits.append(
                    RuleHit(
                        RuleId.SIGNAL_PASS,
                        (signal.signal_id, r.train_id),
                        (r.train_id,),
                        f"Train {r.train_id} passed simulated signal {signal.signal_id} at stop",
                        section_id=signal.protects_section_id,
                        signal_id=signal.signal_id,
                        evidence={"signal_position_m": signal.position_m},
                    )
                )
    return hits


def check_overspeed(
    snapshot: Snapshot, _prev: Snapshot | None, config: RuleConfig
) -> list[RuleHit]:
    """Speed above the lowest permitted speed of any block the train occupies."""
    hits = []
    for r in snapshot.trains:
        span = r.span()
        if span is None or r.speed_mps is None or math.isnan(r.speed_mps):
            continue
        limits = [
            (s.permitted_speed_mps, s.section_id)
            for s in snapshot.sections
            if span_occupies(span, s)
        ]
        if not limits:
            continue
        limit, section_id = min(limits)
        if r.speed_mps > limit + config.overspeed_tolerance_mps:
            hits.append(
                RuleHit(
                    RuleId.OVERSPEED,
                    (r.train_id,),
                    (r.train_id,),
                    f"Train {r.train_id} at {r.speed_mps:.1f} m/s exceeds {limit:.1f} m/s",
                    section_id=section_id,
                    evidence={"speed_mps": r.speed_mps, "permitted_speed_mps": limit},
                )
            )
    return hits


def _kinematic(report: TrainReport) -> bool:
    return _valid(report)


def check_separation(
    snapshot: Snapshot, _prev: Snapshot | None, config: RuleConfig
) -> list[RuleHit]:
    """Same-direction pairs: follower stopping distance and TTC against the leader's tail."""
    hits = []
    for direction in {int(r.direction) for r in snapshot.trains}:
        group = sorted(
            (r for r in snapshot.trains if int(r.direction) == direction and _kinematic(r)),
            key=lambda r: (r.position_m or 0.0) * direction,
        )
        for follower, leader in zip(group, group[1:], strict=False):
            assert follower.position_m is not None and leader.position_m is not None
            assert follower.speed_mps is not None and leader.speed_mps is not None
            leader_tail = leader.position_m - direction * leader.train_length_m
            gap = (leader_tail - follower.position_m) * direction
            stopping = stopping_distance_m(
                follower.speed_mps, config.reaction_time_s, config.braking_decel_mps2
            )
            ttc = time_to_collision_s(gap, follower.speed_mps - leader.speed_mps)
            margin = gap - stopping
            if margin < config.min_separation_margin_m or ttc < config.ttc_warning_s:
                ids = (follower.train_id, leader.train_id)
                hits.append(
                    RuleHit(
                        RuleId.SEPARATION_WARNING,
                        ids,
                        ids,
                        f"Simulated separation warning: {ids[0]} is {gap:.0f} m behind {ids[1]}",
                        evidence={
                            "gap_m": gap,
                            "follower_stopping_distance_m": stopping,
                            "margin_m": margin,
                            "ttc_s": None if math.isinf(ttc) else ttc,
                            "reaction_time_s": config.reaction_time_s,
                            "braking_decel_mps2": config.braking_decel_mps2,
                            "min_separation_margin_m": config.min_separation_margin_m,
                            "ttc_warning_s": config.ttc_warning_s,
                        },
                    )
                )
    return hits


def check_head_on(snapshot: Snapshot, _prev: Snapshot | None, config: RuleConfig) -> list[RuleHit]:
    """Opposing trains whose heads approach each other on the same line."""
    hits = []
    ups = [r for r in snapshot.trains if int(r.direction) > 0 and _kinematic(r)]
    downs = [r for r in snapshot.trains if int(r.direction) < 0 and _kinematic(r)]
    for up in ups:
        for down in downs:
            assert up.position_m is not None and down.position_m is not None
            assert up.speed_mps is not None and down.speed_mps is not None
            gap = down.position_m - up.position_m
            if gap < 0:
                continue  # heads already past each other: occupancy rules apply
            closing = up.speed_mps + down.speed_mps
            ttc = time_to_collision_s(gap, closing)
            stopping = sum(
                stopping_distance_m(v, config.reaction_time_s, config.braking_decel_mps2)
                for v in (up.speed_mps, down.speed_mps)
            )
            margin = gap - stopping
            if closing > 0 and (
                margin < config.min_separation_margin_m or ttc < config.head_on_ttc_s
            ):
                ids = tuple(sorted((up.train_id, down.train_id)))
                hits.append(
                    RuleHit(
                        RuleId.HEAD_ON_CLOSING,
                        ids,
                        ids,
                        f"Simulated head-on approach: {ids[0]} and {ids[1]} {gap:.0f} m apart",
                        evidence={
                            "gap_m": gap,
                            "closing_speed_mps": closing,
                            "ttc_s": ttc,
                            "combined_stopping_distance_m": stopping,
                            "head_on_ttc_s": config.head_on_ttc_s,
                        },
                    )
                )
    return hits


Check = Callable[[Snapshot, Snapshot | None, RuleConfig], list[RuleHit]]

RULE_CHECKS: dict[RuleId, Check] = {
    RuleId.OCC_CONFLICT: check_occupancy_conflict,
    RuleId.HEAD_ON_CLOSING: check_head_on,
    RuleId.AUTH_OVERRUN: check_authority_overrun,
    RuleId.AUTH_CONFLICT: check_authority_conflict,
    RuleId.SIGNAL_PASS: check_signal_pass,
    RuleId.SEPARATION_WARNING: check_separation,
    RuleId.OCC_MISMATCH: check_occupancy_mismatch,
    RuleId.INVALID_TELEMETRY: check_invalid_telemetry,
    RuleId.STALE_TELEMETRY: check_stale_telemetry,
    RuleId.OVERSPEED: check_overspeed,
}
