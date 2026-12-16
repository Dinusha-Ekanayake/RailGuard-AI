# Tasks 005: Synthetic train simulator and deterministic rule engine

| ID | Task | Test | Risk | Status |
|---|---|---|---|---|
| T-005-01 | Core objects and span convention | boundary and direction tests | high | [x] |
| T-005-02 | Scenario schema and loader | duplicate IDs, bad references, authority behind train | low | [x] |
| T-005-03 | Simulator stepping, telemetry, circuits, aspects | kinematics, freeze, faults, aspects, seeds | high | [x] |
| T-005-04 | Kinematics helpers | stopping distance, TTC edge cases | low | [x] |
| T-005-05 | Ten rule checks | per-rule tests including REQ-005-05 boundaries | high | [x] |
| T-005-06 | Rule engine lifecycle and ML boundary | open, resolve, reopen, latch, ack, ML cannot suppress | high | [x] |
| T-005-07 | Scenarios S01 to S10 with expected outcomes | parametrised pass test, byte-identical report | high | [x] |
| T-005-08 | `scripts/run_scenarios.py` and report | CLI pass and failure exit code | low | [x] |
| T-005-09 | ADR-0003, scenario catalogue, DEVLOG, CHANGELOG | review | low | [x] |
