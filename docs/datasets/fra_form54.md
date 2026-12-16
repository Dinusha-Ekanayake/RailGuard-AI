# Dataset card: FRA Rail Equipment Accident/Incident Data (Form 54)

- **Source:** https://data.transportation.gov/Railroads/Rail-Equipment-Accident-Incident-Data-Form-54-/85tf-25kj (human-readable view), US Government Works.
- **Local file:** `datasets/raw/Rail_Equipment_Accident_Incident_Data_(Form_54)_20261101.csv` (gitignored), 305,392,655 bytes, SHA-256 `031ce299c3aa029dd985ab147b3daa8071a0b4173dfe683fb05390b0a9dae5cb`.
- **Grain:** one row per railroad report. Joint accidents have one report per railroad, linked by the Other Railroad and Maintenance Railroad fields.
- **Analysis:** `python -m scripts.run_fra_analysis` (spec 004) writes `docs/analysis/fra/summary.json` and `results.md`.

## Field roles
| Role | Examples | Use |
|---|---|---|
| Identifier | reporting railroad, accident number, other and maintenance railroad | Linking reports |
| Context (known before) | weather, visibility, temperature, track type and class, maximum speed, tonnage, signalization, method of operation | Allowed as model inputs |
| At event | date, time, type, state, county, coordinates, train speed | Describing the event |
| Post-event | damage, killed, injured, cause, hazmat released, evacuated | Never model inputs |

## Caveats
- Only accidents above a monetary reporting threshold are included, and the threshold changes most years.
- No exposure denominator: counts, never risk rates.
- Damage in nominal dollars. The latest year may be incomplete.
- US mainline context only.
