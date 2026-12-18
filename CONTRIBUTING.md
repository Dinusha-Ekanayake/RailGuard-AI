# Contributing to RailGuard AI

## Hard rules
- Work inside the project virtual environment (`.venv`). Do not install into the system Python.
- Never commit datasets, model artefacts or secrets. Raw data stays under `datasets/raw/`, which git ignores.
- Keep the safety boundary in the wording: outputs are anomaly indicators, simulated rule conflicts and historical statistics. Never claim a failure was predicted, a defect confirmed or a collision prevented. `python -m scripts.sdd check` enforces this.
- Write the spec before the code.

## Workflow (spec-driven)
For each roadmap phase (master doc §14):
1. **Spec**: write `specs/<NNN>-<name>/spec.md` (what and why, acceptance criteria). Status: Draft → Approved.
2. **Plan**: write `plan.md` (how: modules, data flow, risks, test strategy).
3. **Tasks**: write `tasks.md` (ordered checklist; each task is small and testable).
4. **Implement** on `feature/<NNN>-<slug>` using TDD (test first, then code, then refactor; ≥80% coverage on `src/railguard`).
5. **Review**: read the diff against the spec's acceptance criteria, with extra care on data leakage, thresholds and safety wording.
6. **PR → dev**. CI must be green. Update `docs/logs/DEVLOG.md` and `CHANGELOG.md`.
7. **Milestone**: PR from dev → main, tagged `vX.Y.0`.

Architectural choices get an ADR in `docs/decisions/`. Use [ADR-0000-template.md](docs/decisions/ADR-0000-template.md) as the starting point.

## Branches
| Branch | Purpose |
|---|---|
| `main` | Stable milestones only. PR from `dev`, protected. |
| `dev` | Integration. PRs from feature branches, protected (CI required). |
| `feature/<NNN>-<slug>` | One spec or task group, branched from `dev`. |
| `fix/<slug>` | Bug fixes, branched from `dev`. |

## Commits
Conventional commits: `feat|fix|refactor|docs|test|chore|perf|ci: <summary>`. No co-author or tool attribution trailers.

## Tracking files
| File | Purpose |
|---|---|
| `specs/` | Specs, plans and tasks per phase |
| `docs/logs/DEVLOG.md` | Dated session log: what was done, decisions, next steps |
| `CHANGELOG.md` | User-visible changes per version |
| `docs/decisions/` | ADRs |
| `docs/risk-register.md` | Project risks and mitigations |
| `datasets/metadata/dataset-register.md` | Dataset provenance and checksums |
| `docs/experiments/` | Experiment cards |

## Environment
```powershell
uv venv .venv --python 3.12
uv pip install --python .venv\Scripts\python.exe -e ".[dev]"      # add ,analysis for EDA
.venv\Scripts\python -m scripts.sdd check
```

`scripts.sdd check` runs ruff, the format check, mypy, the fast tests with coverage and the wording check, and prints a short PASS or FAIL summary.
