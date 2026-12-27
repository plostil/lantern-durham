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
