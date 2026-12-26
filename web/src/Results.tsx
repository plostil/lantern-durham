import { AVERAGE, live, MODEL, type Release } from "./data";
import { lower, month, percent } from "./words";

const LONG = "All earlier months";

export function Results({ r }: { r: Release }) {
  const { recent, older } = r.tests;
  const v = r.version;
  const deprived = recent.groups?.find((g) => g.method === AVERAGE && g.group.startsWith("Most"));
  const won = Object.entries(older.leads).filter(([, v]) => v.result === "model").sort((a, b) => b[1].mean_gap - a[1].mean_gap);
  const burglary = older.leads["Burglary"];
  const rows = [
    { name: `All types, ${recent.verdict.months} months to ${month(recent.to)}`, a: recent.share[AVERAGE], m: recent.share[MODEL], l: recent.share[LONG], v: recent.verdict },
    { name: `All types, ${older.verdict.months} months to ${month(older.to)}`, a: older.share[AVERAGE], m: older.share[MODEL], l: older.share[LONG], v: older.verdict },
    { name: `Burglary, ${burglary.months} months to ${month(older.to)}`, a: burglary.average, m: burglary.model, l: burglary.longAverage, v: burglary },
  ];
  return (
    <section className="band" aria-labelledby="results-title">
      <div className="in">
        <h2 id="results-title">The simple average does as well as the machine learning model</h2>
        <p>
          Each month was forecast using only earlier data, then checked against what was recorded. The model won {recent.verdict.wins} of the
          latest {recent.verdict.months} months and needed {recent.verdict.needed}. On {older.verdict.months} older months it won {older.verdict.wins} and
          needed {older.verdict.needed}. Both are ties, so this site recommends the average.
        </p>
        <p>Bars show the share of incidents that fell in the busiest 5% of squares each method picked.</p>
        <div className="tests">
          {rows.map((t) => (
            <div key={t.name}>
              <h3>{t.name}</h3>
              <Bar name="12-month average" v={t.a} best />
              <Bar name="Machine learning model" v={t.m} />
              <Bar name="Average of all earlier months" v={t.l} />
              <p className="m">Model against 12-month average: won {t.v.wins}, tied {t.v.ties}, lost {t.v.losses}. Needed {t.v.needed}.</p>
            </div>
          ))}
        </div>
        <p>
          On older data the model did beat the 12-month average
          for {won.map(([t, v]) => `${lower(t)} (by ${(v.mean_gap * 100).toFixed(1)} percentage points)`).join(" and ")}. A plain average of all
          earlier months did as well for both, so machine learning has not been shown to be needed there either.
        </p>
        {deprived && (
          <div className="note">
            <h3>A fairness finding to keep in view</h3>
            <p>
              Squares in neighbourhoods ranked among England's most deprived 30% hold {percent(deprived.flagged)} of the squares flagged for extra care, but {percent(deprived.recorded)} of
              the incidents recorded. About {deprived.per_month.toFixed(1)} of their squares are flagged each month, while {deprived.busiest_month.toFixed(1)} turn
              out to be among the busiest. Flags there were right {Math.round(deprived.right * 100)}% of the time, less often than elsewhere. Anyone using
              the forecast should allow for that.
            </p>
          </div>
        )}
        <h3 id="version">Which model and data made these figures</h3>
        <dl className="version">
          <dt>Police data</dt><dd>{month(v.firstMonth)} to {month(v.lastMonth)}, fingerprint {v.data.slice(0, 8)}</dd>
          <dt>Model</dt><dd>{v.method}{v.code && `, code version ${v.code.slice(0, 7)}`}</dd>
          <dt>Read from</dt><dd>{live ? "The project database" : "A file saved with this page"}</dd>
        </dl>
      </div>
    </section>
  );
}

function Bar({ name, v, best }: { name: string; v: number; best?: boolean }) {
  return <div className={best ? "bar-row best" : "bar-row"}><span>{name}</span><b>{percent(v)}</b><i aria-hidden="true"><u style={{ width: `${v * 100}%` }} /></i></div>;
}
