"""Rule engine with an explicit alert lifecycle (open, resolved, acknowledged).

An event opens the first time a rule hit appears for its key, stays open while the hit
persists, and resolves at the first step without it. Latching rules (signal passes) stay
open until acknowledged. History is always retained (scenario S10).

ML anomaly scores may be attached as annotations. They are never used to decide whether an
event opens, stays open or resolves (master doc §7.5, risk R07).
"""

from collections.abc import Mapping
from dataclasses import dataclass, field, replace
from enum import StrEnum

from railguard.safety_rules.config import RuleConfig
from railguard.safety_rules.rules import (
    LATCHING_RULES,
    RULE_CHECKS,
    RULE_PRECEDENCE,
    SEVERITY_RANK,
    RuleHit,
    RuleId,
    Severity,
)
from railguard.simulation.model import SYNTHETIC_LABEL, Snapshot


class EventStatus(StrEnum):
    OPEN = "open"
    RESOLVED = "resolved"
    ACKNOWLEDGED = "acknowledged"


@dataclass(frozen=True)
class SafetyEvent:
    event_id: str
    scenario_id: str
    rule_id: RuleId
    severity: Severity
    key: tuple[str, ...]
    train_ids: tuple[str, ...]
    section_id: str | None
    signal_id: str | None
    message: str
    detected_at_s: float
    last_seen_at_s: float
    status: EventStatus = EventStatus.OPEN
    resolved_at_s: float | None = None
    acknowledged_at_s: float | None = None
    evidence: dict[str, float | str | None] = field(default_factory=dict)
    ml_annotation: dict[str, float] = field(default_factory=dict)
    data_label: str = SYNTHETIC_LABEL

    def sort_key(self) -> tuple[float, int, int, str]:
        return (
            self.detected_at_s,
            SEVERITY_RANK[self.severity],
            RULE_PRECEDENCE.index(self.rule_id),
            self.event_id,
        )

    def to_dict(self) -> dict[str, object]:
        return {
            "event_id": self.event_id,
            "scenario_id": self.scenario_id,
            "rule_id": str(self.rule_id),
            "severity": str(self.severity),
            "train_ids": list(self.train_ids),
            "section_id": self.section_id,
            "signal_id": self.signal_id,
            "message": self.message,
            "detected_at_s": self.detected_at_s,
            "last_seen_at_s": self.last_seen_at_s,
            "status": str(self.status),
            "resolved_at_s": self.resolved_at_s,
            "acknowledged_at_s": self.acknowledged_at_s,
            "evidence": {k: _round(v) for k, v in sorted(self.evidence.items())},
            "ml_annotation": {k: round(v, 6) for k, v in sorted(self.ml_annotation.items())},
            "data_label": self.data_label,
        }


def _round(value: float | str | None) -> float | str | None:
    return round(value, 6) if isinstance(value, float) else value


class RuleEngine:
    """Evaluate every rule on each snapshot and track event lifecycles."""

    def __init__(self, config: RuleConfig, rules: tuple[RuleId, ...] = RULE_PRECEDENCE) -> None:
        self.config = config
        self.rules = rules
        self._prev: Snapshot | None = None
        self._events: dict[str, SafetyEvent] = {}
        self._latest: dict[tuple[RuleId, tuple[str, ...]], str] = {}
        self._counter = 0

    @property
    def open_events(self) -> list[SafetyEvent]:
        return sorted(
            (e for e in self._events.values() if e.status is EventStatus.OPEN),
            key=SafetyEvent.sort_key,
        )

    @property
    def history(self) -> list[SafetyEvent]:
        """Every event ever opened, including resolved and acknowledged ones."""
        return sorted(self._events.values(), key=SafetyEvent.sort_key)

    def _current(self, event_key: tuple[RuleId, tuple[str, ...]]) -> SafetyEvent | None:
        event_id = self._latest.get(event_key)
        return None if event_id is None else self._events[event_id]

    def _store(self, event: SafetyEvent) -> None:
        self._events[event.event_id] = event
        self._latest[(event.rule_id, event.key)] = event.event_id

    def evaluate(self, snapshot: Snapshot) -> list[RuleHit]:
        """Pure evaluation of all rules on one snapshot (uses the previous snapshot)."""
        hits: list[RuleHit] = []
        for rule_id in self.rules:
            hits.extend(RULE_CHECKS[rule_id](snapshot, self._prev, self.config))
        return hits

    def step(
        self, snapshot: Snapshot, ml_scores: Mapping[str, float] | None = None
    ) -> list[SafetyEvent]:
        """Advance one step; return the events currently open after this snapshot."""
        hits = self.evaluate(snapshot)
        seen: set[tuple[RuleId, tuple[str, ...]]] = set()
        for hit in hits:
            event_key = (hit.rule_id, hit.key)
            seen.add(event_key)
            annotation = _annotation(hit, ml_scores)
            existing = self._current(event_key)
            if existing is None or existing.status is EventStatus.RESOLVED:
                self._store(self._new_event(snapshot, hit, annotation))
            else:
                self._store(
                    replace(existing, last_seen_at_s=snapshot.t_s, ml_annotation=annotation)
                )
        for event_key, event_id in list(self._latest.items()):
            event = self._events[event_id]
            if event_key in seen or event.status is EventStatus.RESOLVED:
                continue
            if event.rule_id in LATCHING_RULES and event.status is EventStatus.OPEN:
                continue
            self._store(replace(event, status=EventStatus.RESOLVED, resolved_at_s=snapshot.t_s))
        self._prev = snapshot
        return self.open_events

    def acknowledge(self, event_id: str, at_s: float) -> SafetyEvent:
        event = self._events[event_id]
        status = EventStatus.ACKNOWLEDGED if event.status is EventStatus.OPEN else event.status
        updated = replace(event, status=status, acknowledged_at_s=at_s)
        self._events[event_id] = updated
        return updated

    def _new_event(
        self, snapshot: Snapshot, hit: RuleHit, annotation: dict[str, float]
    ) -> SafetyEvent:
        self._counter += 1
        event = SafetyEvent(
            event_id=f"{snapshot.scenario_id}-{self._counter:04d}",
            scenario_id=snapshot.scenario_id,
            rule_id=hit.rule_id,
            severity=hit.severity,
            key=hit.key,
            train_ids=hit.train_ids,
            section_id=hit.section_id,
            signal_id=hit.signal_id,
            message=hit.message,
            detected_at_s=snapshot.t_s,
            last_seen_at_s=snapshot.t_s,
            evidence=dict(hit.evidence),
            ml_annotation=annotation,
        )
        return event


def _annotation(hit: RuleHit, ml_scores: Mapping[str, float] | None) -> dict[str, float]:
    if not ml_scores:
        return {}
    return {tid: float(ml_scores[tid]) for tid in hit.train_ids if tid in ml_scores}
