import { useEffect, useRef } from "react";
import type { View } from "./App";
import type { Forecast, Release } from "./data";
import { LEAST } from "./levels";
import { LEVELS, MODEL_LEVELS, number } from "./words";

const PAGE = 20;
/** How the table was left, so that coming back to it finds the same rows. `from` is a square opened on the map. */
export type TableState = { key: string; sort: { id: string; down: boolean }; size: number; all: boolean; from: number | null };
type Column = { id: string; name: string; value: (c: number) => number | string; show?: (c: number) => string; low?: boolean };
type Props = {
  r: Release; view: View; forecast?: Forecast; modelLevel?: number[]; recorded: number[]; recordedRank: number[]; history: Uint16Array[];
  cell: number; onPick: (cell: number) => void; caption: string; saved: TableState | null; save: (t: TableState) => void;
};

export function SquareTable({ r, view, forecast: f, modelLevel, recorded, recordedRank, history, cell, onPick, caption, saved, save }: Props) {
  const key = modelLevel ? "model" : view; // another set of columns starts afresh
  const now: TableState = saved?.key === key ? saved : { key, sort: { id: modelLevel ? "modelRank" : "rank", down: false }, size: PAGE, all: false, from: null };
  const { sort, size, all } = now;
  const change = (part: Partial<TableState>) => save({ ...now, ...part });
  const body = useRef<HTMLTableSectionElement>(null);
  const next = useRef(0);
  // After "Show more", carry on from the first new row. The button may have gone.
  useEffect(() => { if (next.current) body.current?.querySelectorAll<HTMLElement>("th button")[next.current]?.focus(); next.current = 0; }, [size]);
  // Back from the map: carry on from the square that was opened.
  useEffect(() => {
    if (now.from === null) return;
    body.current?.querySelector<HTMLElement>(`[data-c="${now.from}"]`)?.focus();
    change({ from: null });
  }, []);

  const columns: Column[] = [
    { id: "near", name: "Square", value: (c) => `${r.squares[c].near} ${r.squares[c].ref}`, low: true },
    ...(view === "forecast" && f ? [
      modelLevel
        ? { id: "level", name: "Model shading", value: (c) => modelLevel[c], show: (c) => (f.model[c] < LEAST ? "Under 0.1" : MODEL_LEVELS[modelLevel[c]]) }
        : { id: "level", name: "Shading", value: (c) => f.level[c], show: (c) => (f.average[c] ? LEVELS[f.level[c]] : "None") },
      { id: "average", name: "12-month average (recommended)", value: (c) => f.average[c], show: (c) => number(f.average[c]) },
      { id: "rank", name: "Average rank", value: (c) => f.averageRank[c], low: true },
      { id: "model", name: "Model", value: (c) => f.model[c], show: (c) => number(f.model[c]) },
      { id: "modelRank", name: "Model rank", value: (c) => f.modelRank[c], low: true },
      { id: "last", name: "Last month", value: (c) => history.at(-1)![c] },
    ] satisfies Column[] : [
      { id: "count", name: "Incidents", value: (c) => recorded[c] },
      { id: "rank", name: "Rank", value: (c) => recordedRank[c], low: true },
    ] satisfies Column[]),
  ];
  const by = columns.find((c) => c.id === sort.id)!;
  const listed = (c: number) => (modelLevel && f ? f.model[c] >= LEAST : (view === "forecast" && f ? f.average : recorded)[c] > 0);
  const rows = r.squares.map((_, c) => c).filter((c) => all || listed(c)).sort((a, b) => {
    const x = by.value(a), y = by.value(b);
    const d = typeof x === "string" ? x.localeCompare(y as string, "en", { numeric: true }) : x - (y as number);
    return (sort.down ? -d : d) || a - b;
  });
  const shown = rows.slice(0, size);

  return (
    <>
      <label className="check"><input type="checkbox" checked={all} onChange={(e) => change({ all: e.target.checked })} />
        {modelLevel ? "Include squares the model puts under 0.1" : "Include squares with no recorded incidents"}</label>
      <div className="wrap" role="region" aria-label="Table of squares" tabIndex={0}>
        <table>
          <caption>{caption}</caption>
          <thead>
            <tr>{columns.map((c) => (
              <th key={c.id} scope="col" aria-sort={sort.id === c.id ? (sort.down ? "descending" : "ascending") : undefined}>
                <button onClick={() => change({ sort: { id: c.id, down: sort.id === c.id ? !sort.down : !c.low } })}>
                  {c.name}<span aria-hidden="true">{sort.id === c.id ? (sort.down ? " ↓" : " ↑") : ""}</span>
                </button>
              </th>))}
            </tr>
          </thead>
          <tbody ref={body}>
            {shown.map((c) => (
              <tr key={c} className={c === cell ? "on" : ""}>
                <th scope="row"><button data-c={c} onClick={() => { change({ from: c }); onPick(c); }} aria-current={c === cell || undefined}>Near {r.squares[c].near}, {r.squares[c].ref}</button></th>
                {columns.slice(1).map((k) => <td key={k.id} data-l={k.name}>{k.show ? k.show(c) : k.value(c)}</td>)}
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <p className="more"><span role="status">Showing {shown.length} of {rows.length} squares.</span>
        {shown.length < rows.length && <button onClick={() => { next.current = shown.length; change({ size: size + 50 }); }}>Show 50 more</button>}</p>
    </>
  );
}
