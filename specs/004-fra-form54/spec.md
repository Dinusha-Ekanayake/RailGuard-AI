# Spec 004: FRA Form 54 accident grain and descriptive analysis

- **Status:** Implemented (2026-12-16)
- **Master doc refs:** §5.3, §6.4, §7.4, §14 (Phase 4), §16.1 (R04, R05)
- **Branch:** `feature/004-fra-form54`

## Problem / why
FRA Form 54 (data.transportation.gov view 85tf-25kj, about 225,800 rows) is the largest public record of rail equipment accidents. It has one row per *report*, not per accident: when several railroads are involved each files its own. Counting rows overstates accidents, and summing casualties across reports double-counts people. Several fields (damage, casualties, cause) are only known after the event and would leak into any model. Phase 4 needs a correct accident grain, a clear split of fields by when they are known, and honest descriptive summaries.

## Scope
### In scope
- **Loader** (`data/fra_form54.py`): alias-based column mapping through the shared `data/columns.py`, config overrides, numbers with `$` and separators, mixed date formats, normalised railroad codes, invalid coordinates set to empty. Each field has a role: identifier, context (known before), at-event or post-event.
- **Accident grain** (`fra/accidents.py`): drop exact duplicate rows, keep the first of repeated report keys, leave out rows without a date, link reports that name each other through the Other Railroad or Maintenance Railroad fields (connected components), and optionally merge reports that share date, time, state, county and type. Damage is summed; casualties and hazmat counts take the maximum; descriptive fields come from the highest-damage report.
- **Analysis** (`fra/analysis.py`): accidents, deaths, injuries and nominal damage per year; shares by accident type, state, cause group and cause code; damage quantiles; casualty counts; speed bands. Caveats are part of the output.
- **CLI:** `python -m scripts.run_fra_analysis` writes `summary.json` and `results.md` and a one-row-per-accident Parquet extract in `datasets/processed/`.

### Non-goals
- Risk rates (no exposure denominator) or forecasts.
- Inflation adjustment or reporting-threshold normalisation.
- A predictive model (a later spec may use context fields only).

## Requirements
- REQ-004-01: The raw file is never modified; loading is checksummed and mapped and unmapped columns are reported.
- REQ-004-02: One row per accident, with counts of every row dropped or merged and why.
- REQ-004-03: Post-event fields are labelled and never listed as context.
- REQ-004-04: Summaries are counts with stated caveats, deterministic JSON.
- REQ-004-05: Place-and-time matching is opt-in and its merges are counted separately.

## Acceptance criteria
- [x] AC-01: Loader tests: aliases, overrides, currency parsing, dates, checksum, (0, 0) coordinates.
- [x] AC-02: Grain tests: joint reports, chains of three, repeated keys, exact duplicates, missing dates, unmatched references, missing link columns.
- [x] AC-03: Role test proves post-event and context sets do not overlap.
- [x] AC-04: Analysis tests for every summary block and the minimal-column case.
- [x] AC-05: CLI writes summary, markdown and extract; slow test on the real file.
- [x] AC-06: Ruff, mypy strict and pytest green; coverage at least 80%.

## Data caveats & safety boundary
- Reporting threshold rises most years; counts are not like for like across years.
- No train-mile denominator: never call these rates or risk.
- Damage is nominal dollars. The latest year may be incomplete.
- US mainline context only; not evidence about any other network.

## Open questions
- Exact header names after "Causing Car Position" in the human-readable view were not visible online; the alias table covers the usual names (for example "Total Damage Cost", "Total Persons Killed", "Primary Accident Cause Code") and `configs/fra_form54.yaml` takes overrides. The first real run lists the mapping it used.
