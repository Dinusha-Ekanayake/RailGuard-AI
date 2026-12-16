# Risk register

From master doc §16.1. Status: Open, Mitigating or Closed.

| ID | Risk | Mitigation | Status |
|---|---|---|---|
| R01 | Sparse or incomplete failure labels (MetroPT-3) | Anomaly detection, event-level evaluation, explicit uncertainty | Open |
| R02 | Time leakage | Chronological and event-aware splits; tests check that rolling features use no future data | Open |
| R03 | Vibration anomaly misread as a track defect | Neutral wording; no defect claims without inspection labels; every EXP-003 output says scores are not defects and carries a location confidence (spec 003); the dashboard wording is scanned for defect claims (spec 007) | Mitigating |
| R04 | FRA post-event leakage | Every Form 54 field has a role; post-event fields are labelled and a test keeps them out of the context set (spec 004) | Mitigating |
| R05 | Historical data bias | Caveats on threshold, denominator and nominal dollars are written into every FRA summary (spec 004) | Mitigating |
| R06 | Synthetic data mistaken for real | `synthetic` flag in the DB, UI and exports; every simulator snapshot and rule event carries `data_label: synthetic` (spec 005); every API table and response that can hold either carries `data_label`, and every response has a notice header (spec 006); the dashboard shows a data label on every record and a prototype notice on every page (spec 007) | Mitigating |
| R07 | ML mistaken for safety authority | Separate rule engine; ML scores are annotations only and a test proves they cannot suppress events (spec 005); disclaimer | Mitigating |
| R08 | Scope expansion | Finish the equipment anomaly vertical slice first | Open |
| R09 | Large data accidentally committed | `.gitignore` plus CI check that rejects files over 5 MB | Mitigating |
| R10 | MetroPT-3 failure table is unreliable (duplicate "#1", event 2 maintenance date before the failure, approximate times, unknown timezone) | Labels use only window timestamps; corrections noted in `configs/metropt3_failure_windows.yaml`; pre-event horizon is configurable; results reported as event counts | Mitigating |
| R11 | `Oil_level` contradicts its description (active 90% of the time, though it should mean low oil) | Never base a conclusion on it alone; report results with and without it in spec 002; ask the dataset authors | Open |
| R12 | Long data gaps (160 over 1 h) hide behaviour and distort time-based rates | Segment at gaps over 60 s, no interpolation (ADR-0002); rates use operating hours excluding gaps | Mitigating |
