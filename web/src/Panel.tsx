import { useMemo, useState, type Ref } from "react";
import { ALL, byMonth, range, type Forecast, type Release } from "./data";
import { LEVELS, lower, month, number, percent, plural, shortMonth, TIPS } from "./words";

type Props = { ref: Ref<HTMLHeadingElement>; r: Release; cell: number; type: string; forecast?: Forecast; modelLevel: number[]; history: Uint16Array[]; onLog?: (cell: number) => void };

export function Panel({ ref, r, cell, type, forecast, modelLevel, history, onLog }: Props) {
  const series = history.map((m) => m[cell]);
  const year = series.slice(-12);
  const yearTotal = year.reduce((a, b) => a + b, 0);
  const square = r.squares[cell];
  const lead = r.tests.older.leads[type];
  const busiest = r.tests.learning.counts[0];
  const top = useMemo(() => r.types.filter((t) => !t.policeLed)
    .map((t) => [t.name, byMonth(r, t.name).slice(-12).reduce((a, m) => a + m[cell], 0)] as const)
    .filter(([, n]) => n > 0).sort((a, b) => b[1] - a[1]).slice(0, 3), [r, cell]);
  const tip = TIPS[type === ALL ? top[0]?.[0] : type];
  const before = series.slice(-24, -12).reduce((a, b) => a + b, 0);
  const span = forecast && range(r, type, forecast.average[cell]);
  const level = forecast?.level[cell] ?? 0;
  const what = type === ALL ? "incidents" : lower(type);
  const recordedAny = forecast?.average.filter((v) => v > 0).length;
  const marked = forecast?.level.filter((l) => l === 2).length ?? 0;
  return (
    <aside className="panel" aria-labelledby="panel-title">
      <h3 id="panel-title" ref={ref} tabIndex={-1}>Near {square.near}, square {square.ref}</h3>
      {forecast && (
        <>
          <p className="why"><span className={`level l${level}`}>{forecast.average[cell] ? LEVELS[level] : "None recorded in 12 months"}</span>
            {level === 2 ? ` ${marked === recordedAny ? `One of only ${marked} squares that recorded any ${what}` : `One of the ${marked} squares with the most recorded ${what}`} in 12 months. A count, not your personal risk.`
              : level === 1 ? ` In the next 10% of squares by recorded ${what}.` : ""}</p>
          <p>Forecast incidents in {month(r.version.forecastMonth)}{type !== ALL && `, ${lower(type)}`}</p>
          <div className="pair">
            <div className="best">
              <b>{number(forecast.average[cell])}</b>
              <span>12-month average</span>
              <strong>Recommended</strong>
              <span>Count rank {forecast.averageRank[cell]} of {r.squares.length}</span>
            </div>
            <div className="mod">
              <b>{number(forecast.model[cell])}</b>
              <span>Machine learning model{type !== ALL && ", first version"}</span>
              <span>Count rank {forecast.modelRank[cell]} of {r.squares.length}</span>
            </div>
          </div>
          {type === ALL && forecast.average[cell] >= busiest.from && <p className="m">The model's count is probably too low here. In tests it forecast {Math.round(busiest.model * 100)} incidents for every 100 recorded in squares this busy.</p>}
          {span ? <p className="likely"><b>Likely range: {span[0]} to {span[1]}.</b> Ranges like this are set to hold 8 months in 10.</p>
            : <p className="likely">{forecast.average[cell] < 1 ? "Too few incidents here to give a reliable range."
                : "No range here. Too few past months had counts this high to set one."}</p>}
        </>
      )}
      <p><b>{plural(yearTotal, "incident")} in the last 12 months</b>, {yearTotal === before ? "the same as" : yearTotal > before ? "up from" : "down from"}{yearTotal === before ? "" : ` ${before} in`} the 12 before.</p>
      <Bars months={r.months} series={series} />
      {square.site && (
        <p className="site">
          <b>Mostly one site.</b> Police placed {Math.round(square.site[1] * 100)}% of the last 12 months' incidents here at a map point
          for {square.site[0]}. They may have happened inside it, not on the street.
        </p>
      )}
      {tip && yearTotal > 0 && !square.site && <p><b>Prevention:</b> {tip}</p>}
      <details>
        <summary>More about this square</summary>
        <div className="extra">
          {forecast && <p>{agreement(level === 2, modelLevel[cell] === 2)}</p>}
          {lead?.result === "model" && (
            <p>
              On {r.tests.older.verdict.months} older months the first version of the model beat the 12-month average for {lower(type)}
              {" "}({percent(lead.model)} of incidents caught against {percent(lead.average)}), but a plain average of all earlier months did
              as well ({percent(lead.longAverage)}).
            </p>
          )}
          {top.length > 0 && <p><b>Most recorded in 12 months, leaving out drugs and weapons:</b> {top.map(([t, n]) => `${lower(t)} (${n})`).join(", ")}.</p>}
          <h4>Recorded, {type === ALL ? "all types except drugs and weapons" : lower(type)}</h4>
          <dl>
            <dt>{month(r.version.lastMonth)}</dt><dd>{series.at(-1)}</dd>
            <dt>Lowest and highest month, last 12</dt><dd>{Math.min(...year)} and {Math.max(...year)}</dd>
          </dl>
          <ul className="figures" aria-label="Monthly figures">{series.map((v, i) => <li key={r.months[i]}>{shortMonth(r.months[i])}: <b>{v}</b></li>).reverse()}</ul>
        </div>
      </details>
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
      <div className="bars" aria-hidden="true" onPointerLeave={(e) => { if (e.pointerType === "mouse") setAt(null); }}>
        {series.map((v, i) => (
          <span key={months[i]} className={at === i ? "on" : ""} onPointerEnter={() => setAt(i)} onPointerDown={() => setAt(i)}>
            <i style={{ height: `${(v / max) * 100}%` }} />
          </span>
        ))}
      </div>
      <div className="ends" aria-hidden="true"><span>{shortMonth(months[0])}</span><span>{shortMonth(months.at(-1)!)}</span></div>
    </>
  );
}
