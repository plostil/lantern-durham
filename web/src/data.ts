// All loading happens here, so the saved files can later be swapped for a live server.

export type Forecast = { average: number[]; model: number[]; averageRank: number[]; modelRank: number[]; level: number[] };
/** As stored: the first month in full, and the model's counts for each month after it. The average is the same for all of them. */
export type Stored = Forecast & { later: Record<string, number[]> };
export type CrimeType = { name: string; policeLed: boolean; forecast: boolean; testIncidents: number | null };
export type Verdict = { wins: number; ties: number; losses: number; months: number; needed: number };
type Lead = Verdict & { result: string; mean_gap: number; average: number; model: number; longAverage: number };
type Group = { group: string; method: string; flagged: number; recorded: number; per_month: number; busiest_month: number; busiest_year: number; right: number };

export type Monthly = { month: string; average: number; model: number };
/** The rule for the improved model: more than half of the months, and a margin of error above zero. Gaps are shares, not points. */
export type Judged = Verdict & { gap: number; low: number; high: number; result: "better" | "worse" | "tie" };
/** One distance ahead: how the model and the average did, and how its counts compared with what was recorded. */
export type Distance = { lead: number; month: string; average: number; model: number; verdict: Judged; counts: { from: number; average: number; model: number; corrected: number }[] };
type Band = { from: number; low: number; high: number; examples: number };

export type Release = {
  version: { forecastMonth: string; firstMonth: string; lastMonth: string; recommended: "average" | "model"; method: string; code: string | null; data: string };
  grid: { columns: number; rows: number; west: number; north: number; width: number; height: number };
  squares: { ref: string; near: string; site?: [name: string, share: number] }[];
  months: string[];
  types: CrimeType[];
  counts: Record<string, [cell: number, month: number, incidents: number][]>;
  forecasts: Record<string, Stored>;
  places: { name: string; at: [number, number] }[];
  tests: {
    recent: { from: string; to: string; verdict: Verdict; share: Record<string, number>; groups: Group[] | null; monthly: Monthly[]; best: number };
    older: { from: string; to: string; verdict: Verdict; share: Record<string, number>; leads: Record<string, Lead>; monthly: Monthly[]; best: number;
      ranges: { share: number; check: { from: string; to: string; held: number; forecasts: number }; types: Record<string, Band[]> } };
    learning: {
      trees: number; months: number; examples: number; squares: number; firstMonth: string;
      inputs: { name: string; drop: number }[]; growing: { steps: number[]; forecast: number[][] };
      groups: Pick<Group, "group" | "per_month" | "busiest_month" | "right">[];
      /** Forecast incidents for each one recorded, for squares whose 12-month average was at least `from` (and below the entry before). Busiest first. */
      counts: { from: number; average: number; model: number }[];
      final: { from: string; to: string; verdict: Judged; fading: Judged; share: Record<string, number>; best: number; monthly: Monthly[] };
      ahead: { from: string; to: string; tests: Distance[]; types: Record<string, { lead: number; model: number; average: number; wins: number; losses: number }[]>;
        steps: number[]; growing: Record<string, number[][]>; falseAlarms: Record<string, Record<string, number>>;
        ranges: Record<string, Record<string, { held: number; forecasts: number; bands: Band[] }>> };
      /** The areas of the My area page, the area of each square, and what the test of the time of year found. Gains are shares of error removed. */
      seasonal: { areas: { name: string; centre: number }[]; squares: number[]; from: string; to: string; months: number;
        types: Record<string, { use: string; simple: number; ml: number }> };
    };
  };
};

export type Method = "average" | "model";
export const ALL = "all";
export const AVERAGE = "12-month average";
/** The model on the map for all types together. Single types keep the first one, because only that was tested on them. */
export const MODEL = "Trees trained on the whole county";
export const FIRST = "Gradient-boosted trees";

/** In the offline copy, everything the site would fetch is inside the page (see offline.mjs). */
export const inside = (name: string) => document.getElementById(`offline-${name}`)?.textContent ?? null;
async function json<T>(name: string): Promise<T> {
  const held = inside(name);
  if (held) return JSON.parse(held);
  const r = await fetch(`${import.meta.env.BASE_URL}data/${name}.json`);
  if (!r.ok) throw new Error(`${name}: ${r.status}`);
  return r.json();
}
/** Set by the server. Without it, the site reads the figures saved with it. */
const api = document.querySelector<HTMLMetaElement>('meta[name="lantern-api"]')?.content;
export const live = api !== undefined;
export async function loadRelease(): Promise<Release> {
  if (!api) return json("release");
  const r = await fetch(`${api}/release`);
  if (!r.ok) throw new Error(`release: ${r.status}`);
  return r.json();
}
let streets: Promise<GeoJSON.FeatureCollection> | null = null;
/** Fetched once for the map and the search. A failure can be tried again. */
export const loadStreets = () => (streets ??= json<GeoJSON.FeatureCollection>("streets").catch((e) => { streets = null; throw e; }));

/** Whole numbers that a month like this usually falls between, or null where the average is too low to say. As limits() in ranges.py. */
export function range(r: Release, type: string, average: number, month: string): [low: number, high: number] | null {
  average = Math.round(average * 12) / 12; // the published figure is rounded, and the edges are exact
  const edges = [1, 2, 4, 8, 16, Infinity];
  const b = (month === r.version.forecastMonth ? r.tests.older.ranges.types[type] : r.tests.learning.ahead.ranges[month][type]?.bands)?.find((b) => average >= b.from && average < edges[edges.indexOf(b.from) + 1]);
  if (!b) return null;
  const root = Math.sqrt(average);
  return [Math.max(0, Math.ceil(average + b.low * root - 1e-9)), Math.floor(average + b.high * root + 1e-9)];
}

/** Incidents by square for one type: rows are months, columns are squares. "all" leaves out drugs and weapons. */
export function byMonth(r: Release, type: string): Uint16Array[] {
  const out = r.months.map(() => new Uint16Array(r.squares.length));
  const names = type === ALL ? r.types.filter((t) => !t.policeLed).map((t) => t.name) : [type];
  for (const n of names) for (const [cell, month, k] of r.counts[n] ?? []) out[month][cell] += k;
  return out;
}

export function total(months: Uint16Array[]): number[] {
  const out = new Array<number>(months[0].length).fill(0);
  for (const m of months) m.forEach((v, c) => (out[c] += v));
  return out;
}


/** Lower edges of up to four shading steps for recorded counts. */
export function steps(values: number[]): number[] {
  const s = values.filter((v) => v > 0).sort((a, b) => a - b);
  if (!s.length) return [];
  return [...new Set([1, ...[0.5, 0.8, 0.95].map((q) => s[Math.floor(q * (s.length - 1))] + 1)])].filter((v) => v <= s.at(-1)!);
}

export function cellAt(r: Release, [lon, lat]: [number, number]): number | null {
  const x = Math.floor((lon - r.grid.west) / r.grid.width), y = Math.floor((r.grid.north - lat) / r.grid.height);
  return x < 0 || y < 0 || x >= r.grid.columns || y >= r.grid.rows ? null : y * r.grid.columns + x;
}

export function centre(r: Release, cell: number): [number, number] {
  const { columns, west, north, width, height } = r.grid;
  return [west + ((cell % columns) + 0.5) * width, north - (Math.floor(cell / columns) + 0.5) * height];
}
