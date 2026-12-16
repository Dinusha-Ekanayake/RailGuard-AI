# Plan 009: Final validation and release

## Approach
1. One module-scoped test client seeded with `ingest.seed_demo` and `ingest.run_all_scenarios`, so the end-to-end tests read what the dashboard reads.
2. Each test starts from the alert list for one source and follows the ids in `detail` to the endpoint the dashboard's evidence link uses.
3. Write the report from the experiment cards and the scenario report; numbers are copied from `docs/experiments/exp002/results.md`, not retyped.
4. Bump versions, regenerate the dashboard fixtures (they hold the API version), and release `dev` to `main`.

## Test strategy
- End-to-end tests in the normal pytest run; CI's stack job checks the same flow on Postgres in Docker.
