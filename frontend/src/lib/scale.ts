export interface Extent {
  min: number;
  max: number;
}

export function extent(values: readonly number[]): Extent {
  let min = Infinity;
  let max = -Infinity;
  for (const v of values) {
    if (!Number.isFinite(v)) continue;
    if (v < min) min = v;
    if (v > max) max = v;
  }
  if (min === Infinity) return { min: 0, max: 1 };
  if (min === max) return { min: min - 1, max: max + 1 };
  return { min, max };
}

/** Linear map from a domain extent to a pixel range. */
export function linear(domain: Extent, range: [number, number]): (value: number) => number {
  const span = domain.max - domain.min || 1;
  return (value) => range[0] + ((value - domain.min) / span) * (range[1] - range[0]);
}

/** Pick at most `max` evenly spaced points, always keeping the first and last. */
export function downsample<T>(items: readonly T[], max: number): T[] {
  if (items.length <= max || max < 2) return [...items];
  const step = (items.length - 1) / (max - 1);
  return Array.from({ length: max }, (_, i) => items[Math.round(i * step)] as T);
}

/** "Nice" tick values covering an extent. */
export function ticks(domain: Extent, count = 5): number[] {
  const raw = (domain.max - domain.min) / Math.max(count, 1);
  const magnitude = 10 ** Math.floor(Math.log10(raw || 1));
  const step = [1, 2, 5, 10].map((m) => m * magnitude).find((s) => s >= raw) ?? raw;
  const start = Math.ceil(domain.min / step) * step;
  const out: number[] = [];
  for (let v = start; v <= domain.max + step * 1e-9; v += step) out.push(Number(v.toPrecision(12)));
  return out;
}
