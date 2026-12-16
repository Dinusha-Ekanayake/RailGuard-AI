# Plan 003: Track vibration quality, features and unsupervised anomaly scoring

## Modules / files
| File | Responsibility |
|---|---|
| `data/track_vibration.py` | Alias table, `resolve_columns`, `parse_timestamps`, `load_track_vibration` (checksum, rename, numeric cast, stable sort). |
| `track/geo.py` | Haversine distance and valid-fix mask (finite, in range, not 0,0). |
| `track/quality.py` | `track_quality_report` and `gps_quality`, deterministic JSON. |
| `track/features.py` | `prepare` (drop bad timestamps and duplicates, vector magnitude, gap segments) and `track_window_features` (cumulative-sum moments, `reduceat` extremes, grouped FFT). |
| `track/gps.py` | `gps_fixes` (distinct fixes, chainage) and `align_gps` (interpolate, nearest, confidence). |
| `track/stability.py` | Spearman, top-fraction Jaccard, split-half, seed stability, cross-window consistency, anomaly density with a permutation baseline. |
| `track/experiment.py` | Typed config, `run_track_experiment`, deterministic metrics. |
| `scripts/run_exp003.py` | CLI writing the five outputs. |
| `configs/exp003_track_vibration.yaml` | Every parameter, with the dataset checksum. |

## Design choices
- **Fixed rate, not inferred:** the nominal 40 Hz from the Zenodo record sets coverage and spectra, so no setting depends on the data being scored.
- **Gap segments at 1 s:** 40 missing samples break a segment; windows never span one.
- **Scoring features exclude mean and rms:** both follow sensor orientation and gravity more than vibration.
- **Chronological fit block:** first half of windows, mirroring spec 002's time split; there are no labels to tune on.
- **Concentration baseline:** sparse flags cluster by chance, so the observed share is compared with 200 seeded random placements.

## Tests
- `tests/test_track_data.py`, `tests/test_track_features.py`, `tests/test_exp003_cli.py` with the synthetic generator in `tests/track_synthetic.py` (40 Hz, a 5 s gap, a 3 s 15 Hz burst at 400 s, 1 Hz GPS at 50 m/s).
