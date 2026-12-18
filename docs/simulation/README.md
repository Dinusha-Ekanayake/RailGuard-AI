# Synthetic scenario catalogue (spec 005)

All records here are **synthetic**. A passing scenario shows the rule engine matches the tests written for it; it says nothing about real railway safety.

The simulator models one bidirectional line split into fixed blocks with automatic signals. Trains move in one-second steps and report their position to a simulated control centre. The rule engine reads only what that control centre would see (reported positions, track circuits and signal aspects) and opens a safety event whenever one of ten rules is broken. Conventions are recorded in [ADR-0003](../decisions/ADR-0003-simulator-conventions.md).

Code: `src/railguard/simulation` (scenario schema and simulator) and `src/railguard/safety_rules` (rules, engine and runner).

## Run the scenarios

```bash
python -m scripts.run_scenarios                                        # print PASS or FAIL per scenario
python -m scripts.run_scenarios --out docs/simulation/scenario-report.json
```

The command exits with status 1 when any scenario's rules differ from its `expected` block, so CI fails if rule behaviour changes. [scenario-report.json](scenario-report.json) is the committed result. Through the API, `POST /api/simulator/scenarios/{id}/run` stores a run and `/api/stream` replays one live (see the [API guide](../api/README.md)).

## Scenario catalogue


| ID | Scenario | Setup | Rules that fire | Open at end |
|---|---|---|---|---|
| S01 | Normal operation | Two up trains 5.8 km apart at 20 m/s | none | none |
| S02 | Following train closes gap | T1 at 25 m/s behind T2 at 10 m/s | SEPARATION_WARNING (TTC below 120 s at 101 s) | yes |
| S03 | Same-block conflict | Two stationary trains in B005 | OCC_CONFLICT | yes |
| S04 | Authority overrun | T1 runs past its 3000 m authority | AUTH_OVERRUN at 67 s | yes |
| S05 | Restrictive signal pass | SIG-U004 held at stop, T1 passes it | SIGNAL_PASS at 75 s (latched) | yes |
| S06 | Overspeed | 25 m/s through a 15 m/s restriction | OVERSPEED from 80 s to 168 s | no |
| S07 | Stale telemetry | T1 stops reporting at 30 s | STALE_TELEMETRY from 40 s | yes |
| S08 | Occupancy mismatch | B004 track circuit stuck clear | OCC_MISMATCH from 100 s to 160 s | no |
| S09 | Head-on approach | Opposing trains at 30 m/s with overlapping authorities | AUTH_CONFLICT, HEAD_ON_CLOSING | yes |
| S10 | Recovery | Follower brakes after a separation warning | SEPARATION_WARNING from 61 s to 74 s, kept in history | no |

## The model

- **Line:** `n_sections` equal blocks named `B000`, `B001`, and so on, each with a permitted speed. Positions are metres from the start of the line; `up` trains move towards higher positions and `down` trains towards lower ones.
- **Signals:** one per direction at every internal block boundary, named `SIG-U001` (up) and `SIG-D001` (down) for boundary 1. The up signal at boundary *i* protects block *i*; the down signal protects block *i* − 1.
- **Aspects:** a signal shows `stop` when its protected block's track circuit is occupied, `caution` when the next block beyond is occupied, and `proceed` otherwise, unless a `force_aspect` event holds it.
- **Trains:** a train's head is at `position_m` and its tail `train_length_m` behind it. Each train has a movement authority, a position it may not pass.
- **Reports:** each step a train reports position and speed with a timestamp. `telemetry_loss` stops the reports, and the last report then ages; `invalid_telemetry` makes the reported speed missing.
- **Track circuits:** a block reads occupied when any train's true span overlaps it, unless a `track_circuit_fault` forces its reading.

## Rules

Thresholds come from [configs/safety_rules.yaml](../../configs/safety_rules.yaml): 5 s reaction time, 0.7 m/s² braking, 200 m separation margin, 120 s same-direction time to collision, 180 s head-on time to collision, 0.5 m/s overspeed tolerance and 10 s staleness. They are illustrative simulation values, not railway safety limits.

| Rule | Severity | Raised when |
|---|---|---|
| `OCC_CONFLICT` | critical | two trains occupy the same block |
| `HEAD_ON_CLOSING` | critical | opposing trains approach each other and their gap is within their combined stopping distance plus the margin, or their time to collision is under 180 s |
| `AUTH_OVERRUN` | high | a train's head is beyond its movement authority |
| `AUTH_CONFLICT` | high | two authorities overlap, or one reaches into another train's span |
| `SIGNAL_PASS` | high | a train's head crosses a signal for its direction that showed `stop` at the previous step |
| `SEPARATION_WARNING` | high | a follower's gap to the leader's tail is less than its stopping distance plus the margin, or its time to collision is under 120 s |
| `OCC_MISMATCH` | high | a track circuit reads occupied with no train reported there, or a train with a current report is in a block whose circuit reads clear |
| `INVALID_TELEMETRY` | high | a train's reported position or speed is missing or not a number, or its speed is negative |
| `STALE_TELEMETRY` | medium | a train's last report is more than 10 s old |
| `OVERSPEED` | medium | a train is faster than the lowest permitted speed of any block it occupies, plus the tolerance |

