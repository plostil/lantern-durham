import { useMemo, useState } from "react";
import { ALL, byMonth, total, type Release } from "./data";
import { today } from "./levels";
import { Page } from "./Page";
import { lower, month, MONTHS, number, plural, TIPS } from "./words";

const CITY = "Whole city", KEY = "lantern-area";
/** The area is remembered on this device only. Some browsers refuse storage, and the page works without it. */
const recall = () => { try { return localStorage.getItem(KEY); } catch { return null; } };
const remember = (area: string) => { try { if (area === CITY) localStorage.removeItem(KEY); else localStorage.setItem(KEY, area); } catch { /* not remembered */ } };

type Row = { name: string; series: number[] };

/** Recorded incidents by type for one area or the whole city, one figure for each published month. Drugs and weapons are left out, as in every total. */
export function areaRows(r: Release, area: string): Row[] {
  const { areas, area: of } = r.tests.learning.seasonal, n = areas.indexOf(area);
  return r.types.filter((t) => !t.policeLed).map((t) => {
    const series = r.months.map(() => 0);
    for (const [cell, m, k] of r.counts[t.name] ?? []) if (n < 0 || of[cell] === n) series[m] += k;
    return { name: t.name, series };
  });
}
const sum = (v: number[]) => v.reduce((a, b) => a + b, 0);

export function MyArea({ r, onMap }: { r: Release; onMap: (cell: number) => void }) {
  const { areas, area: of } = r.tests.learning.seasonal;
  const [area, setArea] = useState(() => { const a = recall(); return a && areas.includes(a) ? a : CITY; });
  const [at, setAt] = useState(() => +today().slice(5) - 1);
  const [view, setView] = useState<"month" | "year">("month");
  const rows = useMemo(() => areaRows(r, area), [r, area]);
  const inArea = (c: number) => area === CITY || of[c] === areas.indexOf(area);
  const site = r.squares.some((s, c) => s.site && inArea(c));
  const where = area === CITY ? "Durham City" : area;

  function toMap() {
    const year = total(byMonth(r, ALL).slice(-12));
    onMap(year.reduce((best, v, c) => (inArea(c) && (best < 0 || v > year[best]) ? c : best), -1));
  }

  return (
    <Page id="area-title" title="My area">
      <p className="hide">What police recorded in one part of the city, for the time of year you choose.</p>
      <div className="bar hide">
        <label>Area
          <select value={area} onChange={(e) => { setArea(e.target.value); remember(e.target.value); }}>
            {[CITY, ...areas].map((a) => <option key={a}>{a}</option>)}
          </select>
        </label>
        {view === "month" && <label>Month
          <select value={at} onChange={(e) => setAt(+e.target.value)}>
            {MONTHS.map((m, i) => <option key={m} value={i}>{m}{i === +today().slice(5) - 1 ? " (this month)" : ""}</option>)}
          </select>
        </label>}
        <div role="group" aria-label="What to show" className="seg">
          <button aria-pressed={view === "month"} onClick={() => setView("month")}>One month</button>
          <button aria-pressed={view === "year"} onClick={() => setView("year")}>Year planner</button>
        </div>
      </div>
      <p className="caveat"><b>Past records, not a forecast or your personal risk.</b> Busy places record more.</p>
      {view === "month" ? <OneMonth r={r} rows={rows} at={at} where={where} /> : <Planner r={r} rows={rows} where={where} />}
      <div className="row hide">
        <button onClick={toMap}>{area === CITY ? "See the city on the map" : "See this area on the map"}</button>
        {view === "year" && <button onClick={() => print()}>Print</button>}
      </div>
      <details className="facts hide">
        <summary>How to read these figures</summary>
        <Notes r={r} />
      </details>
      <p className="m">Recorded counts from data.police.uk, {month(r.months[0])} to {month(r.months.at(-1)!)}. Drugs and weapons are left out because those records partly reflect where police search. Student numbers change with term dates, which affects counts.</p>
      {site && <p className="m">Some incidents here sit on a police map point for a prison, hospital or police station, and may not have happened on the street.</p>}
    </Page>
  );
}

