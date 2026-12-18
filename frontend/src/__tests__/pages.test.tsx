import { fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";

import AlertsPage from "@/app/alerts/page";
import EquipmentDetailPage from "@/app/equipment/[id]/page";
import EquipmentPage from "@/app/equipment/page";
import IncidentsPage from "@/app/incidents/page";
import ModelsPage from "@/app/models/page";
import OverviewPage from "@/app/page";
import SimulatorPage from "@/app/simulator/page";
import TrackPage from "@/app/track/page";

import fixtures from "./fixtures/api.json";

// Responses recorded from the real API on demo data by scripts/export_api_fixtures.py.
const recorded = fixtures as Record<string, unknown>;
const runPath = Object.keys(recorded).find((k) => /^\/simulator\/runs\/\d+$/.test(k))!;
const equipmentPath = Object.keys(recorded).find((k) => /^\/equipment\/\d+$/.test(k))!;

vi.mock("next/navigation", () => ({
  useParams: () => ({ id: equipmentPath.split("/")[2] }),
  usePathname: () => "/",
}));

function serveFixtures() {
  const calls: { path: string; params: URLSearchParams; method: string }[] = [];
  vi.stubGlobal(
    "fetch",
    vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
      const url = new URL(String(input));
      const path = url.pathname.replace(/^\/api/, "");
      const method = init?.method ?? "GET";
      calls.push({ path, params: url.searchParams, method });
      let body: unknown = recorded[path];
      if (method === "POST" && path.endsWith("/run")) body = recorded[runPath];
      if (method === "POST" && path.startsWith("/alerts/")) {
        const items = (recorded["/alerts"] as { items: { id: number }[] }).items;
        body = { ...items.find((a) => `/alerts/${a.id}` === path.replace(/\/(acknowledge|resolve)$/, "")) };
      }
      if (body === undefined) return new Response(JSON.stringify({ detail: "not found" }), { status: 404 });
      return new Response(JSON.stringify(body), { status: method === "POST" ? 201 : 200 });
    }),
  );
  return calls;
}

let calls: ReturnType<typeof serveFixtures>;
beforeEach(() => {
  calls = serveFixtures();
});

it("overview shows counts, open alerts and data labels", async () => {
  render(<OverviewPage />);
  expect(await screen.findByText("Open alerts")).toBeInTheDocument();
  expect(screen.getByText("Latest open alerts")).toBeInTheDocument();
  expect(screen.getAllByText("Synthetic").length).toBeGreaterThan(0);
  expect(screen.getByRole("link", { name: "Investigate all alerts" })).toHaveAttribute("href", "/alerts");
});

it("equipment list links to each unit", async () => {
  render(<EquipmentPage />);
  const links = await screen.findAllByRole("link");
  expect(links.some((l) => l.getAttribute("href") === equipmentPath)).toBe(true);
});

it("equipment detail plots readings with anomaly bands and switches signal", async () => {
  render(<EquipmentDetailPage />);
  expect(await screen.findByRole("img", { name: /over time/ })).toBeInTheDocument();
  const select = screen.getByLabelText(/Signal/) as HTMLSelectElement;
  const options = within(select).getAllByRole("option");
  if (options.length > 1) {
    fireEvent.change(select, { target: { value: options[1]!.textContent } });
    await waitFor(() =>
      expect(calls.some((c) => c.path.endsWith("/readings") && c.params.get("signal") === options[1]!.textContent)).toBe(true),
    );
  }
});

it("track page filters by location confidence", async () => {
  render(<TrackPage />);
  expect(await screen.findByText("Anomaly episodes")).toBeInTheDocument();
  const group = screen.getByRole("group", { name: "Location confidence filter" });
  const boxes = within(group).getAllByRole("checkbox");
  await userEvent.click(boxes[0]!);
  await waitFor(() => {
    const last = calls.filter((c) => c.path === "/track/anomalies").at(-1)!;
    expect(last.params.getAll("confidence")).not.toContain(boxes[0]!.parentElement!.textContent!.trim());
  });
});

it("track page draws the route map, the score along the route and the segments", async () => {
  render(<TrackPage />);
  const items = (recorded["/track/anomalies"] as { items: { lat: number | null; chainage_m: number | null }[] }).items;
  const map = await screen.findByRole("img", { name: "Anomaly positions from GPS" });
  expect(within(map).getAllByTestId("point")).toHaveLength(items.filter((a) => a.lat !== null).length);
  const along = screen.getByRole("img", { name: "Score against threshold along the route" });
  expect(within(along).getAllByTestId("point")).toHaveLength(items.filter((a) => a.chainage_m !== null).length);
  expect(within(along).getByTestId("reference")).toBeInTheDocument();
  const unplaced = items.filter((a) => a.lat === null).length;
  if (unplaced > 0) expect(screen.getByText(/have no\s+GPS position/)).toBeInTheDocument();
  const segments = recorded["/track/segments"] as unknown[];
  const bars = await screen.findByRole("list", { name: "Anomalies per segment" });
  expect(within(bars).getAllByRole("listitem")).toHaveLength(Math.min(segments.length, 10));
  expect(screen.getByText(/not an inspection result/)).toBeInTheDocument();
});

