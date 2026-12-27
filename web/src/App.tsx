import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { ALL, byMonth, cellAt, live, loadRelease, rank, steps, total, type Forecast, type Method, type Release } from "./data";
import { Accounts, Changes } from "./Admin";
import { CrimeMap } from "./CrimeMap";
import { blank, fill, Log } from "./Log";
import { MapGuard } from "./MapGuard";
import { Panel } from "./Panel";
import { LEAST, levels } from "./levels";
import { Learning } from "./Learning";
import { Results } from "./Results";
import { ask, roleName, showing, type User } from "./session";
import { Password, SignIn } from "./SignIn";
import { Privacy } from "./Privacy";
import { SquareTable } from "./SquareTable";
import { ended, lower, month, place, plural } from "./words";

export type View = "forecast" | "recorded";

const PAGES = ["sign-in", "log", "password", "accounts", "changes", "privacy"] as const;
type PageName = (typeof PAGES)[number] | "map";
const fromAddress = (): PageName => PAGES.find((p) => `#${p}` === location.hash) ?? "map";

export function App() {
  const [release, setRelease] = useState<Release | null>(null);
  const [failed, setFailed] = useState(false);
  const [user, setUser] = useState<User | null | undefined>(live ? undefined : null); // undefined until the server says
  const [page, setPage] = useState(fromAddress);
  const [notice, setNotice] = useState("");
  const [unsure, setUnsure] = useState(false); // the server could not say who is signed in
  const now = useRef<User | null | undefined>(user);
  const turn = useRef(0);
  const [form, setForm] = useState(() => fill(blank())); // the log entry being typed
  const typist = useRef<string | null>(null); // and who is typing it
  useEffect(() => { loadRelease().then(setRelease, () => setFailed(true)); }, []);
  useEffect(() => {
    const follow = () => setPage(fromAddress());
    addEventListener("hashchange", follow);
    return () => removeEventListener("hashchange", follow);
  }, []);

  const settle = useCallback((u: User | null) => {
    turn.current++; // an answer still on its way is now out of date
    if (u && typist.current !== u.username) { // what one person was typing is not for the next
      typist.current = u.username;
      setForm(fill(blank()));
    }
    now.current = u;
    showing(u?.username ?? null);
    setUser(u);
    setUnsure(false);
  }, []);

  /** Ask who is signed in. Another tab, an admin or time may have changed it. */
  const check = useCallback(async () => {
    const mine = ++turn.current;
    let next: User | null;
    try {
      next = (await ask<{ user: User | null }>("/me")).user;
    } catch {
      if (mine === turn.current && now.current === undefined) setUnsure(true);
      return;
    }
    if (mine !== turn.current) return;
    const old = now.current;
    if (old !== undefined && JSON.stringify(old) === JSON.stringify(next)) return;
    settle(next);
    if (old && !next) {
      setNotice("You have been signed out. Sign in again to continue.");
      if (fromAddress() !== "map") location.hash = "sign-in";
    } else if (next && old !== undefined && old?.username !== next.username) setNotice(`This browser is now signed in as ${next.username}.`);
  }, [settle]);

  useEffect(() => {
    if (!live) return;
    check();
    const look = () => { if (document.visibilityState === "visible") check(); };
    const timer = setInterval(() => { if (now.current !== null) look(); }, 15_000); // visitors are not asked about again
    addEventListener("focus", look);
    document.addEventListener("visibilitychange", look);
    return () => { clearInterval(timer); removeEventListener("focus", look); document.removeEventListener("visibilitychange", look); };
  }, [check]);

  async function signOut() {
    const who = typist.current;
    typist.current = null; // leaving on purpose, so what was being typed goes too
    try {
      await ask("/logout", "POST");
      settle(null);
      setNotice("You have signed out.");
      location.hash = "";
      document.getElementById("main")!.focus();
    } catch {
      setNotice("The site could not confirm that you are signed out. Try again.");
      await check();
      if (now.current?.username === who) typist.current = who; // still here
    }
  }
  function signedIn(u: User) {
    settle(u);
    setNotice("");
    if (page === "sign-in") location.hash = u.mustChange ? "password" : "log";
  }

  // What this person may open. The server checks again on every request.
  const open: PageName = !live || page === "map" ? "map"
    : page === "privacy" ? "privacy"
    : !user ? "sign-in"
    : user.mustChange ? "password"
    : page === "sign-in" ? "log"
    : (page === "accounts" || page === "changes") && user.role !== "admin" ? "log" : page;
  const links: [PageName, string][] = !live ? [] : user === undefined ? [["map", "Map"], ["privacy", "Privacy"]]
    : !user ? [["map", "Map"], ["sign-in", "Sign in"], ["privacy", "Privacy"]]
    : [["map", "Map"], ["log", "Shared log"], ...(user.role === "admin" ? [["accounts", "Accounts"], ["changes", "Change record"]] as [PageName, string][] : []), ["password", "Password"], ["privacy", "Privacy"]];

  return (
    <>
      <a className="skip" href="#main" onClick={(e) => { e.preventDefault(); document.getElementById("main")!.focus(); }}>Skip to the main content</a>
      <header className="band">
        <div className="in">
          <div>
            <h1>Lantern Durham</h1>
            <p>Where police-recorded incidents cluster in Durham City, and where to take extra care.</p>
          </div>
          <p>Independent project. Not a Durham Constabulary service. Emergency 999, non-emergency 101.</p>
        </div>
      </header>
      {links.length > 0 && (
        <nav className="band" aria-label="Pages">
          <div className="in">
            {links.map(([p, name]) => <a key={p} href={p === "map" ? "#" : `#${p}`} aria-current={open === p ? "page" : undefined}>{name}</a>)}
            {user && <span className="who">{user.username}, {roleName(user.role)} <button onClick={signOut}>Sign out</button></span>}
          </div>
        </nav>
      )}
      <main id="main" tabIndex={-1}>
        <div role="status">{notice && <p className="band notice">{notice}</p>}</div>
        <div role="status">{unsure && <p className="band notice">The site could not check whether you are signed in. It will keep trying.</p>}</div>
        {user === undefined && !unsure && open === "sign-in" && <p className="band">Checking whether you are signed in...</p>}
        {user !== undefined && open === "sign-in" && <SignIn onUser={signedIn} />}
        {open === "privacy" && <Privacy />}
        {user && open === "password" && <Password key={user.username} user={user} onUser={signedIn} />}
        {user && open === "accounts" && <Accounts key={user.username} user={user} onSignedOut={check} />}
        {user && open === "changes" && <Changes key={user.username} onSignedOut={check} />}
        {user && open === "log" && release && <Log key={user.username} r={release} user={user} form={form} setForm={setForm} onSignedOut={check} />}
        {(open === "map" || (open === "log" && !release)) && (release
          ? <Explorer r={release} onLog={user && !user.mustChange ? (c) => {
            setForm((f) => (!f.editing && f.draft.square === release.squares[c].ref ? f : fill({ ...(f.editing ? blank() : f.draft), square: release.squares[c].ref })));
            location.hash = "log";
          } : undefined} />
          : <p className="band" role={failed ? "alert" : "status"}>
              {failed ? "The figures could not be loaded. Check your connection and reload the page." : "Loading the figures..."}
            </p>)}
      </main>
    </>
  );
}

