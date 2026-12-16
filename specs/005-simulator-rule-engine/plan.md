# Plan 005: Synthetic train simulator and deterministic rule engine

## Modules / files
| File | Responsibility |
|---|---|
| `simulation/model.py` | `Direction`, `Aspect`, `TrackSection`, `Signal`, `MovementAuthority`, `TrainReport`, `Snapshot`; `span_occupies` (closed train span against half-open block). |
| `simulation/scenario.py` | Pydantic `Scenario` (line, trains, discriminated events, `Expected`), validation of duplicate IDs, references and authorities; `load_scenarios`. |
| `simulation/simulator.py` | Fixed-step integration (trapezoidal distance, speed clamped at zero, no reversing), events applied after each step, frozen reports on telemetry loss, track circuits with injectable faults, automatic aspects (STOP if the protected block is occupied, CAUTION if the block beyond is). |
| `safety_rules/config.py` | `RuleConfig` thresholds from YAML. |
| `safety_rules/kinematics.py` | Stopping distance `v·t + v²/2b`; TTC (`inf` when not closing). |
| `safety_rules/rules.py` | One pure function per rule, `RuleHit`, severities, precedence and latching set. |
| `safety_rules/engine.py` | `RuleEngine.step(snapshot, ml_scores=None)`, lifecycle, `acknowledge`, `history`. |
| `safety_rules/runner.py` | `run_scenario`, `ScenarioOutcome.passed`, deterministic JSON report. |
| `scripts/run_scenarios.py` | CLI and CI gate. |

## Key conventions (ADR-0003)
- A train's head on a block boundary occupies the block it is entering; a tail exactly on a block's end does not occupy it.
- A signal is passed when the head reaches its position, judged against the aspect shown at the previous step.
- Overspeed uses the most restrictive permitted speed of every block the train occupies.
- Rules see reported state only (the control-centre view), plus track circuits and aspects.

## Test strategy
Hand-built snapshots for every rule (`tests/sim_helpers.py`), simulator unit tests, scenario parametrised tests, determinism and CLI tests.
