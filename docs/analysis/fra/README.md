# FRA Form 54 analysis outputs

Run `python -m scripts.run_fra_analysis` with the raw file in `datasets/raw/`. It writes `summary.json` (deterministic, safe to commit) and `results.md` here, and the accident-level extract to `datasets/processed/fra_accidents.parquet` (never committed).
