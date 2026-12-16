# Spec 005: Synthetic train simulator and deterministic rule engine

- **Status:** Implemented (2026-12-16)
- **Master doc refs:** §5.4, §7.5, §7.6, §8, §12, §14 (Phase 5), §16.1 (R06, R07)
- **Branch:** `feature/005-simulator-rule-engine`

## Problem / why
No public dataset gives synchronised train positions, signals and movement authorities. The operational conflict monitor therefore runs over a transparent, synthetic simulator, and its judgement comes from a deterministic, tested rule engine rather than ML. Phase 5's exit criterion is that every required scenario passes with repeatable seeds.

## Scope
### In scope
- **Simulator** (`src/railguard/simulation/`): one bidirectional line of fixed blocks with directional automatic signals, trains with head position, speed, acceleration, direction and length, movement authorities, telemetry (heartbeat and validity), track circuits and timed scenario events. SI units throughout. Every snapshot is labelled `synthetic`.
- **Scenarios** (`configs/scenarios/S01…S10`): the ten scenarios of §8.2, each with seed, simulator version and the exact set of rule IDs expected to fire, plus which stay open at the end.
- **Rule engine** (`src/railguard/safety_rules/`): occupancy conflict, head-on closing, authority overrun, authority conflict, restrictive signal pass, separation (stopping distance and TTC), occupancy mismatch, invalid telemetry, stale telemetry and overspeed. Thresholds live in `configs/safety_rules.yaml`.
- **Alert lifecycle:** open, resolved (condition cleared, history kept) and acknowledged. Signal passes latch until acknowledged.
- **ML boundary:** anomaly scores may annotate events but never decide whether an event opens or resolves.
- **CLI:** `python -m scripts.run_scenarios` prints pass or fail per scenario and exits 1 on any mismatch.

### Non-goals
- Real signalling semantics, interlocking, ATP/ETCS or any certified behaviour.
- Gradients, curvature, adhesion or detailed braking curves (all braking is one configurable deceleration).
- Passing loops or multi-track topologies.

## Requirements
- REQ-005-01: Generation and evaluation are separate modules; the simulator never imports the rule engine.
- REQ-005-02: Same scenario and seed give identical snapshots and a byte-identical JSON report.
- REQ-005-03: Stale or invalid telemetry is never treated as safe: invalid values raise `INVALID_TELEMETRY`, and a stale train's possible span grows by the maximum line speed times its heartbeat age.
- REQ-005-04: Every scenario stores its expected outcome, and a test fails when behaviour changes.
- REQ-005-05: Boundary cases are tested: exact block boundary, zero closing speed, negative or missing speed, stale timestamps, duplicate train IDs and conflicting authorities.
- REQ-005-06: Rule precedence is explicit (severity, then a fixed rule order).
- REQ-005-07: An ML score can never suppress a rule event.
- REQ-005-08: Wording stays neutral: "simulated rule conflict", never claims about real railway safety.

## Acceptance criteria
- [x] AC-01: S01 to S10 all match their expected rule sets and open-at-end sets.
- [x] AC-02: Unit tests per rule, including the REQ-005-05 boundary cases.
- [x] AC-03: Lifecycle tests: open, resolve, reopen, latch, acknowledge, and history retained (S10).
- [x] AC-04: A test proves ML annotations leave events unchanged.
- [x] AC-05: Ruff, mypy strict and pytest green; coverage at least 80% on the new modules.

## Data caveats & safety boundary
All data here is synthetic. A passing scenario suite shows the code matches the tests written for it; it does not establish railway safety integrity. Thresholds are illustrative simulation values, not safety limits.