Stale or invalid data is never treated as safe. When a train's report is stale, its possible span is widened forward by the line's maximum speed multiplied by the report's age, so occupancy and authority rules still see where it could be.

### Event lifecycle

- An event **opens** the first time a rule is broken for a given key (for example a pair of trains, a block or a signal and train).
- It stays open while the rule keeps firing, updating `last_seen_at_s`.
- It **resolves** at the first step where the rule no longer fires, and the event is kept in the history.
- `SIGNAL_PASS` latches: it stays open until someone acknowledges it, because the violation is a single moment.
- If the same rule fires again after resolving, a new event opens.

Events are ordered by detection time, then severity (critical first), then the rule order in the table. ML anomaly scores can be attached as annotations but never open, hold or resolve an event.

When a run is stored through the API, each event also becomes an alert with `source_type` `safety_rule`, which follows the alert lifecycle (open, acknowledged, resolved) described in the [architecture guide](../architecture/README.md#alert-lifecycle).

## Scenario file format

Each scenario is one YAML file in `configs/scenarios/`, validated strictly (unknown keys are errors). Example, from `S05_restrictive_signal_pass.yaml`:

```yaml
scenario_id: S05
name: Restrictive signal pass
scenario_type: signal
description: Signal SIG-U004 is held at stop (no route set) and T1 passes it at 20 m/s.
seed: 5
duration_s: 100
line:
  n_sections: 20
  section_length_m: 1000
  default_speed_mps: 30
trains:
  - {train_id: T1, position_m: 2500, speed_mps: 20, direction: up, train_length_m: 200, authority_limit_m: 9000}
events:
  - {kind: force_aspect, at_s: 0, signal_id: SIG-U004, aspect: stop}
expected:
  rules: [SIGNAL_PASS]
  open_at_end: [SIGNAL_PASS]
```

| Key | Required | Meaning |
|---|---|---|
| `scenario_id` | yes | `S` and two digits, unique |
| `name`, `scenario_type`, `description` | yes | shown in the API and dashboard |
| `seed` | no (0) | random seed for speed noise |
| `speed_noise_mps` | no (0) | standard deviation of random speed noise per step |
| `dt_s` | no (1) | step length in seconds |
| `duration_s` | yes | how long to simulate |
| `line.n_sections` | yes | number of blocks, 1 to 500 |
| `line.section_length_m` | yes | block length |
| `line.default_speed_mps` | yes | permitted speed of every block |
| `line.speed_zones` | no | list of `{from_index, to_index, permitted_speed_mps}` that override blocks (inclusive) |
| `trains` | yes | at least one train: `train_id`, `position_m`, `speed_mps`, `direction` (`up` or `down`), `train_length_m`, `authority_limit_m`, and optionally `acceleration_mps2` (0) and `route_id` (`R1`) |
| `events` | no | timed changes, listed below |
| `expected.rules` | yes | the exact set of rule ids that must fire during the run |
| `expected.open_at_end` | no | rule ids that must still be open at the end |

Event kinds, each with `kind` and `at_s`:

| `kind` | Other fields | Effect |
|---|---|---|
| `set_speed` | `train_id`, `speed_mps` | sets the speed at once |
| `set_acceleration` | `train_id`, `acceleration_mps2` | accelerates or brakes; speed stops at zero |
| `telemetry_loss` | `train_id` | the train stops reporting |
| `telemetry_restore` | `train_id` | reports resume |
| `invalid_telemetry` | `train_id` | the reported speed becomes missing from then on |
| `force_aspect` | `signal_id`, `aspect` (`proceed`, `caution` or `stop`) | holds a signal at that aspect |
| `track_circuit_fault` | `section_id`, `occupied` | forces a block's track circuit reading |
| `clear_track_circuit_fault` | `section_id` | removes the forced reading |
| `set_authority` | `train_id`, `limit_m` | moves the train's movement authority |

The loader rejects a scenario with duplicate train ids, a train outside the line, an authority behind its train, an event that refers to an unknown train, signal or block, or an event after `duration_s`.

## Add a scenario

1. Copy the closest scenario to `configs/scenarios/S11_<short_name>.yaml` and give it a new `scenario_id`.
2. Set up the line, trains and events, and write in `expected` the rules you intend to fire.
3. Run `python -m scripts.run_scenarios`. If it fails, either the scenario does not do what you meant or a rule behaves unexpectedly; the output lists the missing and unexpected rules.
4. Regenerate the report with `--out docs/simulation/scenario-report.json` and add a row to the catalogue above.
5. Several tests and the demo seed expect ten scenarios (`tests/test_api.py`, `tests/test_seed_db.py`). Update those counts, then run `python -m scripts.export_api_fixtures` so the dashboard fixtures match.
