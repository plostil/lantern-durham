import { useState } from "react";
import { AVERAGE, live, MODEL, type Monthly, type Release, type Verdict } from "./data";
import { Page } from "./Page";
import { lower, month, percent, shortMonth } from "./words";

const NAMES: Record<string, string> = {
  [AVERAGE]: "12-month average", [MODEL]: "Machine learning model", "Poisson regression": "Second machine learning model",
  "All earlier months": "Average of all earlier months", "Last month": "Repeat last month", "Same month last year": "Repeat the same month last year",
};

export function Results({ r }: { r: Release }) {
  const { recent, older } = r.tests;
  const v = r.version;
  const top = Math.round(r.squares.length * 0.05);
  const gap = (recent.share[MODEL] - recent.share[AVERAGE]) * 100;
  const won = Object.entries(older.leads).filter(([, v]) => v.result === "model").sort((a, b) => b[1].mean_gap - a[1].mean_gap);
  const groups = (recent.groups ?? []).filter((g) => g.method === AVERAGE).map((g) => ({ ...g, hits: g.per_month * g.right }));
  const worst = groups.find((g) => g.group.startsWith("Most")), best = groups.find((g) => g.group.startsWith("Least")) ?? groups[0];
  const hits = groups.reduce((a, g) => a + g.hits, 0);
  const yardsticks: [string, number][] = [["Best possible with hindsight", recent.best],
    ...Object.entries(recent.share).map(([k, s]) => [NAMES[k] ?? k, s] as [string, number]), [`Any ${top} squares at random`, top / r.squares.length]];
  return (
    <Page id="results-title" title="Machine learning did not beat the simple average">
      <div className="stats">
        <div className="stat avg"><span>12-month average</span><b>{percent(recent.share[AVERAGE])}</b><span>of incidents caught</span><strong>Recommended</strong></div>
        <div className="stat mod"><span>Machine learning model</span><b>{percent(recent.share[MODEL])}</b><span>of incidents caught</span></div>
        <div className="stat"><span>Gain from machine learning</span><b>{Math.abs(gap) < 0.05 ? "None" : `${gap.toFixed(1)} points`}</b><span>over {recent.verdict.months} test months</span></div>
      </div>
      <p className="lead"><b>What the score means:</b> each method picks {top} squares, 5% of the map, before the month starts. About {Math.round(recent.share[AVERAGE] * 100)} in every 100 incidents then happened inside them.</p>

      <div className="cols">
        <section aria-labelledby="months-title">
          <h3 id="months-title">Month by month</h3>
          <Months data={recent.monthly} />
        </section>
        <section aria-labelledby="wins-title">
          <h3 id="wins-title">Did the model win often enough?</h3>
          <p>The rule was set before testing: it must beat the average in more than half of the months.</p>
          <Wins name={`Latest ${recent.verdict.months} months`} v={recent.verdict} />
          <Wins name={`${older.verdict.months} older months, to ${month(older.to)}`} v={older.verdict} />
          <p>Neither test reached the line, so this site uses the average. It is simpler, and anyone can check it.</p>
        </section>
      </div>

      <section className="part" aria-labelledby="yard-title">
        <h3 id="yard-title">Compared with other methods</h3>
        <p>Share of incidents caught in the latest {recent.verdict.months} months.</p>
        <div className="yard">{yardsticks.map(([name, s]) => (
          <div key={name} className={`bar-row ${name === NAMES[AVERAGE] ? "avg" : name === NAMES[MODEL] ? "mod" : ""}`}>
            <span>{name}</span><b>{percent(s)}</b><i aria-hidden="true"><u style={{ width: `${s * 100}%` }} /></i>
          </div>))}</div>
      </section>

      {groups.length > 0 && (
        <section className="part" aria-labelledby="fair-title">
          <h3 id="fair-title">Is it fair to every neighbourhood?</h3>
          <p>
            Not equally. Each month about {Math.round(hits)} of the {top} highlighted squares turn out to be among the {top} busiest. The rest are false alarms.
            {" "}{worst && `In the most deprived neighbourhoods, ${Math.round((1 - worst.right) * 100)}% of highlights are false alarms, against ${Math.round((1 - best.right) * 100)}% in the least deprived.`}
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
          <p className="m">For the recommended average. Groups use England's 2025 deprivation index, which is itself partly built from police-recorded crime.</p>
          <p className="warning"><b>Never use a forecast to justify stopping or searching anyone.</b> It is about places, but it can still affect the people who live there.</p>
        </section>
      )}

      <section className="part" aria-labelledby="limits-title">
        <h3 id="limits-title">What these tests do not show</h3>
        <ul className="plain">
          <li><b>Whether using it helps.</b> They measure forecasting, not whether acting on a forecast prevents anything.</li>
          <li><b>How much really happened.</b> They compare against recorded incidents. Many are never reported.</li>
          <li><b>Whether police record evenly.</b> If one area is recorded more closely, both methods will repeat that.</li>
        </ul>
      </section>

      <details>
        <summary>Burglary and other theft</summary>
        <p>
          On older data the model did beat the 12-month average
          for {won.map(([t, v]) => `${lower(t)} (by ${(v.mean_gap * 100).toFixed(1)} percentage points)`).join(" and ")}. A plain average of all
          earlier months did as well for both, so machine learning has not been shown to be needed there either.
        </p>
      </details>
      <details>
        <summary>Which model and data made these figures</summary>
        <dl className="version">
          <dt>Police data</dt><dd>{month(v.firstMonth)} to {month(v.lastMonth)}, fingerprint {v.data.slice(0, 8)}</dd>
          <dt>Model</dt><dd>{v.method}{v.code && `, code version ${v.code.slice(0, 7)}`}</dd>
          <dt>Read from</dt><dd>{live ? "The project database" : "A file saved with this page"}</dd>
        </dl>
      </details>
    </Page>
  );
}

