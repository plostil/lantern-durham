import type { Release } from "./data";
import { Page } from "./Page";
import { month, plural } from "./words";

// The eight inputs, named in model.py, in words a visitor can follow.
const INPUTS: Record<string, string> = {
  "Last month": "Incidents here last month",
  "Last 3 months": "Incidents here in the last 3 months",
  "Last 12 months": "Incidents here in the last 12 months",
  "Nearby, 3 months": "Neighbouring squares, last 3 months",
  "Nearby, 12 months": "Neighbouring squares, last 12 months",
  "Same month last year": "Incidents here in the same month last year",
  "Time of year": "Time of year",
  "City-wide level": "City-wide level",
};
const SHARED = ["Time of year", "City-wide level"]; // the same for every square, so shuffling between squares changes nothing

export function Learning({ r }: { r: Release }) {
  const { trees, months, examples, inputs } = r.tests.learning;
  const own = inputs.filter((i) => !SHARED.includes(i.name));
  const most = Math.max(...own.map((i) => i.drop));
  const points = (v: number) => (v * 100).toFixed(1).replace(/^-0\.0$/, "0.0");
  return (
    <Page id="learning-title" title="How the machine learning works">
        <p>In testing, the model did not clearly beat a simple 12-month average, so this site recommends the average. <a href="#results">See the results</a>.</p>
        <p>These figures are for all types together, leaving out drugs and weapons. Each incident type with a forecast has its own model, trained the same way.</p>
        <div className="learn">
          <ol>
            <li><h3>It learns from past months</h3>
              <p>The model studied {examples.toLocaleString("en-GB")} examples: {r.squares.length} squares in each of {plural(months, "month")} to {month(r.version.lastMonth)}.
                Each example pairs what was known beforehand with the number of incidents then recorded.</p></li>
            <li><h3>It builds {trees} small decision trees</h3>
              <p>Each tree asks up to three questions in a row, such as how many incidents were recorded here in the last 3 months. Each new tree corrects what the earlier ones got wrong.
                The method is called gradient boosting.</p></li>
            <li><h3>It forecasts every square</h3>
              <p>The trees' answers are combined into an expected number of incidents for each square in {month(r.version.forecastMonth)}. Squares are then ranked from highest to lowest.</p></li>
          </ol>
          <div>
            <h3>What it relies on most</h3>
            <p className="m">Each input was shuffled between squares in the {r.tests.recent.verdict.months} test months. The bigger the fall in incidents caught, in percentage points, the more the model relied on it.</p>
            {own.map((i) => (
              <div className="bar-row" key={i.name}><span>{INPUTS[i.name] ?? i.name}</span><b>{points(i.drop)}</b>
                <i aria-hidden="true"><u style={{ width: `${(Math.max(i.drop, 0) / most) * 100}%` }} /></i></div>
            ))}
            {own[0].name === "Last 12 months" && <p>
              This helps explain why the two methods score so closely: the model leans mostly on the last 12 months, which is all the 12-month average uses.
            </p>}
            <p className="m">The other inputs hold much of the same information, so a low figure does not mean an input is useless. The model also uses the time of year and the city-wide level. Those are the same for every square, so this check can't measure them.</p>
          </div>
        </div>
    </Page>
  );
}
