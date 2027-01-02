import type { Release } from "./data";
import { TIPS } from "./words";

const KEY = "lantern-area";
/** The chosen area is kept in this browser only. Some browsers refuse to keep anything, and the page still works. */
export function remembered(r: Release): string {
  try {
    const name = localStorage.getItem(KEY);
    return r.tests.learning.seasonal.areas.some((a) => a.name === name) ? name! : "";
  } catch { return ""; }
}
export function remember(name: string) {
  try { if (name) localStorage.setItem(KEY, name); else localStorage.removeItem(KEY); } catch { /* not kept */ }
}

export type Usual = { type: string; average: number; low: number; high: number };
export type Tip = { type: string; words: string; here: number; city: number };

/** Each type's 12-month average in one area, with its quietest and busiest month. Most recorded first. */
export function usual(r: Release, area: number): Usual[] {
  const { squares, types } = r.tests.learning.seasonal;
  return Object.keys(types).map((type) => {
    const year = new Array<number>(12).fill(0), first = r.months.length - 12;
    for (const [cell, m, k] of r.counts[type] ?? []) if (m >= first && squares[cell] === area) year[m - first] += k;
    return { type, average: year.reduce((a, b) => a + b, 0) / 12, low: Math.min(...year), high: Math.max(...year) };
  }).sort((a, b) => b.average - a.average);
}

/**
 * One tip for an area: the type that makes up a larger share of incidents here than across the city, over every month held.
 * It must average one a month and be at least 1 in 20 of the incidents here, so a rare type can't decide it. Squares that are mostly a prison, hospital or
 * police station are left out, and so is shoplifting, which has no advice for visitors.
 */
export function tipFor(r: Release, area: number): Tip | null {
  const { squares, types } = r.tests.learning.seasonal;
  const sums = Object.keys(types).map((type) => {
    let here = 0, city = 0;
    for (const [cell, , k] of r.counts[type] ?? []) {
      if (r.squares[cell].site) continue;
      city += k;
      if (squares[cell] === area) here += k;
    }
    return { type, here, city };
  });
  const all = (k: "here" | "city") => sums.reduce((a, s) => a + s[k], 0);
  const [here, city] = [all("here"), all("city")];
  const found = sums.filter((s) => s.type !== "Shoplifting" && TIPS[s.type] && s.here >= r.months.length && s.here >= here / 20)
    .map((s) => ({ type: s.type, words: TIPS[s.type], here: s.here / here, city: s.city / city }))
    .sort((a, b) => b.here / b.city - a.here / a.city)[0];
  return found ?? null;
}