function Explorer({ r, onLog }: { r: Release; onLog?: (cell: number) => void }) {
  const [wanted, setWanted] = useState<View>("forecast");
  const [method, setMethod] = useState<Method>("average");
  const [type, setType] = useState(ALL);
  const [period, setPeriod] = useState("year");
  const [cell, setCell] = useState(() => r.forecasts[ALL].averageRank.indexOf(1));
  const [goal, setGoal] = useState("");
  const [move, setMove] = useState(0); // goes up when the map should move to the chosen square
  const heading = useRef<HTMLHeadingElement>(null);

  const info = r.types.find((t) => t.name === type);
  const forecast = r.forecasts[type];
  const view: View = forecast ? wanted : "recorded";
  const history = useMemo(() => byMonth(r, type), [r, type]);
  const recorded = useMemo(
    () => (period === "year" ? total(history.slice(-12)) : Array.from(history[r.months.indexOf(period)])), [r, history, period]);
  const edges = useMemo(() => steps(recorded), [recorded]);
  const recordedRank = useMemo(() => rank(recorded), [recorded]);
  const modelLevel = useMemo(() => (forecast ? levels(forecast.modelRank, forecast.model, LEAST) : []), [forecast]);
  const byModel = view === "forecast" && method === "model";
  const shade = useMemo(
    () => (view === "forecast"
      ? (byModel ? modelLevel : forecast.level).map((l, c) => (l ? l + 1 : forecast[method][c] >= (byModel ? LEAST : Number.MIN_VALUE) ? 1 : 0))
      : recorded.map((v) => edges.filter((e) => v >= e).length)), [view, forecast, recorded, edges, method, byModel, modelLevel]);

  const { forecastMonth, lastMonth } = r.version;
  const typeName = type === ALL ? "all types except drugs and weapons" : lower(type);
  const when = period === "year" ? `the 12 months to ${month(lastMonth)}` : month(period);

  /** Choose a square from the table or place list: move the map and take the reader to the details. */
  function open(c: number) {
    setCell(c);
    setMove((n) => n + 1);
    heading.current?.focus();
  }

  return (
    <>
      <section className="band" aria-labelledby="view-title">
        <div className="in">
          <h2 id="view-title">
            {view === "forecast" ? `Forecast for ${month(forecastMonth)}` : `Recorded incidents, ${when}`}
          </h2>
          <p>
            {view === "forecast"
              ? <>Uses police data to {month(lastMonth)}.{ended(forecastMonth) && " That month has now passed, and later police data has not been loaded here."}</>
              : <>{plural(recorded.reduce((a, b) => a + b, 0), "incident")} on the map, for {typeName}.</>}
          </p>
          <div className="bar">
            <div role="group" aria-label="What the map shows" className="seg">
              <button aria-pressed={view === "forecast"} disabled={!forecast} onClick={() => setWanted("forecast")}>Forecast</button>
              <button aria-pressed={view === "recorded"} onClick={() => setWanted("recorded")}>Recorded</button>
            </div>
            <label>Incident type
              <select value={type} onChange={(e) => setType(e.target.value)}>
                <option value={ALL}>All types except drugs and weapons</option>
                {r.types.map((t) => <option key={t.name}>{t.name}</option>)}
              </select>
            </label>
            {view === "recorded" && (
              <label>Month
                <select value={period} onChange={(e) => setPeriod(e.target.value)}>
                  <option value="year">Last 12 months</option>
                  {[...r.months].reverse().map((m) => <option key={m} value={m}>{month(m)}</option>)}
                </select>
              </label>
            )}
            <form className="go" onSubmit={(e) => {
              e.preventDefault();
              const c = goal && cellAt(r, r.places[+goal].at);
              if (typeof c === "number") open(c);
            }}>
            <label>Find a place
              <select value={goal} required onChange={(e) => setGoal(e.target.value)}>
                <option value="">Choose a place</option>
                {r.places.map((p, i) => ({ ...p, i })).sort((a, b) => a.name.localeCompare(b.name))
                  .map((p) => <option key={p.name} value={p.i}>{p.name}</option>)}
              </select>
            </label>
            <button>Go</button>
            </form>
          </div>
          {forecast && view === "forecast" && (
            <div className="method">
              <span id="method-title">Forecast by</span>
              <div role="group" aria-labelledby="method-title" className="seg">
                <button aria-pressed={!byModel} onClick={() => setMethod("average")}>12-month average (recommended)</button>
                <button aria-pressed={byModel} onClick={() => setMethod("model")}>Machine learning</button>
              </div>
            </div>
          )}
          {info && !info.forecast && (
            <p className="note" role="status">
              {info.policeLed
                ? `No forecast for ${lower(type)}. These records partly reflect where police search, so they are shown as recorded counts only and left out of every total.`
                : `Too few incidents to forecast ${lower(type)}: ${info.testIncidents} in the 12 test months, and at least 100 are needed. Recorded counts are shown instead.`}
            </p>
          )}
          <div className="tool">
            <div>
              <MapGuard><CrimeMap r={r} shade={shade} view={view} cell={cell} move={move} onPick={setCell} /></MapGuard>
              <Key view={view} byModel={byModel} edges={edges} max={Math.max(...recorded)} />
              {view === "forecast" && (byModel
                ? <ModelNote f={forecast} level={modelLevel} lead={r.tests.older.leads[type]?.result} />
                : <ShadingNote f={forecast} month={month(lastMonth)} />)}
              <p className="m">Shading counts incidents, not risk per person. Busy places record more partly because more people are there.</p>
            </div>
            <Panel ref={heading} r={r} cell={cell} type={type} forecast={forecast} modelLevel={modelLevel} history={history} onLog={onLog} />
          </div>
          <p className="sr" role="status">{`Selected: ${place(r, cell)}`}</p>
        </div>
      </section>
      <section className="band tint" aria-labelledby="table-title">
        <div className="in">
          <h2 id="table-title">Every square in a table</h2>
          <p>The same figures as the map. Choose a square to open its details.</p>
          <SquareTable key={view + method} r={r} view={view} forecast={forecast} modelLevel={byModel ? modelLevel : undefined} recorded={recorded} recordedRank={recordedRank} history={history}
            cell={cell} onPick={open} caption={view === "forecast"
              ? `Forecast incidents in ${month(forecastMonth)}, ${typeName}${byModel ? ", ordered by the machine learning model" : ""}` : `Recorded incidents in ${when}, ${typeName}`} />
        </div>
      </section>
      <Learning r={r} />
      <Results r={r} />
      <Safeguards />
    </>
  );
}

