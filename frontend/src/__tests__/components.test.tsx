import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";

import { AlertTable } from "@/components/AlertTable";
import { ConfidenceBadge, DataLabelBadge } from "@/components/Badges";
import { BarChart } from "@/components/BarChart";
import { LineChart } from "@/components/LineChart";
import { Async, ErrorBox } from "@/components/States";
import { TrackDiagram } from "@/components/TrackDiagram";

import { alert, line, mockFetch, state } from "./fixtures";

it("labels real and synthetic data", () => {
  render(
    <>
      <DataLabelBadge label="synthetic" />
      <DataLabelBadge label="real" />
      <ConfidenceBadge confidence="low" />
    </>,
  );
  expect(screen.getByText("Synthetic")).toBeInTheDocument();
  expect(screen.getByText("Real data")).toBeInTheDocument();
  expect(screen.getByText("location confidence: low")).toBeInTheDocument();
});

it("draws bars scaled to the largest count", () => {
  render(<BarChart label="by type" data={[{ key: "A", count: 10 }, { key: "B", count: 5 }]} />);
  const fills = document.querySelectorAll<HTMLElement>(".bar-fill");
  expect(fills[0]?.style.width).toBe("100%");
  expect(fills[1]?.style.width).toBe("50%");
  render(<BarChart label="none" data={[]} />);
  expect(screen.getByText("Nothing to show.")).toBeInTheDocument();
});

it("plots a line with anomaly bands", () => {
  const points = Array.from({ length: 50 }, (_, i) => ({ x: i * 1000, y: Math.sin(i) }));
  render(<LineChart points={points} bands={[{ start: 10_000, end: 20_000, label: "E0" }]} yLabel="TP2" />);
  expect(screen.getByRole("img", { name: "TP2 over time" })).toBeInTheDocument();
  expect(screen.getAllByTestId("band")).toHaveLength(1);
  expect(document.querySelector(".chart-line")?.getAttribute("d")).toMatch(/^M/);
});

it("says when there is nothing to plot", () => {
  render(<LineChart points={[]} />);
  expect(screen.getByText("No readings to plot.")).toBeInTheDocument();
});

it("draws the simulated line with occupancy, aspects and uncertain trains", () => {
  render(<TrackDiagram line={line} state={state} />);
  expect(screen.getByTestId("section-B01")).toHaveClass("block-occupied");
  expect(screen.getByTestId("section-B00")).not.toHaveClass("block-occupied");
  expect(screen.getByTestId("signal-U01")).toHaveClass("aspect-stop");
  expect(screen.getByTestId("train-T1").querySelector("rect")).not.toHaveClass("train-uncertain");
  expect(screen.getByTestId("train-T2").querySelector("rect")).toHaveClass("train-uncertain");
  expect(screen.getByText(/speed unknown/)).toBeInTheDocument();
});

it("acknowledges and resolves alerts through the API", async () => {
  const { calls } = mockFetch({
    "POST /alerts/1/acknowledge": () => alert({ status: "acknowledged" }),
    "POST /alerts/2/resolve": () => alert({ id: 2, status: "resolved" }),
  });
  const changed = vi.fn();
  render(<AlertTable alerts={[alert(), alert({ id: 2, status: "acknowledged" })]} onChange={changed} />);
  expect(screen.getAllByRole("button", { name: "Acknowledge" })).toHaveLength(1);
  await userEvent.click(screen.getByRole("button", { name: "Acknowledge" }));
  await waitFor(() => expect(changed).toHaveBeenCalledTimes(1));
  await userEvent.click(screen.getAllByRole("button", { name: "Resolve" })[1]!);
  await waitFor(() => expect(changed).toHaveBeenCalledTimes(2));
  expect(calls.map((c) => c.url.pathname)).toEqual(["/api/alerts/1/acknowledge", "/api/alerts/2/resolve"]);
});

it("shows an action error", async () => {
  mockFetch({});
  render(<AlertTable alerts={[alert()]} />);
  await userEvent.click(screen.getByRole("button", { name: "Resolve" }));
  expect(await screen.findByRole("alert")).toHaveTextContent("no mock");
});

it("shows loading, error with retry, and data", async () => {
  const retry = vi.fn();
  const { rerender } = render(
    <Async state={{ data: undefined, error: undefined, loading: true, reload: retry }} what="x">
      {(d: number) => <p>value {d}</p>}
    </Async>,
  );
  expect(screen.getByRole("status")).toHaveTextContent("Loading x");
  rerender(
    <Async state={{ data: undefined, error: "boom", loading: false, reload: retry }}>
      {(d: number) => <p>value {d}</p>}
    </Async>,
  );
  await userEvent.click(screen.getByRole("button", { name: "Try again" }));
  expect(retry).toHaveBeenCalled();
  rerender(
    <Async state={{ data: 4, error: undefined, loading: false, reload: retry }}>
      {(d: number) => <p>value {d}</p>}
    </Async>,
  );
  expect(screen.getByText("value 4")).toBeInTheDocument();
  render(<ErrorBox message="down" />);
  expect(screen.getAllByRole("alert").at(-1)).toHaveTextContent("NEXT_PUBLIC_API_URL");
});
