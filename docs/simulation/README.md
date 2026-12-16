# Synthetic scenario catalogue (spec 005)

All records here are **synthetic**. A passing scenario shows the rule engine matches the tests written for it; it says nothing about real railway safety.

Run: `python -m scripts.run_scenarios --out docs/simulation/scenario-report.json`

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

Thresholds: `configs/safety_rules.yaml` (5 s reaction, 0.7 m/s² braking, 200 m margin, 120 s TTC, 180 s head-on TTC, 10 s staleness).
