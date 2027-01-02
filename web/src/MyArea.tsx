import { useMemo, useState } from "react";
import { remember, remembered, tipFor, usual } from "./area";
import { AVERAGE, type Release } from "./data";
import { Page } from "./Page";
import { about, lower, month, number } from "./words";

const whole = (v: number) => `${Math.round(v * 100)}%`;
const list = (names: string[]) => (names.length < 2 ? names.join("") : `${names.slice(0, -1).join(", ")} and ${names.at(-1)}`);

export function MyArea({ r, onMap }: { r: Release; onMap: (cell: number) => void }) {
  const [name, setName] = useState(() => remembered(r));
  const { areas } = r.tests.learning.seasonal;
  const choose = (to: string) => { setName(to); remember(to); };
  return (
    <Page id="area-title" title="My area">
      <p className="lead">What police usually record in your part of Durham, and one thing you can do.</p>
      <div className="bar">
        <label>Area
          <select value={name} onChange={(e) => choose(e.target.value)}>
            <option value="">Choose an area</option>
            {areas.map((a) => a.name).sort().map((a) => <option key={a}>{a}</option>)}
          </select>
        </label>
      </div>
      <p className="m">{name ? "Remembered on this device only. To forget it, go back to \"Choose an area\"." : "Your choice is remembered on this device only."}</p>
      <div role="status" className="sr">{name && `Showing ${name}`}</div>
      {name && <Area r={r} area={areas.findIndex((a) => a.name === name)} onMap={onMap} />}
    </Page>
  );
}

function Area({ r, area, onMap }: { r: Release; area: number; onMap: (cell: number) => void }) {
  const { areas, squares, types, from, to, months } = r.tests.learning.seasonal;
  const rows = useMemo(() => usual(r, area), [r, area]);
  const tip = useMemo(() => tipFor(r, area), [r, area]);
  const sites = [...new Set(r.squares.filter((s, c) => s.site && squares[c] === area).map((s) => s.site![0]))];
  const better = Object.keys(types).filter((t) => types[t].use !== AVERAGE).map(lower);
  const top = rows.slice(0, 3).filter((u) => u.average > 0);
  const span = `${month(r.months.at(-12)!)} to ${month(r.version.lastMonth)}`;
  return (
    <>
      <div className="cols mine">
        <section aria-labelledby="usual-title">
          <h3 id="usual-title">Recorded most in {areas[area].name}</h3>
          <p className="m">A usual month, from the average of {span}.</p>
          <ol className="most">{top.map((u) => <li key={u.type}><b>{about(u.average)}</b><span>{lower(u.type)}</span></li>)}</ol>
          <p className="caveat"><b>Counts, not your personal risk.</b> Busy places record more.</p>
        </section>
        {tip && (
          <section aria-labelledby="tip-title" className="do">
            <h3 id="tip-title">One thing to do</h3>
            <p className="lead">{tip.words}</p>
            <p className="m">Why this one: over the last {r.months.length / 12} years, {whole(tip.here)} of the incidents counted here were {lower(tip.type)}, {tip.here > tip.city ? "against" : "close to the"} {whole(tip.city)} across the city.</p>
            <p>In an emergency call 999. To report something that has already happened, call 101.</p>
          </section>
        )}
      </div>
      <p className="row"><button onClick={() => onMap(areas[area].centre)}>See it on the map</button></p>
      <section className="part" aria-labelledby="month-title">
        <h3 id="month-title">Does it change with the month?</h3>
        <p>Not in a way this project could prove, so the figures here are the same for every month. It tested {Object.keys(types).length} incident types on {months} months of police data. A simple seasonal average did not clearly beat the plain average for any of them.</p>
      </section>
      <details>
        <summary>All {rows.length} incident types</summary>
        <div className="wrap far">
          <table>
            <caption>Recorded incidents a month in {areas[area].name}, {span}</caption>
            <thead><tr><th scope="col">Type</th><th scope="col">Average</th><th scope="col">Quietest month</th><th scope="col">Busiest month</th></tr></thead>
            <tbody>{rows.map((u) => (
              <tr key={u.type}><th scope="row">{u.type}</th><td data-l="Average">{number(u.average)}</td><td data-l="Quietest month">{u.low}</td><td data-l="Busiest month">{u.high}</td></tr>
            ))}</tbody>
          </table>
        </div>
      </details>
      <details>
        <summary>How sure is this?</summary>
        <ul className="plain">
          <li><b>The average is a guide.</b> Real months go above and below it, as the quietest and busiest months show.</li>
          <li><b>Machine learning did a little better for {list(better)},</b> tested on {month(from)} to {month(to)}. The gain was {list(better.map((t) => whole(types[Object.keys(types).find((k) => lower(k) === t)!].ml)))} less error, and it did not look seasonal, so this page keeps to the average.</li>
          <li><b>Students leave outside term time.</b> Fewer people in an area can mean fewer incidents, with no change in anyone's risk.</li>
          {sites.length > 0 && <li><b>Some counts belong to one site.</b> In some squares here, most incidents are placed at {list(sites)}, and may have happened inside. They are in the figures above, but were not used to pick the tip.</li>}
          <li><b>Left out:</b> drugs and weapons, which partly reflect where police search, "other crime", and anything nobody reported.</li>
          <li><b>Areas are approximate.</b> Each 250 m square joins the area of its nearest named place. They are not official boundaries.</li>
        </ul>
      </details>
    </>
  );
}
