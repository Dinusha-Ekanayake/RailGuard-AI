# Plan 004: FRA Form 54 accident grain and descriptive analysis

## Modules / files
| File | Responsibility |
|---|---|
| `data/columns.py` | `normalise`, `ColumnMap`, `resolve_aliases` (shared alias matching). |
| `data/fra_form54.py` | `FIELDS` (role and aliases per canonical field), `load_form54`, `to_number`, `columns_for_role`. |
| `fra/accidents.py` | `report_keys`, `build_accidents` (union-find over references, optional place-and-time merge), `DedupeReport`. |
| `fra/analysis.py` | `describe`, `results_markdown`, cause groups (T, S, H, E, M), caveats. |
| `scripts/run_fra_analysis.py` | CLI. |
| `configs/fra_form54.yaml` | Path, checksum, overrides, grain option, outputs. |

## Design choices
- **Report key** `RAILROAD-NUMBER-YEAR`; two-digit years map to 1951-2050.
- **Connected components**, so a chain of references becomes one accident.
- **Damage summed, casualties max:** each railroad reports its own damage, but the same people may appear twice.
- **Primary report:** highest total damage, then railroad code; it supplies type, place and cause.
- **Read everything as text first** so codes keep leading zeros.

## Tests
`tests/test_fra.py` and `tests/test_fra_cli.py`, with a 12-row synthetic extract in `tests/fra_synthetic.py`.
