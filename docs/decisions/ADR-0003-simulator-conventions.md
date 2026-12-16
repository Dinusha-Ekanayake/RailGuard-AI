# ADR-0003: Simulator and rule-engine conventions

- **Status:** Accepted
- **Date:** 2026-12-16

## Context
The rule engine must give the same answer every time and be easy to reason about at edge cases (master doc §8.3). Several geometric and timing choices are otherwise ambiguous.

## Decision
- One bidirectional line of equal fixed blocks, half-open `[start, end)`. Directional automatic signals sit on every internal boundary.
- A train occupies a block when its closed span `[low, high]` satisfies `low < end` and `high ≥ start`. A head exactly on a boundary therefore occupies the block it is entering (conservative); a tail exactly on a block's end has left it.
- Fixed time step (default 1 s). Events at time *t* take effect after integration to *t*, so a telemetry loss "at 3 s" means the last report is from 2 s.
- Rules read reported positions, not true ones. A stale report's possible span widens forward by the line's maximum permitted speed times the heartbeat age.
- Signal passes are judged against the aspect at the previous step and latch until acknowledged. Every other event resolves at the first step without its condition.
- Precedence is severity (critical, high, medium), then a fixed rule order. ML scores are annotations only.

## Alternatives considered
- Moving-block separation only: hides the signal and block semantics the master doc asks to show.
- Letting rules read true positions: would hide stale-telemetry risk, which is exactly what S07 tests.

## Consequences
A train touching a boundary can be in two blocks at once, which raises conservative occupancy events. Scenario expectations are exact rule sets, so any change in behaviour fails CI until the expectation is reviewed.
