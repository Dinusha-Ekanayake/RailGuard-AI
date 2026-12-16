# Tasks 003: Track vibration quality, features and unsupervised anomaly scoring

| ID | Task | Test | Risk | Status |
|---|---|---|---|---|
| T-003-01 | Alias-based loader and timestamp parsing | aliases, units, overrides, checksum | high | [x] |
| T-003-02 | Quality report and GPS checks | gaps, duplicates, saturation, jumps | medium | [x] |
| T-003-03 | Windowed time and frequency features | reference statistics, trailing only, no gap crossing | high | [x] |
| T-003-04 | GPS alignment and chainage | confidence labels, chainage accuracy, jumps | medium | [x] |
| T-003-05 | Stability metrics | Spearman, Jaccard, split-half, seeds, windows, density | medium | [x] |
| T-003-06 | Experiment runner and CLI | burst found, deterministic JSON, outputs written | medium | [x] |
| T-003-07 | Slow real-data test | runs when `datasets/raw/vibration_raw.csv` exists | low | [x] |
| T-003-08 | Dataset card, EXP-003 note, DEVLOG, CHANGELOG | review | low | [x] |
