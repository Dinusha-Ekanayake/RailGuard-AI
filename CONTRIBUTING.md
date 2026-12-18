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
| `docs/<slug>` | Documentation only, branched from `dev`. |

## Commits
Conventional commits: `feat|fix|refactor|docs|test|chore|perf|ci: <summary>`, in the imperative and under about 72 characters, with a body when the reason is not obvious. No co-author or tool attribution trailers; the Repo hygiene job in CI rejects them.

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

Python 3.12 (`>=3.12,<3.13`) and [uv](https://docs.astral.sh/uv/). For the dashboard, Node 20 or newer.

macOS or Linux:

```bash
uv venv .venv --python 3.12
uv pip install --python .venv/bin/python -e ".[dev]"            # add ,analysis for EDA
source .venv/bin/activate
pre-commit install
python -m scripts.sdd check
```

Windows (PowerShell):

```powershell
uv venv .venv --python 3.12
uv pip install --python .venv\Scripts\python.exe -e ".[dev]"      # add ,analysis for EDA
.venv\Scripts\Activate.ps1
pre-commit install
python -m scripts.sdd check
```

`scripts.sdd check` runs ruff, the format check, mypy, the fast tests with coverage and the wording check, and prints a short PASS or FAIL summary. The [testing guide](docs/testing.md) explains the test layout and the CI jobs.

## Code style

- **Python:** ruff for linting (rules E, F, I, B, UP, SIM, N) and formatting, 100-character lines. mypy in strict mode, so every function has type annotations. Public functions get a docstring that says what they return and any unit (seconds, metres, bar).
- **Configuration:** settings that change results live in YAML under `configs/`, not in code, so a run can be reproduced from its config and seed.
- **TypeScript:** strict mode; page files export only their default component; shared code goes in `src/lib` or `src/components`.
- **Pre-commit:** the hooks run ruff, the formatter, a large-file guard (5 MB), and YAML, TOML, whitespace and end-of-file checks.

## Pull request checklist

Before you ask for review, check that:

- [ ] `python -m scripts.sdd check` passes, and `npm run check` and `npm run build` pass in `frontend/` if you touched the dashboard.
- [ ] New behaviour has tests, and coverage on `src/railguard` stays at 80% or more.
- [ ] The spec's acceptance criteria are ticked, or the PR says which ones remain.
- [ ] Docs that describe the changed behaviour are updated (README, guides, experiment cards, ADR if a design choice changed).
- [ ] If an API response changed, `python -m scripts.export_api_fixtures` was run and the fixture file is committed.
- [ ] `docs/logs/DEVLOG.md` and `CHANGELOG.md` have an entry.
- [ ] No data files, secrets or generated outputs that are not meant to be committed.

## Reporting a problem

Open an issue with what you ran, what you expected and what happened, including the full error message and your operating system and Python version. Check [Troubleshooting](docs/troubleshooting.md) first.