function OneMonth({ r, rows, at, where }: { r: Release; rows: Row[]; at: number; where: string }) {
  const years = r.months.map((m, i) => [m, i] as const).filter(([m]) => +m.slice(5) - 1 === at);
  const listed = rows.map((t) => ({ ...t, past: years.map(([, i]) => t.series[i]), usual: sum(t.series.slice(-12)) / 12 }))
    .filter((t) => sum(t.series) > 0).sort((a, b) => sum(b.past) - sum(a.past) || b.usual - a.usual);
  // Shop theft is for shops to act on, so it never takes a visitor's place on the list.
  const tips = listed.filter((t) => TIPS[t.name] && t.name !== "Shoplifting" && sum(t.past) > 0).slice(0, 3);
  const all = { name: "All of these", past: years.map((_, y) => sum(listed.map((t) => t.past[y]))), usual: sum(listed.map((t) => t.usual)) };
  return (
    <>
      <h3>{MONTHS[at]} in {where}</h3>
      <p className="sr" role="status">{`Showing ${MONTHS[at]} in ${where}`}</p>
      {tips.length > 0 && <div className="do">
        <h4>What to do in {MONTHS[at]}</h4>
        <ul>{tips.map((t) => <li key={t.name}><b>{t.name}:</b> {TIPS[t.name]}</li>)}</ul>
        <p className="m">For the types recorded most here in that month over the last three years, leaving out shoplifting.</p>
      </div>}
      <div className="wrap far">
        <table>
          <caption>Incidents recorded each {MONTHS[at]}, most first</caption>
          <thead><tr><th scope="col">Type</th>{years.map(([m]) => <th key={m} scope="col">{month(m)}</th>)}<th scope="col">12-month average</th></tr></thead>
          <tbody>{[...listed, all].map((t) => (
            <tr key={t.name} className={t === all ? "on" : undefined}>
              <th scope="row">{t.name}</th>
              {t.past.map((v, y) => <td key={years[y][0]} data-l={month(years[y][0])}>{v}</td>)}
              <td data-l="12-month average">{number(t.usual)}</td>
            </tr>))}</tbody>
        </table>
      </div>
    </>
  );
}

function Planner({ r, rows, where }: { r: Release; rows: Row[]; where: string }) {
  const listed = rows.map((t) => ({ name: t.name, months: MONTHS.map((_, k) => sum(t.series.filter((_, i) => +r.months[i].slice(5) - 1 === k))) }))
    .filter((t) => sum(t.months) > 0).sort((a, b) => sum(b.months) - sum(a.months));
  return (
    <>
      <h3>Year planner for {where}</h3>
      <p className="sr" role="status">{`Showing the year planner for ${where}`}</p>
      <p className="m">Three years added together: {month(r.months[0])} to {month(r.months.at(-1)!)}. The three highest months for a type are bold and shaded, where there are at least 30 incidents and no tie for third. Small differences are often chance.</p>
      <div className="wrap planner" role="region" aria-label="Year planner table" tabIndex={0}>
        <table>
          <caption>Incidents recorded in each month of the year, {where}</caption>
          <thead><tr><th scope="col">Type</th>{MONTHS.map((m) => <th key={m} scope="col"><abbr title={m}>{m.slice(0, 3)}</abbr></th>)}<th scope="col">Total</th></tr></thead>
          <tbody>{listed.map((t) => {
            const high = highest(t.months);
            return <tr key={t.name}><th scope="row">{t.name}</th>{t.months.map((v, k) => <td key={k} className={v >= high ? "high" : undefined}>{v >= high ? <b>{v}</b> : v}</td>)}<td>{sum(t.months)}</td></tr>;
          })}</tbody>
        </table>
      </div>
    </>
  );
}

/** The lowest count that is marked: the third highest month, if it stands clear of the fourth and there are enough incidents to say. */
export function highest(months: number[]) {
  const s = [...months].sort((a, b) => b - a);
  return sum(months) >= 30 && s[2] > s[3] ? s[2] : Infinity;
}

function Notes({ r }: { r: Release }) {
  const { types, from, to } = r.tests.learning.seasonal;
  const passed = types.filter((t) => t.method !== "12-month average");
  const items = [
    ["Why is there no forecast for the month?", `It was tested and mostly did not work. On ${month(from)} to ${month(to)}, a simple seasonal forecast and a machine learning one were compared with the plain 12-month average for ${types.length} types. ${passed.length === 1 ? "Only one type" : `Only ${passed.length} types`} passed: ${passed.map((t) => `${lower(t.name)}, with just ${plural(t.recorded, "incident")} in those four years`).join("; ")}. So this page shows what was recorded and leaves the forecast to the map.`],
    ["Does a higher month mean the next one will be high?", "Not by itself. Counts in one area are small and jump about by chance. Look for the same pattern in all three years."],
    ["Why do counts change with the time of year?", "Partly because the number of people does. Students leave outside term time, and visitors come for events. There is no per-person rate."],
    ["How are the areas drawn?", "Each 250 m square belongs to its nearest named place, and nearby places are grouped. They are not wards or police beats, and they differ in size, so they should not be compared."],
    ["What is left out?", "Incidents nobody reported, and drugs and weapons offences, which partly reflect where police search."],
  ];
  return <dl className="answers">{items.map(([q, a]) => <div key={q}><dt>{q}</dt><dd>{a}</dd></div>)}</dl>;
}
