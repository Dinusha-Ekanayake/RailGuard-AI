# ADR-0005: Dashboard stack and testing

- **Status:** Accepted
- **Date:** 2026-12-16

## Context
The master doc (§8, §10) asks for a Next.js and TypeScript dashboard over the spec 006 API. It is a local research tool with one user at a time, and it must be easy to run, review and keep honest about what its data means.

## Decision
- Next.js App Router with client components only; the API is the single source of data. `output: "standalone"` for the Docker image in spec 008.
- Runtime dependencies are `next`, `react` and `react-dom`, pinned to exact versions with a lock file. Charts and the line diagram are SVG components in the repo.
- Tests use Vitest, jsdom and Testing Library. Page tests replay API responses recorded by `scripts/export_api_fixtures.py`; a pytest fails when the recording no longer matches the API.
- Alerts carry the ids of their source records in `detail`; the dashboard turns them into evidence links rather than adding a second lookup endpoint.

## Alternatives considered
- A charting library (Recharts, Chart.js): more features than needed, a larger bundle, and harder to assert on in tests.
- Hand-written mocks per test: quicker to start, but drift from the API without anyone noticing.
- Server components that fetch on the server: the API runs on the same machine, so this adds a second network path with no benefit.

## Consequences
Changing an API response needs `python -m scripts.export_api_fixtures` and a fixtures commit. New chart types are written by hand.
