# Tasks 008: Local deployment and experiment tracking

| ID | Task | Test | Risk | Status |
|---|---|---|---|---|
| T-008-01 | API image (API and seeder) | stack smoke test | medium | [x] |
| T-008-02 | Dashboard image (standalone) | stack smoke test | low | [x] |
| T-008-03 | Compose file with `demo` and `mlops` profiles, `.env.example` | stack smoke test on Postgres | medium | [x] |
| T-008-04 | `railguard.tracking` and `scripts/log_experiment.py` | unit and MLflow tests | low | [x] |
| T-008-05 | `--mlflow-uri` on EXP-002 and EXP-003 runners | end-to-end MLflow test | low | [x] |
| T-008-06 | MLflow server image | health check, logged run | low | [x] |
| T-008-07 | CI: MLflow extra in tests, stack job | CI | medium | [x] |
| T-008-08 | ADR-0006, deployment guide, DEVLOG, CHANGELOG | review | low | [x] |
