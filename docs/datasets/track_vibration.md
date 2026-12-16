# Dataset card: Train track environmental recording (Zenodo 17607068)

- **Source:** https://zenodo.org/records/17607068, DOI 10.5281/zenodo.17607068, licence CC BY 4.0.
- **Local file:** `datasets/raw/vibration_raw.csv` (gitignored), 65,561,577 bytes, SHA-256 `fcd58729a7c3bee7e970c3b5a29133d6be39f953fcbb98358f4ea5c187830abd` (see `datasets/metadata/dataset-register.md`).
- **Content (per the record):** onboard IMU at about 40 Hz (accelerometer, gyroscope, magnetometer, heading), environmental sensors and GPS, recorded on a Madrid to Barcelona journey.
- **Labels:** none. Nothing in the file marks a defect, an inspection or a maintenance action.

## How the project reads it
- The Zenodo page does not document the CSV header. `railguard.data.track_vibration` matches columns by alias (case, spaces, punctuation and unit suffixes ignored), for example `AccX`, `acc_x`, `Accelerometer X (m/s^2)`. If a required column (`timestamp`, `acc_x`, `acc_y`, `acc_z`) is not found, the loader stops and names it; map it in `configs/exp003_track_vibration.yaml` under `column_overrides`.
- Timestamps may be datetime text, epoch seconds, epoch milliseconds or seconds from the start; the loader detects which.
- The quality report (`quality.json` from `python -m scripts.run_exp003`) records the mapping actually used, the observed rate, gaps, duplicates, saturation and GPS jumps. Copy the key figures into the table below after the first run.

## Observed profile
To be filled from the first real run (`docs/experiments/exp003/quality.json`):

| Item | Value |
|---|---|
| Rows | |
| Span | |
| Observed rate | |
| Gaps over 1 s | |
| Duplicate timestamps | |
| GPS valid share / path length | |
| Saturated channels | |

## Caveats
- One vehicle, one journey: there is no repeated pass to confirm that a location is consistently unusual.
- Sensor mounting and orientation are not documented; the scoring excludes window mean and rms for that reason.
- GPS updates slower than the IMU and may jump; every scored window carries a `location_confidence` label.
- An anomaly score is a statistical outlier, not an inspected track defect.
