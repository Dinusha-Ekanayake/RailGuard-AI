# Plan 010: Close the gaps against the master doc

## Approach
1. Add `TrackSegment` and a nullable `segment_id` on `TrackAnomaly`. `segment_key` is a pure function of chainage, and the seeder assigns each anomaly with a chainage to its segment, creating the segment the first time it is seen.
2. Add two read endpoints: `/api/track/segments` (count and peak score ratio per segment) and `/api/models/{id}/scores` (equal-width bins of score divided by threshold, and a monthly or weekly summary).
3. Draw the new charts with plain SVG and HTML in the dashboard, as the existing charts do; keep chart helpers in `src/lib` so page files export only their page.
4. Extend `scripts/build_eda_notebook.py` to write notebooks 02 and 03 from `railguard` modules only, without overwriting the executed notebook 01.
5. Add a CI job with `pip-audit` and `npm audit --omit=dev --audit-level=high`.
6. Re-record the dashboard fixtures, bump the version to 1.1.0 and update the docs.

## Test strategy
- Unit tests for segment keys and assignment; API tests for both endpoints, including the 404, empty, zero-threshold and invalid-parameter cases.
- Dashboard tests against re-recorded fixtures for the map, score plot, segment bars and score distribution.
- Every code cell of notebooks 02 and 03 runs on synthetic data in the test suite; a test checks the committed notebooks match the builder.
- A test reads the CI workflow and checks the required jobs are there.
