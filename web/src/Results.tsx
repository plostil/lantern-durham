import { useState } from "react";
import { AVERAGE, FIRST, live, MODEL, type Judged, type Monthly, type Release, type Verdict } from "./data";
import { Page } from "./Page";
import { lower, month, percent, shortMonth } from "./words";

const NAMES: Record<string, string> = {
  [AVERAGE]: "12-month average", [MODEL]: "Machine learning model", [FIRST]: "First version of the model", "Poisson regression": "A simpler kind of model",
  "Fading average": "Average that favours recent months", "All earlier months": "Average of all earlier months", "Last month": "Repeat last month",
  "Same month last year": "Repeat the same month last year",
};
/** A gap between two shares, in percentage points with its sign. */
const points = (v: number) => `${v < 0 ? "−" : "+"}${Math.abs(v * 100).toFixed(1)}`;
const mean = (d: Monthly[]) => d.reduce((a, m) => a + m.model - m.average, 0) / d.length;

export function Results({ r }: { r: Release }) {
  const { recent, older, learning: { final, groups: ours, ahead } } = r.tests;
  const v = r.version, f = final.verdict;
  const top = Math.round(r.squares.length * 0.05);
  const won = Object.entries(older.leads).filter(([, v]) => v.result === "model").sort((a, b) => b[1].mean_gap - a[1].mean_gap);
  const groups = (recent.groups ?? []).filter((g) => g.method === AVERAGE).map((g) => ({ ...g, hits: g.per_month * g.right, model: ours.find((o) => o.group === g.group)! }));
  const worst = groups.find((g) => g.group.startsWith("Most")), best = groups.find((g) => g.group.startsWith("Least")) ?? groups[0];
  const hits = groups.reduce((a, g) => a + g.hits, 0);
  const yardsticks: [string, number][] = [["Best possible with hindsight", final.best],
    ...Object.entries(final.share).map(([k, s]) => [NAMES[k] ?? k, s] as [string, number]), [`Any ${top} squares at random`, top / r.squares.length]];
  const near = ahead.tests[0].counts[0], shown = ahead.tests.slice(1), lags = shown.map((t) => t.average), spread = shown.flatMap((t) => [t.average, t.model]);
  const early = final.monthly.slice(0, 12), since = final.monthly.slice(12);
  return (
    // The wording on this page describes a tie one month ahead and a mixed result further on. A test fails if either changes, so that it is rewritten.
    <Page id="results-title" title="Machine learning wins sometimes, but not at every distance">
      <div className="stats">
        <div className="stat avg"><span>12-month average</span><b>{percent(final.share[AVERAGE])}</b><span>of incidents caught</span><strong>Recommended</strong></div>
        <div className="stat mod"><span>Machine learning model</span><b>{percent(final.share[MODEL])}</b><span>of incidents caught</span></div>
        <div className="stat"><span>Lead</span><b>{points(f.gap)}</b><span>points over {f.months} test months. It could be anywhere from {points(f.low)} to {points(f.high)}.</span></div>
      </div>
      <p className="lead"><b>What the score means:</b> these are for one month ahead. Each method picks {top} squares, 5% of the map, before the month starts. About {Math.round(final.share[AVERAGE] * 100)} in every 100 incidents then happened inside them.</p>

      <div className="cols">
        <section aria-labelledby="rule-title">
          <h3 id="rule-title">Why the average is still recommended</h3>
          <p>Two conditions were set before the test. The model had to meet both.</p>
          <div className="rule">
            <h4>1. Win more than half of the months <em>Met</em></h4>
            <Wins v={f} />
          </div>
          <div className="rule">
            <h4>2. A lead too big to be luck <em className="no">Not met</em></h4>
            <Margin v={f} />
            <p className="m">The bar shows where the true lead probably lies. It crosses zero, so there may be no lead at all.</p>
          </div>
        </section>
        <section aria-labelledby="months-title">
          <h3 id="months-title">Month by month</h3>
          <Gaps data={final.monthly} />
          <p>Most of the lead came in the first year ({points(mean(early))} points). In the {since.length / 12} years since, it averages {points(mean(since))}.</p>
        </section>
      </div>

      <section className="part" aria-labelledby="far-title">
        <h3 id="far-title">Does it still work further ahead?</h3>
        <p>
          Police data comes out about two months late, so forecasting the current month means looking two or more months ahead.
          The model was proven better three to five months ahead, by up to {(Math.max(...shown.map((t) => t.verdict.gap)) * 100).toFixed(1)} points, and level at two and six. Both methods were tested at each distance, on the same {f.months} months. They caught {percent(Math.min(...spread))} to {percent(Math.max(...spread))} of
          incidents{Math.min(...lags) < final.share[AVERAGE] ? `, against ${percent(final.share[AVERAGE])} for the average one month ahead` : ""}.
        </p>
        <div className="wrap">
          <table className="far">
            <thead><tr><th scope="col">Forecast</th><th scope="col">Average</th><th scope="col">Model</th><th scope="col">Months the model won</th><th scope="col">Proven better?</th></tr></thead>
            <tbody>{shown.map((t) => (
              <tr key={t.lead}>
                <th scope="row">{t.lead} months ahead</th>
                <td data-l="Average">{percent(t.average)}</td><td data-l="Model">{percent(t.model)}</td>
                <td data-l="Months the model won">{t.verdict.wins} of {t.verdict.months}</td>
                <td data-l="Proven better?">{t.verdict.result === "better" ? "Yes" : "No"}</td>
              </tr>))}</tbody>
          </table>
        </div>
        <p className="m">The site would recommend the model only if it were proven better at every distance. That rule was fixed before these tests were run. The leads are small, and testing five distances gives more chances of a lucky one.</p>
      </section>

      {groups.length > 0 && (
        <section className="part" aria-labelledby="fair-title">
          <h3 id="fair-title">Is it fair to every neighbourhood?</h3>
          <p>
            Not equally. Each month about {Math.round(hits)} of the {top} squares the average highlights turn out to be among the {top} busiest. The rest are false alarms.
            {" "}{worst && `In the most deprived neighbourhoods, ${Math.round((1 - worst.right) * 100)}% of highlights are false alarms, against ${Math.round((1 - best.right) * 100)}% in the least deprived.`}
            {worst && ` For the model it is ${Math.round((1 - worst.model.right) * 100)}% against ${Math.round((1 - best.model.right) * 100)}%.`}
          </p>
          <div className="wrap" role="region" aria-label="False alarms and misses by neighbourhood" tabIndex={0}>
            <table className="fair">
              <thead><tr><th scope="col">Neighbourhoods</th><th scope="col">Squares highlighted a month</th><th scope="col">False alarms</th><th scope="col">Busiest squares missed</th></tr></thead>
              <tbody>{groups.map((g) => (
                <tr key={g.group}>
                  <th scope="row">{g.group}</th>
                  <td data-l="Squares highlighted a month">{g.per_month.toFixed(1)}</td>
                  <td data-l="False alarms"><Share v={1 - g.right} /></td>
                  <td data-l="Busiest squares missed"><Share v={1 - g.hits / g.busiest_month} /></td>
                </tr>))}</tbody>
            </table>
          </div>
          <p className="m">The table is for the recommended average one month ahead, over the latest {recent.verdict.months} months. Groups use England's 2025 deprivation index, which is itself partly built from police-recorded crime.</p>
          <p className="warning"><b>Never use a forecast to justify stopping or searching anyone.</b> It is about places, but it can still affect the people who live there.</p>
        </section>
      )}

      <h3 className="more-title">More about the tests</h3>
      <details>
        <summary>What these tests do not show</summary>
        <ul className="plain">
          <li><b>Whether the model's counts are right.</b> The score is about picking squares. The model's counts ran low in the busiest ones, so they are now corrected from its past forecasts. On later months that took them from {Math.round(near.model * 100)} to {Math.round(near.corrected * 100)} forecast for every 100 recorded, in squares with {near.from} or more a month. The correction never changes which squares are picked.</li>
          <li><b>Whether using it helps.</b> They measure forecasting, not whether acting on a forecast prevents anything.</li>
          <li><b>How much really happened.</b> They compare against recorded incidents. Many are never reported.</li>
          <li><b>Whether police record evenly.</b> If one area is recorded more closely, every method will repeat that.</li>
        </ul>
      </details>

      <details>
        <summary>Compared with other methods</summary>
        <p>Share of incidents caught, {month(final.from)} to {month(final.to)}. Much of the space above the top methods is chance, which nothing can forecast.</p>
        <div className="yard">{yardsticks.map(([name, s]) => (
          <div key={name} className={`bar-row ${name === NAMES[AVERAGE] ? "avg" : name === NAMES[MODEL] ? "mod" : ""}`}>
            <span>{name}</span><b>{percent(s)}</b><i aria-hidden="true"><u style={{ width: `${s * 100}%` }} /></i>
          </div>))}</div>
      </details>
      <details>
        <summary>How the model was chosen and tested</summary>
        <ul className="plain">
          <li>Dozens of ideas were compared on {month(older.from)} to October 2022. One was chosen and published.</li>
          <li>It was then scored once on the {f.months} later months. How it picks squares has not been changed since.</li>
          <li>Older methods had already been scored on those months, so they were not completely unseen. The forecasts from {month(v.forecastMonth)} on were saved before police published those months, so they will be.</li>
          <li>Against the average that favours recent months, the model won {final.fading.wins}, tied {final.fading.ties} and lost {final.fading.losses}. That lead is not proven either.</li>
        </ul>
      </details>
      <details>
        <summary>The first version of the model</summary>
        <p>It learned from the city alone, with eight inputs, and did no better than the average in two tests. It needed to win more than half of the months.</p>
        <div className="wins"><h4>Latest {recent.verdict.months} months</h4><Wins v={recent.verdict} /></div>
        <div className="wins"><h4>{older.verdict.months} older months, to {month(older.to)}</h4><Wins v={older.verdict} /></div>
        <p>It still makes the model's forecasts for single incident types, because the new version has only been tested on all types together.</p>
      </details>
      <details>
        <summary>Burglary and other theft</summary>
        <p>
          On older data the first version did beat the 12-month average
          for {won.map(([t, v]) => `${lower(t)} (by ${(v.mean_gap * 100).toFixed(1)} percentage points)`).join(" and ")}. A plain average of all
          earlier months did as well for both, so machine learning has not been shown to be needed there either.
        </p>
      </details>
      <details>
        <summary>Which model and data made these figures</summary>
        <dl className="version">
          <dt>Police data</dt><dd>{month(r.tests.learning.firstMonth)} to {month(v.lastMonth)}, fingerprint {v.data.slice(0, 8)}</dd>
          <dt>Model</dt><dd>{v.method}{v.code && `, code version ${v.code.slice(0, 7)}`}</dd>
          <dt>Read from</dt><dd>{live ? "The project database" : "A file saved with this page"}</dd>
        </dl>
      </details>
    </Page>
  );
}

