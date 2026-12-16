# Spec 003: Track vibration quality, features and unsupervised anomaly scoring

- **Status:** Implemented (2026-12-16)
- **Master doc refs:** §5.2, §6.3, §7.3, §14 (Phase 3), §16.1
- **Branch:** `feature/003-track-vibration`

## Problem / why
The Zenodo 17607068 recording (`vibration_raw.csv`, 40 Hz nominal, Madrid to Barcelona) is the only public source of onboard track vibration with GPS. It has no labels, so the project cannot claim to detect track defects. Phase 3 has to show what the data is like, turn it into honest windowed features, score unusual windows, place them on the line and say how stable those scores are.

## Scope
### In scope
- **Loader** (`data/track_vibration.py`): the CSV header is not documented on Zenodo, so columns are matched by an alias table (case, spaces, punctuation and unit suffixes ignored) with config overrides. Timestamps may be datetime strings, epoch seconds, epoch milliseconds or relative seconds. Rows are sorted with a stable sort and nothing is dropped. SHA-256 is checked against the dataset register.
- **Quality report** (`track/quality.py`): nominal rate, interval quantiles, gaps, duplicates, nulls, value ranges, saturation (share of samples on the recorded min or max), GPS validity, bounding box, path length and implausible jumps.
- **Features** (`track/features.py`): trailing 1, 2 and 5 s windows on a 1 s grid inside gap segments, per accelerometer axis, vector magnitude and gyro axis: mean, std, rms, peak, peak-to-peak, skew, excess kurtosis, crest factor and FFT band-power shares (0.5-2, 2-5, 5-10, 10-20 Hz).
- **GPS alignment** (`track/gps.py`): distinct valid fixes, chainage along the path (jumps skipped), interpolation between fixes and a `location_confidence` label (high, medium, low, none).
- **Scoring:** robust z-score (E0) and Isolation Forest (E1) from spec 002, fitted on the first half of windows; threshold at the 99th percentile of fit scores.
- **Stability** (`track/stability.py`): split-half agreement, seed agreement, cross-window-size agreement and chainage concentration against a random-placement baseline.
- **CLI:** `python -m scripts.run_exp003` writes `quality.json`, `metrics.json`, `results.md`, `run_info.json` and `scores.csv`.

### Non-goals
- Defect detection, defect classes or any maintenance recommendation.
- Map matching to an official track database or kilometre posts.
- Sensor orientation correction (gravity removal is left to std and band features; mean and rms are excluded from scoring by default).

## Requirements
- REQ-003-01: The raw file is never modified; loading is checksummed and every mapped and unmapped column is reported.
- REQ-003-02: The quality report is deterministic JSON and lists gaps, duplicates, saturation and GPS jumps.
- REQ-003-03: Features at time t use only rows in (t - w, t] of the same segment; windows below 80% of the nominal sample count are dropped and counted.
- REQ-003-04: Every scored window carries a position confidence; no position is invented beyond 30 s from a fix.
- REQ-003-05: Results are worded as anomaly scores in sensor data, never as defects.
- REQ-003-06: Stability is reported with split-half, seed and window-size agreement, and concentration is compared with chance.
- REQ-003-07: The same input and config give byte-identical `metrics.json`.

## Acceptance criteria
- [x] AC-01: Loader tests cover aliases, unit suffixes, overrides, missing required columns, all timestamp forms, checksum mismatch and stable sorting.
- [x] AC-02: Quality tests cover gaps, duplicates, saturation and GPS jumps on synthetic data.
- [x] AC-03: Feature statistics match reference implementations; features are trailing only and never cross a gap.
- [x] AC-04: A synthetic 15 Hz vibration burst is the top window for both models, at the right chainage with high confidence.
- [x] AC-05: Stability metric unit tests, including a clustered case that beats the random baseline.
- [x] AC-06: Slow test runs the whole experiment on the real file when it is present.
- [x] AC-07: Ruff, mypy strict and pytest green; coverage at least 80%.

## Data caveats & safety boundary
- An anomaly score is a statistical outlier in one recording from one vehicle. It is not an inspected defect and needs on-site inspection before any conclusion.
- There is one pass of the line, so repeatability across runs cannot be measured; stability is measured within the recording instead.
- Spectra assume the nominal 40 Hz rate; uneven sampling inside a window is only bounded by the coverage rule.
- GPS updates more slowly than the IMU and can jump; positions carry a confidence label for that reason.

## Open questions
- The real column names: the alias table covers common forms, and `column_overrides` in `configs/exp003_track_vibration.yaml` fixes any that do not match.