const Share = ({ v }: { v: number }) => <span className="share"><i aria-hidden="true"><u style={{ width: `${v * 100}%` }} /></i>{Math.round(v * 100)}%</span>;

function Wins({ name, v }: { name: string; v: Verdict }) {
  const part = (n: number) => ({ width: `${(n / v.months) * 100}%` });
  return (
    <div className="wins">
      <h4>{name}</h4>
      <div className="strip" aria-hidden="true">
        <i className="won" style={part(v.wins)} /><i className="tied" style={part(v.ties)} /><i className="lost" style={part(v.losses)} />
        <u style={{ left: `${(v.needed / v.months) * 100}%` }} />
      </div>
      <p className="m">Model won {v.wins}, tied {v.ties}, lost {v.losses}. It needed {v.needed} wins, marked by the line.</p>
    </div>
  );
}

/** One column for each month, a mark for each method. The scale starts above zero, which marks (not bars) allow. */
function Months({ data }: { data: Monthly[] }) {
  const [at, setAt] = useState<number | null>(null);
  const all = data.flatMap((d) => [d.average, d.model]);
  const low = Math.floor(Math.min(...all) * 20) / 20, high = Math.ceil(Math.max(...all) * 20) / 20;
  const W = 480, H = 210, L = 40, R = 8, T = 10, B = 28;
  const x = (i: number) => L + ((i + 0.5) / data.length) * (W - L - R), y = (s: number) => T + ((high - s) / (high - low)) * (H - T - B);
  const lines = Array.from({ length: Math.round((high - low) * 20) + 1 }, (_, i) => low + i / 20);
  const d = at === null ? null : data[at];
  return (
    <>
      <ul className="key" aria-hidden="true"><li><i className="round avg" />12-month average</li><li><i className="square mod" />Machine learning model</li></ul>
      <svg className="months" viewBox={`0 0 ${W} ${H}`} aria-hidden="true" onPointerLeave={() => setAt(null)}>
        {lines.map((s) => <g key={s}><line x1={L} x2={W - R} y1={y(s)} y2={y(s)} /><text x={L - 6} y={y(s) + 4} textAnchor="end">{Math.round(s * 100)}%</text></g>)}
        {data.map((m, i) => (
          <g key={m.month} className={at === i ? "on" : ""} onPointerEnter={() => setAt(i)} onPointerDown={() => setAt(i)}>
            <rect className="hit" x={x(i) - (W - L - R) / data.length / 2} y={0} width={(W - L - R) / data.length} height={H} />
            <line className="tie" x1={x(i)} x2={x(i)} y1={y(m.average)} y2={y(m.model)} />
            <circle className="avg" cx={x(i)} cy={y(m.average)} r={6} />
            <rect className="mod" x={x(i) - 4.5} y={y(m.model) - 4.5} width={9} height={9} />
            {(i % 3 === 0 || i === data.length - 1) && <text x={x(i)} y={H - 6} textAnchor="middle">{shortMonth(m.month).replace(" 20", " ")}</text>}
          </g>))}
      </svg>
      <p className="m" aria-hidden="true">{d ? `${month(d.month)}: average ${percent(d.average)}, model ${percent(d.model)}` : "Share of incidents caught. The two stay close every month."}</p>
      <details>
        <summary>Monthly scores</summary>
        <table><thead><tr><th scope="col">Month</th><th scope="col">Average</th><th scope="col">Model</th></tr></thead>
          <tbody>{data.map((m) => <tr key={m.month}><th scope="row">{month(m.month)}</th><td data-l="Average">{percent(m.average)}</td><td data-l="Model">{percent(m.model)}</td></tr>)}</tbody></table>
      </details>
    </>
  );
}