function Key({ view, byModel, edges, max }: { view: View; byModel: boolean; edges: number[]; max: number }) {
  const items = byModel
    ? [["f3", "Model's highest 5% of squares"], ["f2", "Next 10%"], ["f1", "Lower forecast"], ["f0", "Under 0.1 incidents"]]
    : view === "forecast"
    ? [["f3", "Extra care: highest 5% of squares"], ["f2", "Be aware: next 10%"], ["f1", "Lower count"], ["f0", "None in 12 months"]]
    : [...edges.map((e, i) => {
        const top = i + 1 < edges.length ? edges[i + 1] - 1 : max;
        return [`r${i + 1}`, top > e ? `${e} to ${top}` : `${e}`];
      }).reverse(), ["f0", "None"]];
  return <ul className="key" aria-label="Map key">{items.map(([c, t]) => <li key={c}><i className={c} aria-hidden="true" />{t}</li>)}</ul>;
}

function ModelNote({ f, level, lead }: { f: Forecast; level: number[]; lead?: string }) {
  const picks = level.filter((l) => l === 2).length;
  const both = level.filter((l, c) => l === 2 && f.level[c] === 2).length;
  const target = Math.round(level.length * 0.05);
  return (
    <p className="m">
      The model picked {plural(picks, "square")} for its highest 5%{picks < target && `, fewer than the usual ${target} because it leaves out ties and forecasts under 0.1`}. The 12-month average also marks {both} of them for extra care.
      {lead === "model"
        ? "On older months the model beat the 12-month average for this type, but a plain average of all earlier months did as well, so the average is still recommended."
        : lead
        ? "The model led for this type in the latest 12 test months, but older months did not confirm it, so the average is recommended."
        : "The model did not win enough test months to beat the average, so the average is recommended."}
    </p>
  );
}