const Share = ({ v }: { v: number }) => <span className="share"><i aria-hidden="true"><u style={{ width: `${v * 100}%` }} /></i>{Math.round(v * 100)}%</span>;

function Wins({ v }: { v: Verdict }) {
  const part = (n: number) => ({ width: `${(n / v.months) * 100}%` });
  return (
    <>
      <div className="strip" aria-hidden="true">
        <i className="won" style={part(v.wins)} /><i className="tied" style={part(v.ties)} /><i className="lost" style={part(v.losses)} />
        <u style={{ left: `${(v.needed / v.months) * 100}%` }} />
      </div>
      <p className="m">Model won {v.wins}, tied {v.ties}, lost {v.losses}. It needed {v.needed} wins, marked by the line.</p>
    </>
  );
}

/** The interval for the average monthly lead, on a scale from one point behind to one point ahead, or wider if needed. */
function Margin({ v }: { v: Judged }) {
  const end = Math.ceil(Math.max(0.01, Math.abs(v.low), Math.abs(v.high)) * 100) / 100;
  const at = (x: number) => `${((x + end) / (2 * end)) * 100}%`;
  return (
    <div className="margin" aria-hidden="true">
      <div><i style={{ left: at(v.low), right: `calc(100% - ${at(v.high)})` }} /><u /><b style={{ left: at(v.gap) }} /></div>
      <p className="m"><span>{Math.round(end * 100)} point behind</span><span>No lead</span><span>{Math.round(end * 100)} point ahead</span></p>
    </div>
  );
}