it("incident page shows the historical statistics with caveats", async () => {
  render(<IncidentsPage />);
  expect(await screen.findByText("Accidents by year")).toBeInTheDocument();
  expect(screen.getByText("Reported damage")).toBeInTheDocument();
  await userEvent.type(screen.getByLabelText("State"), "TX");
  await waitFor(() => expect(calls.some((c) => c.params.get("state") === "TX")).toBe(true));
});

it("simulator replays a run and starts a new one", async () => {
  render(<SimulatorPage />);
  const runId = Number(runPath.split("/").at(-1));
  const scenarios = recorded["/simulator/scenarios"] as { scenario_id: string; latest_run_id: number }[];
  const recordedScenario = scenarios.find((s) => s.latest_run_id === runId)!;
  await userEvent.selectOptions(await screen.findByLabelText(/Scenario/), recordedScenario.scenario_id);
  const slider = await screen.findByLabelText("Simulation time");
  fireEvent.change(slider, { target: { value: slider.getAttribute("max") } });
  expect(screen.getByText("Simulated rule conflicts so far")).toBeInTheDocument();
  expect(screen.getAllByTestId(/^train-/).length).toBeGreaterThan(0);
  await userEvent.click(screen.getByRole("button", { name: "Run scenario" }));
  await waitFor(() => expect(calls.some((c) => c.method === "POST" && c.path.endsWith("/run"))).toBe(true));
});

it("an alert's evidence link opens the run at the time the rule fired", async () => {
  const events = (recorded["/safety/events"] as { items: { detected_at_s: number; message: string }[] }).items;
  const run = recorded[runPath] as { id: number; scenario_id: string };
  const fired = events[0]!;
  window.history.replaceState(null, "", `/simulator?scenario=${run.scenario_id}&run=${run.id}&t=${fired.detected_at_s}`);
  render(<SimulatorPage />);
  expect(await screen.findByText(fired.message)).toBeInTheDocument();
  const frames = recorded[`${runPath}/snapshots`] as { t_s: number }[];
  const shown = frames.find((f) => f.t_s >= fired.detected_at_s)!;
  expect(screen.getByText(`t = ${shown.t_s} s`)).toBeInTheDocument();
  window.history.replaceState(null, "", "/");
});

it("track page highlights the anomaly an alert points to", async () => {
  const items = (recorded["/track/anomalies"] as { items: { id: number }[] }).items;
  window.history.replaceState(null, "", `/track#anomaly-${items[0]!.id}`);
  render(<TrackPage />);
  await waitFor(() => expect(document.getElementById(`anomaly-${items[0]!.id}`)).toHaveClass("selected"));
  window.history.replaceState(null, "", "/");
});

it("alerts page links every alert to its evidence", async () => {
  render(<AlertsPage />);
  const links = await screen.findAllByRole("link", { name: /Evidence for alert/ });
  const items = (recorded["/alerts"] as { items: unknown[] }).items;
  expect(links).toHaveLength(items.length);
  expect(links.map((l) => l.getAttribute("href")!.split(/[?#/]/)[1])).toEqual(
    expect.arrayContaining(["equipment", "track", "simulator"]),
  );
});

it("alerts page filters and acknowledges", async () => {
  render(<AlertsPage />);
  expect(await screen.findAllByRole("button", { name: "Acknowledge" })).not.toHaveLength(0);
  await userEvent.selectOptions(screen.getByLabelText("Severity"), "critical");
  await waitFor(() => expect(calls.some((c) => c.path === "/alerts" && c.params.get("severity") === "critical")).toBe(true));
  await userEvent.click((await screen.findAllByRole("button", { name: "Acknowledge" }))[0]!);
  await waitFor(() => expect(calls.some((c) => c.method === "POST" && c.path.endsWith("/acknowledge"))).toBe(true));
});

it("model page lists models with their limitations", async () => {
  render(<ModelsPage />);
  const models = recorded["/models"] as { model_name: string }[];
  expect(await screen.findByText(models[0]!.model_name, { exact: false })).toBeInTheDocument();
  expect(screen.getAllByText("Limitations:").length).toBe(models.length);
});

it("model page shows each model's score distribution by period", async () => {
  render(<ModelsPage />);
  const models = recorded["/models"] as { id: number }[];
  const withScores = models.filter((m) => (recorded[`/models/${m.id}/scores`] as { episodes: number }).episodes > 0);
  expect(withScores.length).toBeGreaterThan(0);
  const first = withScores[0]!;
  const bars = await screen.findByRole("list", { name: `Score distribution for model ${first.id}` });
  const recordedBins = (recorded[`/models/${first.id}/scores`] as { bins: unknown[] }).bins;
  expect(within(bars).getAllByRole("listitem")).toHaveLength(recordedBins.length);
  expect(screen.getAllByText("Score distribution")).toHaveLength(withScores.length);
  expect(screen.getAllByRole("columnheader", { name: "Month" }).length).toBe(withScores.length);
  if (withScores.length < models.length) {
    expect(screen.getAllByText(/no score distribution yet/).length).toBe(models.length - withScores.length);
  }
});

it("shows the API error when the backend is down", async () => {
  vi.stubGlobal("fetch", vi.fn(async () => Promise.reject(new TypeError("Failed to fetch"))));
  render(<OverviewPage />);
  expect(await screen.findByRole("alert")).toHaveTextContent("Failed to fetch");
});