function ShadingNote({ f, month }: { f: NonNullable<Release["forecasts"][string]>; month: string }) {
  const care = f.average.filter((_, c) => f.level[c] === 2);
  const some = f.average.filter((v) => v > 0).length;
  const target = Math.round(f.average.length * 0.05);
  const least = Math.round(Math.min(...care) * 12);
  return (
    <p className="m">
      {plural(care.length, "square")} marked for extra care
      {care.length < target && (some <= target
        ? `, fewer than the usual ${target} because no other square recorded any`
        : `, fewer than the usual ${target} because the next squares are tied and picking some would be arbitrary`)}.
      {" "}Each recorded at least {plural(least, "incident")} in the 12 months to {month}.
    </p>
  );
}

function Safeguards() {
  const items = [
    ["No personal data", "The forecast sees only a square, a month and an incident type. No names, ethnicity, age, income or home addresses."],
    ["Drugs and weapons left out", "Those records partly reflect where police search. Forecasting from them could send officers back to the same streets."],
    ["Prevention first", "A shaded square is a prompt to check lighting, design and support. It is not grounds to stop or search anyone."],
    ["Locations are approximate", "Police move published locations to nearby map points to protect victims, so an incident can fall in a neighbouring square."],
    ["Only recorded incidents", "Many incidents are never reported. A low count is not proof that nothing happened."],
    ["Needed before live use", "A data protection impact assessment, an equality impact assessment, independent testing and local consultation."],
  ];
  return (
    <section className="band" aria-labelledby="safe-title">
      <div className="in">
        <h2 id="safe-title">Built to forecast places, never people</h2>
        <div className="safe">{items.map(([h, p]) => <div key={h}><h3>{h}</h3><p>{p}</p></div>)}</div>
        <p className="m credit">
          Contains public sector information licensed under
          the <a href="https://www.nationalarchives.gov.uk/doc/open-government-licence/version/3/">Open Government Licence v3.0</a>:
          crime records from <a href="https://data.police.uk/">data.police.uk</a> and the English Indices of Deprivation 2025. Streets and places: ©{" "}
          <a href="https://www.openstreetmap.org/copyright">OpenStreetMap contributors</a>, <a href="https://opendatacommons.org/licenses/odbl/1-0/">Open Database License</a>, supplied by the Overture Maps Foundation.
          {" "}<a href="licences.txt">Software and font licences</a>.
        </p>
      </div>
    </section>
  );
}
