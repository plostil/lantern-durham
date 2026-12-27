import { MODEL, type Release } from "./data";
import { Page } from "./Page";
import { Search } from "./Search";
import { month, number, percent, place, plural } from "./words";

export function Learning({ r, cell, onPick }: { r: Release; cell: number; onPick: (cell: number) => void }) {
  const { trees, months, examples, firstMonth, inputs, growing, final } = r.tests.learning;
  const full = final.share[MODEL];
  const path = growing.forecast.map((f) => f[cell]);
  const most = Math.max(...path, 0.01);
  const steps = [
    ["1", "Learn", `${examples.toLocaleString("en-GB")} examples from police counts across the county`],
    ["2", "Build", `${trees} small decision trees, each correcting the last`],
    ["3", "Forecast", `${r.squares.length} squares for ${month(r.version.forecastMonth)}`],
    ["4", "Test", "against a simple 12-month average"],
  ];
  return (
    <Page id="learning-title" title="How the machine learning works">
      <ol className="flow">{steps.map(([n, h, t]) => <li key={n}><b aria-hidden="true">{n}</b><h3>{h}</h3><p>{t}</p></li>)}</ol>
      <p className="lead"><b>The verdict:</b> the model is slightly ahead of the simple average, but the lead could be luck, so this site recommends the average. <a href="#results">See the results</a>.</p>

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
          <p>One group of inputs at a time was scrambled, and the model was scored again. The further the score drops, the more the model needs that group.</p>
          <div className="yard">
            <div className="bar-row mod"><span>Nothing scrambled</span><b>{percent(full)}</b><i aria-hidden="true"><u style={{ width: `${full * 100}%` }} /></i></div>
            {inputs.map((i) => (
              <div className="bar-row" key={i.name}><span>{i.name}</span><b>{percent(full - i.drop)}</b>
                <i aria-hidden="true"><u style={{ width: `${(full - i.drop) * 100}%` }} /></i></div>
            ))}
          </div>
          <p className="m">Share of incidents caught in the {final.verdict.months} test months.</p>
          <p>What happened in the same square matters most. Nearly everything the model knows is a finer version of the 12-month average, which helps explain why the two score so alike.</p>
        </section>
      </div>

      <details>
        <summary>Technical detail</summary>
        <ul className="plain">
          <li><b>Method:</b> {r.version.method}. Each tree asks up to four questions in a row.</li>
          <li><b>Training:</b> every map square, plus others across the county with at least 12 earlier incidents, in each of {plural(months, "month")} to {month(r.version.lastMonth)}. Each example pairs what was known beforehand with the number of incidents then recorded. Police data starts in {month(firstMonth)}.</li>
          <li><b>Inputs:</b> 27 figures for each square, all worked out from past police counts: averages that fade over 1.5 to 36 months, neighbouring squares, each incident type, the time of year, how much the count varies and how long since the last incident.</li>
          <li><b>Scope:</b> all types together, leaving out drugs and weapons. Single incident types still use the first version of the model, because the new one has not been tested on them.</li>
          <li><b>Reading the scores:</b> groups overlap, so a small drop does not mean a group is useless. A model trained without one could lean on the others instead.</li>
        </ul>
      </details>
    </Page>
  );
}
