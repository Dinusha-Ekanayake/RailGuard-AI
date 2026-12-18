import { ApiError, api, buildUrl } from "@/lib/api";
import { evidenceFor, queryParam } from "@/lib/evidence";
import { formatDateTime, formatNumber, formatUsd, scoreRatio, titleCase } from "@/lib/format";
import { downsample, extent, linear, ticks } from "@/lib/scale";
import { routePoints, scorePoints } from "@/lib/track";
import type { TrackAnomaly } from "@/lib/types";

import { alert, mockFetch } from "./fixtures";

describe("buildUrl", () => {
  it("skips empty values and repeats arrays", () => {
    const url = buildUrl("/track/anomalies", { confidence: ["high", "low"], limit: 5, x: "", y: null }, "http://h:1");
    expect(url).toBe("http://h:1/api/track/anomalies?confidence=high&confidence=low&limit=5");
  });
});

describe("api", () => {
  it("raises ApiError with the server detail", async () => {
    mockFetch({});
    await expect(api.equipmentDetail(9)).rejects.toMatchObject({ status: 404, name: "ApiError" });
    await expect(api.health()).rejects.toBeInstanceOf(ApiError);
  });

  it("posts lifecycle actions", async () => {
    const { calls } = mockFetch({ "POST /alerts/3/acknowledge": () => ({ id: 3 }) });
    await api.acknowledge(3);
    expect(calls[0]?.init?.method).toBe("POST");
  });
});

describe("format", () => {
  it("formats numbers, dates, dollars and ratios", () => {
    expect(formatNumber(1234.5, 1)).toBe("1,234.5");
    expect(formatNumber(null)).toBe("n/a");
    expect(formatDateTime("2026-01-05T10:30:00Z")).toBe("2026-01-05 10:30");
    expect(formatDateTime("not a date")).toBe("not a date");
    expect(formatUsd(2_500_000)).toBe("$2.5M");
    expect(formatUsd(3_100_000_000)).toBe("$3.10B");
    expect(formatUsd(4_200)).toBe("$4k");
    expect(formatUsd(12)).toBe("$12");
    expect(scoreRatio(9, 3)).toBe("3.0x threshold");
    expect(scoreRatio(2, 0)).toBe("2.00");
    expect(titleCase("track_anomaly")).toBe("Track Anomaly");
  });
});

describe("scale", () => {
  it("handles flat and empty extents", () => {
    expect(extent([])).toEqual({ min: 0, max: 1 });
    expect(extent([2, 2])).toEqual({ min: 1, max: 3 });
    expect(extent([3, NaN, -1])).toEqual({ min: -1, max: 3 });
  });

  it("maps linearly and downsamples keeping the ends", () => {
    const f = linear({ min: 0, max: 10 }, [100, 200]);
    expect(f(5)).toBe(150);
    const picked = downsample([...Array(101).keys()], 11);
    expect(picked).toHaveLength(11);
    expect(picked[0]).toBe(0);
    expect(picked.at(-1)).toBe(100);
    expect(downsample([1, 2], 10)).toEqual([1, 2]);
  });

  it("makes round ticks", () => {
    expect(ticks({ min: 0, max: 10 }, 5)).toEqual([0, 2, 4, 6, 8, 10]);
    expect(ticks({ min: 0.13, max: 0.91 }, 4)).toEqual([0.2, 0.4, 0.6, 0.8]);
  });
});

describe("evidenceFor", () => {
  const base = alert();
  it("links each source to the record behind it", () => {
    expect(
      evidenceFor(
        alert({
          source_type: "equipment_anomaly",
          detail: { equipment_id: 4, score: 8, threshold: 4, window_start: "2026-01-11T03:00:00", window_end: "2026-01-11T10:00:00" },
        }),
      ),
    ).toEqual({ href: "/equipment/4", summary: "2026-01-11 03:00 to 2026-01-11 10:00, 2.0x threshold" });
    expect(evidenceFor(alert({ source_type: "track_anomaly", detail: { track_anomaly_id: 8, score: 7, threshold: 3.5 } }))).toEqual({
      href: "/track#anomaly-8",
      summary: "2.0x threshold, unlabelled data",
    });
    const rule = evidenceFor(
      alert({ detail: { run_id: 10, scenario_id: "S10", detected_at_s: 61, message: "Simulated separation warning" } }),
    );
    expect(rule?.href).toBe("/simulator?scenario=S10&run=10&t=61");
    expect(rule?.summary).toBe("Simulated separation warning, at t = 61 s in run 10");
  });

  it("returns nothing when the source record is unknown", () => {
    expect(evidenceFor(base)).toBeUndefined();
    expect(evidenceFor(alert({ source_type: "equipment_anomaly" }))).toBeUndefined();
    expect(evidenceFor(alert({ source_type: "track_anomaly" }))).toBeUndefined();
    expect(evidenceFor(alert({ source_type: "other" }))).toBeUndefined();
  });

  it("reads query parameters", () => {
    window.history.replaceState(null, "", "/simulator?run=3");
    expect(queryParam("run")).toBe("3");
    expect(queryParam("t")).toBeUndefined();
    window.history.replaceState(null, "", "/");
  });
});

describe("track points", () => {
  const base: TrackAnomaly = {
    id: 1,
    timestamp_start: "2026-01-01T00:00:00",
    timestamp_end: "2026-01-01T00:00:05",
    score: 6,
    threshold: 3,
    lat: 40,
    lon: -3,
    chainage_m: 2500,
    location_confidence: "high",
    model_version_id: 1,
    data_label: "real",
  };

  it("projects GPS to km from the first located point and skips missing positions", () => {
    const pts = routePoints([
      { ...base, lat: null, lon: null, id: 9 },
      base,
      { ...base, id: 2, lat: 40.01, lon: -2.99, location_confidence: "low" },
    ]);
    expect(pts).toHaveLength(2);
    expect(pts[0]).toMatchObject({ id: "1", x: 0, y: 0, tone: "high" });
    expect(pts[1]!.y).toBeCloseTo(1.1057, 3);
    expect(pts[1]!.x).toBeCloseTo(0.01 * 111.32 * Math.cos((40 * Math.PI) / 180), 6);
    expect(pts[1]!.tone).toBe("low");
    expect(routePoints([{ ...base, lat: null }])).toEqual([]);
  });

  it("plots score over threshold against chainage in km", () => {
    const pts = scorePoints([base, { ...base, id: 2, chainage_m: null }, { ...base, id: 3, threshold: 0 }]);
    expect(pts).toEqual([expect.objectContaining({ id: "1", x: 2.5, y: 2 })]);
  });
});
