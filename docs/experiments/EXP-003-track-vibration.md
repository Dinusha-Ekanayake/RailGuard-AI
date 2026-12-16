# EXP-003: Track vibration anomaly scoring with stability checks

- **Spec:** `specs/003-track-vibration/spec.md` (Implemented 2026-12-16)
- **Branch:** `feature/003-track-vibration`
- **Status:** Pipeline built and tested on synthetic data. The real-data run is pending (`python -m scripts.run_exp003`), because the raw file is kept outside the repository.
- **Raw outputs:** `docs/experiments/exp003/` (`quality.json`, `metrics.json`, `results.md`, `run_info.json`, `scores.csv`)

## Question
Without labels, can we find windows of onboard vibration that stand out, place them on the line, and show that the ranking is stable rather than noise? This is exploration: no result here says anything about the condition of the track.

## Method
1. Load and checksum the CSV, map columns, write the quality report.
2. Split into segments at gaps over 1 s. Score every 1 s with trailing 1, 2 and 5 s windows: std, peak, peak-to-peak, skew, kurtosis, crest factor and FFT band shares per accelerometer axis, vector magnitude and gyro axis (mean and rms excluded from scoring).
3. Fit E0 (robust z-score) and E1 (Isolation Forest, seed 42) on the first half of windows; threshold at the 99th percentile of fit scores.
4. Attach position and `location_confidence` from GPS.
5. Report stability: split-half Spearman and top-1% overlap, E1 agreement across five seeds, E0 agreement across window sizes, and how far flagged windows cluster by 1 km chainage compared with random placement.

## How to read the results
- **High split-half and seed agreement** means the ranking does not hinge on which data or seed was used.
- **Low agreement across window sizes** is expected for short bursts: a 1 s spike is diluted in a 5 s window.
- **Concentration p below 0.05** means flagged windows cluster in place more than chance would give. Even then they are candidates for inspection, nothing more.

## Synthetic check (tests, not findings)
On a 2-hour synthetic recording with one 3 s, 15 Hz burst and noise elsewhere, both models rank the burst first, at the right chainage with high position confidence. Split-half Spearman was 0.99 (E0) and 0.89 (E1); E1 seed agreement averaged 0.84.

## Results on the real recording
Pending the first local run. Paste `results.md` here with the commit from `run_info.json`.
