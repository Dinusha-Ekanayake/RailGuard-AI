# Plan 007: Research dashboard

## Approach
1. `lib/` first: TypeScript types that mirror the API schemas, one `api` client with `buildUrl` and `ApiError`, a `useApi` hook (data, error, loading, reload), formatting and scale helpers.
2. Components with no page knowledge: badges, stat cards, loading and error states, SVG line and bar charts, the line diagram, the alert table.
3. Pages as client components that compose those parts. Each one calls the API through `useApi` and wraps output in `Async`, so loading and error handling look the same everywhere.
4. Evidence: `lib/evidence.ts` turns an alert's `detail` into a link and a one-line summary. The simulator reads `scenario`, `run` and `t` from the address bar; the track page reads the `#anomaly-N` hash.
5. Tests run in Vitest with jsdom. Page tests replay responses recorded from the real API, so a schema change in the API shows up as a stale-fixture failure in pytest rather than a silent mismatch in the UI.

## Key choices (ADR-0005)
- **Next.js App Router, client components:** every page reads a local API, so there is nothing to render on the server; static export of the shell keeps `next build` fast and `output: "standalone"` gives a small image for spec 008.
- **No chart or UI library:** a few hundred lines of SVG cover the line, band and bar charts, keep the bundle small and make the charts easy to test.
- **Recorded fixtures over hand-written mocks:** the dashboard is tested against what the API really returns on demo data.

## Test strategy
- Unit tests for helpers and the evidence mapping.
- Component tests with Testing Library.
- One test per page against the recorded responses, including filters, actions, deep links and an unreachable API.
