import { useState } from "react";
import { AVERAGE, type Release } from "./data";
import { ahead } from "./levels";
import { month } from "./words";

/** The questions a visitor should be able to answer without leaving the map. */
let unfolded = false; // the section moves when a tablet turns or a window is resized, and should stay as it was left

export function Facts({ r }: { r: Release }) {
  const [open] = useState(unfolded);
  const { older, learning: { final } } = r.tests;
  const { held, forecasts, from, to } = older.ranges.check;
  const { lastMonth } = r.version, months = ahead(r);
  const top = Math.round(r.squares.length * 0.05);
  const items = [
    ["Is this my chance of being a victim?", "No. It counts recorded incidents. Busy places record more partly because more people are there. There is no per-person rate, because nobody publishes how many people pass through each square."],
    ["What does highest counts mean?", `The square is among the ${top} with the most recorded incidents. It is not a judgement on the area or the people who live there.`],
    ["How reliable is it?", `In ${final.verdict.months} test months, the ${top} highlighted squares held about ${Math.round(final.share[AVERAGE] * 100)} in every 100 incidents. A likely range beside a forecast shows how far real months tend to fall from it. For all types together, the ranges held ${Math.round((held / forecasts) * 100)}% of the counts from ${month(from)} to ${month(to)}, months that played no part in setting them.`],
    ["How recent is it?", `Police data runs to ${month(lastMonth)}, and each month is published several weeks after it ends. To cover the gap, the site forecasts every month from ${month(months[0])} to ${month(months.at(-1)!)}, and opens on the current one.`],
    ["What is left out?", "Incidents nobody reported. Drugs and weapons offences are left out of the forecast because they partly reflect where police search. Their recorded counts are under incident type."],
    ["Who runs this?", "It is an independent project, not a police service. It must never be used to justify stopping or searching anyone."],
  ];
  return (
    <details open={open} onToggle={(e) => { unfolded = e.currentTarget.open; }} className="facts">
      {/* The browser reports a toggle a moment late, so note it at the click as well. */}
      <summary onClick={(e) => { unfolded = !(e.currentTarget.parentElement as HTMLDetailsElement).open; }}>How to read these figures</summary>
      <dl className="answers">{items.map(([q, a]) => <div key={q}><dt>{q}</dt><dd>{a}</dd></div>)}</dl>
    </details>
  );
}
