import { MODEL, type Release } from "./data";
import { Page } from "./Page";
import { Search } from "./Search";
import { month, number, percent, place, plural } from "./words";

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

export function Learning({ r, cell, onPick }: { r: Release; cell: number; onPick: (cell: number) => void }) {
  const { trees, months, examples, inputs, growing } = r.tests.learning;
  const full = r.tests.recent.share[MODEL];
  const own = inputs.filter((i) => !SHARED.includes(i.name));
  const path = growing.forecast.map((f) => f[cell]);
  const most = Math.max(...path, 0.01);
  const steps = [
    ["1", "Learn", `${examples.toLocaleString("en-GB")} examples from past police counts`],
    ["2", "Build", `${trees} small decision trees, each correcting the last`],
    ["3", "Forecast", `${r.squares.length} squares for ${month(r.version.forecastMonth)}`],
    ["4", "Test", "against a simple 12-month average"],
  ];
  return (
    <Page id="learning-title" title="How the machine learning works">
      <ol className="flow">{steps.map(([n, h, t]) => <li key={n}><b aria-hidden="true">{n}</b><h3>{h}</h3><p>{t}</p></li>)}</ol>
      <p className="lead"><b>The verdict:</b> the model did not clearly beat the simple average, so this site recommends the average. <a href="#results">See the results</a>.</p>

      <div className="cols">
        <section aria-labelledby="grow-title">
          <h3 id="grow-title">Watch a forecast take shape</h3>
          <p>These are the model's real forecasts for one square as trees are added. Early figures are rough. Each later tree adjusts them up or down.</p>
          <Search r={r} onPick={onPick} label="Try another street, area or square" />
          <div role="status"><h4>{place(r, cell)}</h4></div>
          <div className="yard">{path.map((v, i) => (
            <div key={growing.steps[i]} className={i === path.length - 1 ? "bar-row mod" : "bar-row"}>
              <span>After {plural(growing.steps[i], "tree")}</span><b>{number(v)}</b><i aria-hidden="true"><u style={{ width: `${(v / most) * 100}%` }} /></i>
            </div>))}</div>
          <p className="m">Incidents forecast for {month(r.version.forecastMonth)}. The 12-month average for this square is {number(r.forecasts.all.average[cell])}, and that is the recommended figure.</p>
        </section>
        <section aria-labelledby="inputs-title">
          <h3 id="inputs-title">What the model depends on</h3>
          <p>One input at a time was scrambled, and the model was scored again. The further the score drops, the more the model needs that input.</p>
          <div className="yard">
            <div className="bar-row mod"><span>Nothing scrambled</span><b>{percent(full)}</b><i aria-hidden="true"><u style={{ width: `${full * 100}%` }} /></i></div>
            {own.map((i) => (
              <div className="bar-row" key={i.name}><span>{INPUTS[i.name] ?? i.name}</span><b>{percent(full - i.drop)}</b>
                <i aria-hidden="true"><u style={{ width: `${(full - i.drop) * 100}%` }} /></i></div>
            ))}
          </div>
          <p className="m">Share of incidents caught in the {r.tests.recent.verdict.months} test months.</p>
          {own[0].name === "Last 12 months" && <p>
            The score collapses when the last 12 months are scrambled, so the model leans on them most. They are all the simple average uses, which helps explain why the two score alike.
          </p>}
        </section>
      </div>

      <details>
        <summary>Technical detail</summary>
        <ul className="plain">
          <li><b>Method:</b> {r.version.method}. Each tree asks up to three questions in a row.</li>
          <li><b>Training:</b> {r.squares.length} squares in each of {plural(months, "month")} to {month(r.version.lastMonth)}. Each example pairs what was known beforehand with the number of incidents then recorded.</li>
          <li><b>Scope:</b> these figures are for all types together, leaving out drugs and weapons. Each incident type with a forecast has its own model, trained the same way.</li>
          <li><b>Reading the scores:</b> inputs overlap, so a small drop does not mean an input is useless, and a model trained without one could lean on the others instead. A score slightly above the full model's is chance.</li>
          <li><b>Not measured:</b> the model also uses the time of year and the city-wide level. Those are the same for every square, so scrambling between squares can't test them.</li>
        </ul>
      </details>
    </Page>
  );
}
