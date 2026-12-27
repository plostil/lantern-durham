import { useMemo, useState, type Ref } from "react";
import { ALL, byMonth, type Forecast, type Release } from "./data";
import { LEVELS, lower, month, number, percent, plural, shortMonth, TIPS } from "./words";

type Props = { ref: Ref<HTMLHeadingElement>; r: Release; cell: number; type: string; forecast?: Forecast; modelLevel: number[]; history: Uint16Array[]; onLog?: (cell: number) => void };

export function Panel({ ref, r, cell, type, forecast, modelLevel, history, onLog }: Props) {
  const series = history.map((m) => m[cell]);
  const year = series.slice(-12);
  const yearTotal = year.reduce((a, b) => a + b, 0);
  const square = r.squares[cell];
  const lead = r.tests.older.leads[type];
  const top = useMemo(() => r.types.filter((t) => !t.policeLed)
    .map((t) => [t.name, byMonth(r, t.name).slice(-12).reduce((a, m) => a + m[cell], 0)] as const)
    .filter(([, n]) => n > 0).sort((a, b) => b[1] - a[1]).slice(0, 3), [r, cell]);
  const tip = TIPS[type === ALL ? top[0]?.[0] : type];
  return (
    <aside className="panel" aria-labelledby="panel-title">
      <h3 id="panel-title" ref={ref} tabIndex={-1}>Near {square.near}, square {square.ref}</h3>
      {forecast && (
        <>
          <p className={`level l${forecast.level[cell]}`}>{forecast.average[cell] ? LEVELS[forecast.level[cell]] : "None recorded in 12 months"}</p>
          <p>Forecast incidents in {month(r.version.forecastMonth)}{type !== ALL && `, ${lower(type)}`}</p>
          <div className="pair">
            <div className="best">
              <b>{number(forecast.average[cell])}</b>
              <span>12-month average</span>
              <span>Ranked {forecast.averageRank[cell]} of {r.squares.length}</span>
              <strong>Recommended</strong>
            </div>
            <div>
              <b>{number(forecast.model[cell])}</b>
              <span>Machine learning model</span>
              <span>Ranked {forecast.modelRank[cell]} of {r.squares.length}</span>
            </div>
          </div>
          <p className="m">{agreement(forecast.level[cell] === 2, modelLevel[cell] === 2)}</p>
          {lead?.result === "model" && (
            <p className="m">
              On {r.tests.older.verdict.months} older months the model beat the 12-month average for {lower(type)}
              {" "}({percent(lead.model)} of incidents caught against {percent(lead.average)}), but a plain average of all earlier months did
              as well ({percent(lead.longAverage)}).
            </p>
          )}
        </>
      )}
      {square.site && (
        <p className="site">
          <b>Mostly one site.</b> Police placed {Math.round(square.site[1] * 100)}% of the last 12 months' incidents here at a map point
          for {square.site[0]}. They may have happened inside it, not on the street.
        </p>
      )}
      <h4>Recorded, {type === ALL ? "all types except drugs and weapons" : lower(type)}</h4>
      <dl>
        <dt>{month(r.version.lastMonth)}</dt><dd>{series.at(-1)}</dd>
        <dt>Last 12 months</dt><dd>{yearTotal}</dd>
        <dt>Lowest and highest month, last 12</dt><dd>{Math.min(...year)} and {Math.max(...year)}</dd>
      </dl>
      <Bars months={r.months} series={series} />
      {top.length > 0 && <p><b>Most recorded in 12 months, leaving out drugs and weapons:</b> {top.map(([t, n]) => `${lower(t)} (${n})`).join(", ")}.</p>}
      {tip && yearTotal > 0 && !square.site && <p><b>Prevention:</b> {tip}</p>}
      {onLog && <button onClick={() => onLog(cell)}>Add a test entry here</button>}
    </aside>
  );
}

const agreement = (average: boolean, model: boolean) =>
  average && model ? "Both methods put this square in their highest 5%."
    : average ? "The machine learning model does not pick this square for its highest 5%."
    : model ? "The machine learning model puts this square in its highest 5%. The average does not."
    : "Neither method puts this square in its highest 5%.";

function Bars({ months, series }: { months: string[]; series: number[] }) {
  const [at, setAt] = useState<number | null>(null);
  const max = Math.max(...series, 1);
  return (
    <>
      <p className="m chart-title">{at === null ? `Incidents each month, highest ${Math.max(...series)}` : `${month(months[at])}: ${plural(series[at], "incident")}`}</p>
      <div className="bars" aria-hidden="true" onPointerLeave={() => setAt(null)}>
        {series.map((v, i) => (
          <span key={months[i]} className={at === i ? "on" : ""} onPointerEnter={() => setAt(i)} onPointerDown={() => setAt(i)}>
            <i style={{ height: `${(v / max) * 100}%` }} />
          </span>
        ))}
      </div>
      <div className="ends" aria-hidden="true"><span>{shortMonth(months[0])}</span><span>{shortMonth(months.at(-1)!)}</span></div>
      <details>
        <summary>Monthly figures</summary>
        <ul className="figures">{series.map((v, i) => <li key={months[i]}>{shortMonth(months[i])}: <b>{v}</b></li>).reverse()}</ul>
      </details>
    </>
  );
}
