# Spec 009: Final validation and release

- **Status:** Implemented (2026-12-16)
- **Master doc refs:** §14 (Phase 9), §16, §17
- **Branch:** `feature/009-final-validation`

## Problem / why
Each part was built and tested on its own branch. Before the first release, the project has to show the parts work together, that every alert can be traced to the record that raised it, and that a new reader can set it up, run it and understand what its results do and do not support.

## Scope
### In scope
- `tests/test_end_to_end.py`: seed the API with demo data and all scenarios, then trace every alert source to its evidence and check the alert lifecycle.
- Docs: architecture overview with a diagram, final report, limitations, demo script.
- README rewritten: quick start with Docker, development setup for PowerShell and bash, pipelines, status of each part.
- Version 1.0.0 in the package, API and dashboard; CHANGELOG release section; release to `main` tagged `v1.0.0`.

### Non-goals
- Real-data runs of EXP-003 and the FRA analysis: the raw files stay outside the repository, and the runs are documented for the owner's machine.
- New models or rules.

## Requirements
- REQ-009-01: For each alert source (equipment, track, safety rule) a test follows the ids in `alert.detail` through the API to the source record and checks they agree.
- REQ-009-02: A rule alert's stored run matches the stored scenario report.
- REQ-009-03: The README covers purpose, safety statement, architecture, setup, data sources, demo and limitations (§16).
- REQ-009-04: The report covers architecture, methods, evaluation, limitations, safety boundary and future work (§17).

## Acceptance criteria
- [x] AC-01: `tests/test_end_to_end.py` passes.
- [x] AC-02: `python -m scripts.sdd check` passes; dashboard tests pass.
- [x] AC-03: CI passes on the release PR, including the Docker stack test.
- [ ] AC-04: `main` is tagged `v1.0.0`. The release was merged to `main`; the tag is still to be created by the owner.

## Data caveats & safety boundary
- The report states which results come from real data (EXP-002, scenarios on synthetic data) and which runs are still pending.
- The definition of done is met for the software; two real-data runs remain for the owner.
