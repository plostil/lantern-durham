import type { Forecast, Release } from "./data";

/** Smaller forecasts are shown as "under 0.1" and never shaded. The model gives every square at least a sliver. */
export const LEAST = 0.05;

/** Shading from ranks: 2 for the highest 5%, 1 for the next 10%. A tie that crosses a line is left out whole, as in release.py. */
export function levels(ranks: number[], values: number[], least = Number.MIN_VALUE): number[] {
  const ties = new Map<number, number>();
  ranks.forEach((k) => ties.set(k, (ties.get(k) ?? 0) + 1));
  const [top, next] = [0.05, 0.15].map((q) => Math.round(ranks.length * q));
  return ranks.map((k, c) => {
    const last = k + ties.get(k)! - 1;
    return values[c] < least ? 0 : last <= top ? 2 : last <= next ? 1 : 0;
  });
}

/** Rank 1 is highest. Equal values share a rank. */
export function rank(values: number[]): number[] {
  const first = new Map<number, number>();
  [...values].sort((a, b) => b - a).forEach((v, i) => first.has(v) || first.set(v, i + 1));
  return values.map((v) => first.get(v)!);
}

/** Every month there is a forecast for, in order. */
export const ahead = (r: Release) => [r.version.forecastMonth, ...Object.keys(r.forecasts.all.later)];
/** The month it is now for the person reading, as 2026-12. */
export const today = () => { const d = new Date(); return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}`; };
/** The forecast to open on: this month's, or the nearest there is. */
export function opening(r: Release, now = today()): string {
  const months = ahead(r);
  return months.includes(now) ? now : now < months[0] ? months[0] : months.at(-1)!;
}
/** Both methods' figures for one month. */
export function forecastFor(r: Release, type: string, month: string): Forecast | undefined {
  const f = r.forecasts[type];
  if (!f || month === r.version.forecastMonth) return f;
  return { ...f, model: f.later[month], modelRank: rank(f.later[month]) };
}