/** One bar for each month: how far the model was ahead of the average, or behind it. */
function Gaps({ data }: { data: Monthly[] }) {
  const [at, setAt] = useState<number | null>(null);
  const gaps = data.map((d) => d.model - d.average);
  const end = Math.ceil(Math.max(...gaps.map(Math.abs)) * 100) / 100;
  const W = 480, H = 230, L = 38, R = 6, T = 12, B = 32, step = (W - L - R) / data.length;
  const y = (g: number) => T + ((end - g) / (2 * end)) * (H - T - B);
  const d = at === null ? null : data[at];
  return (
    <>
      <ul className="key" aria-hidden="true"><li><i className="mod" />Model ahead</li><li><i className="avg" />Average ahead</li><li>No bar: level</li></ul>
      <svg className="months" viewBox={`0 0 ${W} ${H}`} aria-hidden="true" onPointerLeave={(e) => { if (e.pointerType === "mouse") setAt(null); }}>
        {[end, 0, -end].map((g) => <g key={g}><line x1={L} x2={W - R} y1={y(g)} y2={y(g)} /><text x={L - 6} y={y(g) + 5} textAnchor="end">{g ? points(g).replace(".0", "") : "0"}</text></g>)}
        {data.map((m, i) => (
          <g key={m.month} className={at === i ? "on" : ""} onPointerEnter={() => setAt(i)} onPointerDown={() => setAt(i)}>
            <rect className="hit" x={L + i * step} y={T} width={step} height={H - T - B} />
            {gaps[i] !== 0 && <rect className={gaps[i] > 0 ? "mod" : "avg"} x={L + i * step + 1} y={y(Math.max(gaps[i], 0))} width={step - 2} height={Math.max(Math.abs(y(0) - y(gaps[i])), 0.5)} />}
            {i % 12 === 0 && <text x={L + i * step} y={H - 8}>{shortMonth(m.month)}</text>}
          </g>))}
      </svg>
      <p className="m" aria-hidden="true">{d ? `${month(d.month)}: average ${percent(d.average)}, model ${percent(d.model)}` : "The model's lead each month, in percentage points."}</p>
      <details>
        <summary>Monthly scores</summary>
        <table><thead><tr><th scope="col">Month</th><th scope="col">Average</th><th scope="col">Model</th></tr></thead>
          <tbody>{data.map((m) => <tr key={m.month}><th scope="row">{month(m.month)}</th><td data-l="Average">{percent(m.average)}</td><td data-l="Model">{percent(m.model)}</td></tr>)}</tbody></table>
      </details>
    </>
  );
}
