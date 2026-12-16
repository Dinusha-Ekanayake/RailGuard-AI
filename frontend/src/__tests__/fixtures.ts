import type { Alert, LineGeometry, SnapshotState } from "@/lib/types";

export const alert = (over: Partial<Alert> = {}): Alert => ({
  id: 1,
  source_type: "safety_rule",
  source_id: "run1:E1",
  severity: "critical",
  title: "Simulated rule conflict: OCC_CONFLICT (T1, T2)",
  detail: {},
  status: "open",
  created_at: "2026-01-05T10:00:00",
  acknowledged_at: null,
  resolved_at: null,
  data_label: "synthetic",
  ...over,
});

export const line: LineGeometry = {
  length_m: 3000,
  sections: [
    { section_id: "B00", start_m: 0, end_m: 1000, permitted_speed_mps: 20 },
    { section_id: "B01", start_m: 1000, end_m: 2000, permitted_speed_mps: 20 },
    { section_id: "B02", start_m: 2000, end_m: 3000, permitted_speed_mps: 15 },
  ],
  signals: [
    { signal_id: "U01", position_m: 1000, direction: "up", protects_section_id: "B01" },
    { signal_id: "D01", position_m: 1000, direction: "down", protects_section_id: "B00" },
  ],
};

export const state: SnapshotState = {
  t_s: 12,
  trains: [
    {
      train_id: "T1",
      route_id: "R1",
      position_m: 1500,
      speed_mps: 10,
      acceleration_mps2: 0,
      direction: "up",
      train_length_m: 200,
      status: "running",
      reported_at_s: 12,
      true_position_m: 1500,
    },
    {
      train_id: "T2",
      route_id: "R1",
      position_m: null,
      speed_mps: null,
      acceleration_mps2: 0,
      direction: "down",
      train_length_m: 200,
      status: "running",
      reported_at_s: 8,
      true_position_m: 2600,
    },
  ],
  occupied_sections: ["B01"],
  aspects: { U01: "stop", D01: "proceed" },
  authorities: { T1: 1900, T2: null },
  data_label: "synthetic",
};

/** Route fetch calls by path prefix; each handler returns the JSON body. */
export function mockFetch(routes: Record<string, (url: URL, init?: RequestInit) => unknown>) {
  const calls: { url: URL; init?: RequestInit }[] = [];
  const fn = vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
    const url = new URL(String(input));
    calls.push({ url, init });
    const path = url.pathname.replace(/^\/api/, "");
    const key = Object.keys(routes)
      .filter((k) => {
        const [method, p] = k.includes(" ") ? k.split(" ") : ["GET", k];
        return (init?.method ?? "GET") === method && path.startsWith(p as string);
      })
      .sort((a, b) => b.length - a.length)[0];
    if (!key) return new Response(JSON.stringify({ detail: `no mock for ${path}` }), { status: 404 });
    return new Response(JSON.stringify(routes[key]!(url, init)), {
      status: 200,
      headers: { "Content-Type": "application/json" },
    });
  });
  vi.stubGlobal("fetch", fn);
  return { fn, calls };
}
