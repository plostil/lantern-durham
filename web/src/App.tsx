import { useCallback, useEffect, useMemo, useRef, useState, useSyncExternalStore, type RefObject } from "react";
import { ALL, byMonth, inside, live, loadRelease, steps, total, type Forecast, type Method, type Release } from "./data";
import { Accounts, Changes } from "./Admin";
import { CrimeMap, type Camera } from "./CrimeMap";
import { blank, fill, Log } from "./Log";
import { MapGuard } from "./MapGuard";
import { Panel } from "./Panel";
import { ahead, forecastFor, LEAST, levels, opening, today, rank } from "./levels";
import { Facts } from "./Facts";
import { Learning } from "./Learning";
import { Results } from "./Results";
import { Search } from "./Search";
import { ask, roleName, showing, type User } from "./session";
import { MyArea } from "./MyArea";
import { Page } from "./Page";
import { Password, SignIn } from "./SignIn";
import { Privacy } from "./Privacy";
import { SquareTable, type TableState } from "./SquareTable";
import { lower, month, number, place, plural } from "./words";

export type View = "forecast" | "recorded";

/** Open to everyone, with or without the server. */
type Tab = "map" | "area" | "table" | "learning" | "results" | "about";
const TABS: [Tab, string][] = [["map", "Map"], ["area", "My area"], ["results", "Results"], ["learning", "Machine learning"], ["about", "About"]];
const ICONS: Partial<Record<Tab, string>> = {
  map: "M9 4 3 6.5v13L9 17l6 3 6-2.5v-13L15 7 9 4Zm0 0v13m6-10v13",
  area: "M4 11 12 4l8 7v9h-5v-6H9v6H4v-9Z",
  learning: "M12 5v4m0 0L6 15m6-6 6 6M12 5m-2 0a2 2 0 1 0 4 0a2 2 0 1 0-4 0M6 17m-2 0a2 2 0 1 0 4 0a2 2 0 1 0-4 0M18 17m-2 0a2 2 0 1 0 4 0a2 2 0 1 0-4 0",
  results: "M4 20h16M7 20v-6m5 6V5m5 15v-9",
  about: "M12 11v6m0-9.5v.01M12 12m-9 0a9 9 0 1 0 18 0a9 9 0 1 0-18 0",
};
const isTab = (p: string): p is Tab => p === "table" || TABS.some(([t]) => t === p); // the table is another view of the map
const PAGES = ["sign-in", "log", "password", "accounts", "changes", "privacy"] as const;
type PageName = (typeof PAGES)[number] | Tab;
const fromAddress = (): PageName => {
  const p = location.hash.slice(1);
  return isTab(p) ? p : PAGES.find((q) => q === p) ?? "map";
};

/** What the reader has chosen on the map and table. Kept here so that it survives a visit to another page. */
type Look = { wanted: View; method: Method; type: string; period: string; ahead: string | null; cell: number | null; move: boolean; focus: boolean; table: TableState | null };

export function App() {
  const [release, setRelease] = useState<Release | null>(null);
  const [failed, setFailed] = useState(false);
  const [user, setUser] = useState<User | null | undefined>(live ? undefined : null); // undefined until the server says
  const [page, setPage] = useState(fromAddress);
  const [notice, setNotice] = useState("");
  const [unsure, setUnsure] = useState(false); // the server could not say who is signed in
  const now = useRef<User | null | undefined>(user);
  const turn = useRef(0);
  const [look, setLook] = useState<Look>({ wanted: "forecast", method: "average", type: ALL, period: "year", ahead: null, cell: null, move: false, focus: false, table: null });
  const camera = useRef<Camera | null>(null); // where the map was left
  const [form, setForm] = useState(() => fill(blank())); // the log entry being typed
  const typist = useRef<string | null>(null); // and who is typing it
  useEffect(() => { loadRelease().then(setRelease, () => setFailed(true)); }, []);
  useEffect(() => {
    const follow = () => {
      const to = fromAddress();
      setPage(to);
      if (to !== "map") setLook((l) => (l.focus ? { ...l, focus: false } : l)); // left before the map was ready
    };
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
      if (!isTab(fromAddress())) location.hash = "sign-in";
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

  const roomy = useRoomy();
  // What this person may open. The server checks again on every request.
  const open: PageName = isTab(page) ? page
    : !live ? "map"
    : page === "privacy" ? "privacy"
    : !user ? "sign-in"
    : user.mustChange ? "password"
    : page === "sign-in" ? "log"
    : (page === "accounts" || page === "changes") && user.role !== "admin" ? "log" : page;
  const members: [PageName, string][] = !live || user === undefined ? []
    : !user ? [["sign-in", "Sign in"]]
    : [["log", "Shared log"], ...(user.role === "admin" ? [["accounts", "Accounts"], ["changes", "Change record"]] as [PageName, string][] : []), ["password", "Password"]];
  const links: [PageName, string][] = [...members, ...(live ? [["privacy", "Privacy"]] as [PageName, string][] : [])];

  return (
    <>
      <a className="skip" href="#main" onClick={(e) => { e.preventDefault(); document.getElementById("main")!.focus(); }}>Skip to the main content</a>
      <header className="band">
        <div className="in">
          <div>
            <h1>Lantern Durham</h1>
            <p className="wide">Where recorded incidents cluster in Durham City, this month and in the months ahead.</p>
          </div>
          <p>Independent project. Not a Durham Constabulary service. Emergency 999, non-emergency 101.</p>
        </div>
      </header>
      <nav className="band" aria-label="Pages">
        <div className="in">
          <div className="tabs">{TABS.map(([p, name]) => (
            <a key={p} href={p === "map" ? "#" : `#${p}`} aria-current={open === p ? "page" : open === "table" && p === "map" ? "true" : undefined}>
              <svg viewBox="0 0 24 24" aria-hidden="true"><path d={ICONS[p]} /></svg>{name}
            </a>
          ))}</div>
          <div className="account">
            {links.map(([p, name]) => <a key={p} href={`#${p}`} aria-current={open === p ? "page" : undefined}>{name}</a>)}
            {user && <span className="who">{user.username}, {roleName(user.role)} <button onClick={signOut}>Sign out</button></span>}
          </div>
        </div>
      </nav>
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
        {release && (open === "map" || open === "table") && <Explorer r={release} tab={open} look={look} setLook={setLook} camera={camera} onLog={user && !user.mustChange ? (c) => {
          setForm((f) => (!f.editing && f.draft.square === release.squares[c].ref ? f : fill({ ...(f.editing ? blank() : f.draft), square: release.squares[c].ref })));
          location.hash = "log";
        } : undefined} />}
        {release && open === "learning" && <Learning r={release} when={look.ahead ?? opening(release)} cell={look.cell ?? release.forecasts[ALL].averageRank.indexOf(1)} onPick={(c) => setLook((l) => ({ ...l, cell: c, move: true }))} />}
        {release && open === "area" && <MyArea r={release} onMap={(c) => {
          setLook((l) => ({ ...l, wanted: "recorded", type: ALL, period: "year", cell: c, move: true, focus: true }));
          location.hash = "map";
        }} />}
        {release && open === "results" && <Results r={release} />}
        {open === "about" && <About />}
        {!release && open !== "about" && (isTab(open) || open === "log") && (
          <p className="band" role={failed ? "alert" : "status"}>
            {failed ? "The figures could not be loaded. Check your connection and reload the page." : "Loading the figures..."}
          </p>
        )}
      </main>
      {!(roomy && open === "map" && release) && <Credit />}
    </>
  );
}

// Room for the map page to fit the window. In rem, so larger text goes back to an ordinary page.
const ROOMY = matchMedia("(min-width: 80rem) and (min-height: 38rem), (min-width: 62.5rem) and (min-height: 44rem)");
const useRoomy = () => useSyncExternalStore((f) => { ROOMY.addEventListener("change", f); return () => ROOMY.removeEventListener("change", f); }, () => ROOMY.matches);

type ExplorerProps = { r: Release; tab: "map" | "table"; look: Look; setLook: (f: (l: Look) => Look) => void; camera: RefObject<Camera | null>; onLog?: (cell: number) => void };

function Explorer({ r, tab, look, setLook, camera, onLog }: ExplorerProps) {
  const { wanted, method, type, period, move, focus } = look;
  const cell = look.cell ?? r.forecasts[ALL].averageRank.indexOf(1);
  const change = (part: Partial<Look>) => setLook((l) => ({ ...l, ...part }));
  const [filters, setFilters] = useState(false); // on a phone the filters fold away so that the map comes first
  const heading = useRef<HTMLHeadingElement>(null);
  const card = useRef<HTMLDivElement>(null);
  const side = useRef<HTMLDivElement>(null);
  const roomy = useRoomy();
  useEffect(() => { side.current?.scrollTo(0, 0); }, [cell]); // a new square is read from its top
  useEffect(() => {
    document.title = tab === "table" ? "Table - Lantern Durham" : "Lantern Durham";
    return () => { document.title = "Lantern Durham"; };
  }, [tab]);
  useEffect(() => {
    if (!focus || tab !== "map") return;
    if (card.current?.offsetParent) { // a phone: the map, with the card that sums up the square
      card.current.focus({ preventScroll: true });
      card.current.closest(".tool")!.scrollIntoView();
    } else heading.current?.focus();
    change({ focus: false });
  }, [focus, tab]);

  const info = r.types.find((t) => t.name === type);
  const months = useMemo(() => ahead(r), [r]);
  const due = look.ahead ?? opening(r);
  const forecast = useMemo(() => forecastFor(r, type, due), [r, type, due]);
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
      ? (byModel ? modelLevel : forecast!.level).map((l, c) => (l ? l + 1 : forecast![method][c] >= (byModel ? LEAST : Number.MIN_VALUE) ? 1 : 0))
      : recorded.map((v) => edges.filter((e) => v >= e).length)), [view, forecast, recorded, edges, method, byModel, modelLevel]);

  const { lastMonth } = r.version;
  const typeName = type === ALL ? "all types except drugs and weapons" : lower(type);
  const when = period === "year" ? `the 12 months to ${month(lastMonth)}` : month(period);

  /** Choose a square from the table or place list: show it on the map and take the reader to the details. */
  function open(c: number) {
    change({ cell: c, move: true, focus: true });
    if (tab === "table") location.hash = "map";
  }

  const notes = (
    <>
      {view === "forecast" && (byModel
        ? <ModelNote r={r} f={forecast!} level={modelLevel} type={type} distance={months.indexOf(due)} />
        : <ShadingNote f={forecast!} month={month(lastMonth)} />)}
    </>
  );

  return (
    <>
      <section className="band" aria-labelledby="view-title">
        <div className="in">
          <div className="heading">
          <h2 id="view-title">
            {view === "forecast" ? `Forecast for ${month(due)}` : `Recorded incidents, ${when}`}
          </h2>
          <p>{view === "forecast"
            ? `${due === today() ? "This month. " : ""}Based on police data to ${month(lastMonth)}, ${late(lastMonth) ? "the latest when this was made" : "the latest published"}.`
            : `${plural(recorded.reduce((a, b) => a + b, 0), "incident")} in the squares, for ${typeName}.`}</p>
          </div>
          <div className="bar">
            <div role="group" aria-label="Which figures to show" className="seg">
              <button aria-pressed={view === "forecast"} disabled={!forecast} onClick={() => change({ wanted: "forecast" })}>Forecast</button>
              <button aria-pressed={view === "recorded"} onClick={() => change({ wanted: "recorded" })}>Recorded</button>
            </div>
            <a className="swap" href={tab === "map" ? "#table" : "#"}><span className="sr">Show as a </span>{tab === "map" ? "Table" : "Map"}</a>
            <button className="filters" aria-expanded={filters} aria-controls="filters" onClick={() => setFilters(!filters)}>{filters ? "Hide filters" : "Filters"}</button>
            <p className="chosen m">{view === "forecast" ? `Police data to ${month(lastMonth)}, ${byModel ? "machine learning model" : "12-month average (recommended)"}` : period === "year" ? "Last 12 months" : month(period)}, {typeName}</p>
            <div id="filters" className={filters ? "open" : ""}>
            {view === "forecast" && (
              <label>Month
                <select value={due} onChange={(e) => change({ ahead: e.target.value })}>
                  {months.map((m) => <option key={m} value={m}>{month(m)}{m === today() ? " (this month)" : ""}</option>)}
                </select>
              </label>
            )}
            {view === "forecast" && (
              <label>Forecast by
                <select value={method} onChange={(e) => change({ method: e.target.value as Method })}>
                  <option value="average">12-month average (recommended)</option>
                  <option value="model">Machine learning model</option>
                </select>
              </label>
            )}
            <label>Incident type
              <select value={type} onChange={(e) => change({ type: e.target.value })}>
                <option value={ALL}>All types except drugs and weapons</option>
                {r.types.map((t) => <option key={t.name}>{t.name}</option>)}
              </select>
            </label>
            {view === "recorded" && (
              <label>Month
                <select value={period} onChange={(e) => change({ period: e.target.value })}>
                  <option value="year">Last 12 months</option>
                  {[...r.months].reverse().map((m) => <option key={m} value={m}>{month(m)}</option>)}
                </select>
              </label>
            )}
            </div>
          </div>
          {info && !info.forecast && (
            <p className="note" role="status">
              {info.policeLed
                ? `No forecast for ${lower(type)}. These records partly reflect where police search, so they are shown as recorded counts only and left out of every total.`
                : `Too few incidents to forecast ${lower(type)}: ${info.testIncidents} in the 12 test months, and at least 100 are needed. Recorded counts are shown instead.`}
            </p>
          )}
          {tab === "map" && <div className={roomy ? "tool fit" : "tool"}>
            <div>
              <Search r={r} onPick={open} locate />
              <p className="caveat"><b>Counts, not your personal risk.</b> Busy places record more.</p>
              <MapGuard><CrimeMap free={roomy} r={r} camera={camera} shade={shade} view={view} cell={cell} move={move} onMoved={() => change({ move: false })} onPick={(c) => change({ cell: c })} /></MapGuard>
              <div className="peek" key={cell} ref={card} tabIndex={-1} role="group" aria-label={place(r, cell)}>
                <div>
                  <b>{place(r, cell)}</b>
                  {view === "forecast"
                    ? <><span>12-month average <b>{number(forecast!.average[cell])}</b> (recommended)</span><span>Machine learning model <b>{number(forecast!.model[cell])}</b></span></>
                    : <span>{plural(recorded[cell], "incident")}, {when}</span>}
                </div>
                <button onClick={() => heading.current?.focus()}>Details</button>
              </div>
              <Key view={view} byModel={byModel} edges={edges} max={Math.max(...recorded)} />
              {!roomy && <>{notes}<Facts r={r} /></>}
            </div>
            <div className="side" ref={side} {...(roomy && { tabIndex: 0, role: "group", "aria-label": "About this square and the map" })}>
            <Panel ref={heading} r={r} cell={cell} type={type} when={due} forecast={forecast} modelLevel={modelLevel} history={history} onLog={onLog} />
              {roomy && <>{notes}<Facts r={r} /><Credit /></>}
            </div>
          </div>}
          <p className="sr" role="status">{`Selected: ${place(r, cell)}`}</p>
          {tab === "table" && <>
            <p className="caveat"><b>Counts, not your personal risk.</b> Busy places record more. Choose a square to see it on the map.</p>
            {view === "forecast" && <p className="m">{byModel
              ? "Highest 5% and next 10% are the squares the model ranks at the top."
              : "Highest counts marks the top 5% of squares, and high count the next 10%."}</p>}
            {notes}
            <Facts r={r} />
            <SquareTable key={view + method + due} saved={look.table} save={(table) => change({ table })} r={r} view={view} forecast={forecast} modelLevel={byModel ? modelLevel : undefined} recorded={recorded} recordedRank={recordedRank} history={history}
              cell={cell} onPick={open} caption={view === "forecast"
                ? `Forecast incidents in ${month(due)}, ${typeName}${byModel ? ", ordered by the machine learning model" : ""}` : `Recorded incidents in ${when}, ${typeName}`} />
          </>}
        </div>
      </section>
    </>
  );
}

function Key({ view, byModel, edges, max }: { view: View; byModel: boolean; edges: number[]; max: number }) {
  const items = byModel
    ? [["f3", "Model's highest 5% of squares"], ["f2", "Next 10%"], ["f1", "Lower forecast"], ["f0", "Under 0.1 incidents"]]
    : view === "forecast"
    ? [["f3", "Highest counts: top 5% of squares"], ["f2", "High count: next 10%"], ["f1", "Lower count"], ["f0", "None in 12 months"]]
    : [...edges.map((e, i) => {
        const top = i + 1 < edges.length ? edges[i + 1] - 1 : max;
        return [`r${i + 1}`, top > e ? `${e} to ${top}` : `${e}`];
      }).reverse(), ["f0", "None"]];
  return <ul className="key" aria-label="Map key">{items.map(([c, t]) => <li key={c}><i className={c} aria-hidden="true" />{t}</li>)}</ul>;
}

/** Police publish a month about two months after it ends. Much later than that, newer data is out and this copy has not been updated. */
const late = (last: string) => { const [y, m] = last.split("-").map(Number), [Y, M] = today().split("-").map(Number); return (Y - y) * 12 + M - m > 3; };

function ModelNote({ r, f, level, type, distance }: { r: Release; f: Forecast; level: number[]; type: string; distance: number }) {
  const picks = level.filter((l) => l === 2).length;
  const both = level.filter((l, c) => l === 2 && f.level[c] === 2).length;
  const target = Math.round(level.length * 0.05);
  const { verdict } = r.tests.learning.ahead.tests[distance], lead = r.tests.older.leads[type]?.result;
  const single = r.tests.learning.ahead.types[type]?.find((t) => t.lead === distance + 1);
  return (
    <p className="m">
      The model picked {plural(picks, "square")} for its highest 5%{picks < target && `, fewer than the usual ${target} because it leaves out ties and forecasts under 0.1`}. The 12-month average also puts {both} of them in its highest 5%.{" "}
      {type !== ALL && "Single incident types use the first version of the model. "}
      {type === ALL
        ? `This far ahead the model won ${verdict.wins} of ${verdict.months} test months${verdict.gap <= 0 ? ", no better than the average, so the average is recommended." : verdict.result !== "better" ? ", but its lead could be luck, so the average is recommended." : ", a proven lead. The average stays recommended because the model has not proved better at every distance."}`
        : single
        ? `This far ahead it won ${single.wins} of 12 test months for this type${single.wins > 6 ? ", too few months to prove a lead" : ""}, so the average is recommended.`
        : lead === "model"
        ? "On older months the model beat the 12-month average for this type, but a plain average of all earlier months did as well, so the average is still recommended."
        : lead
        ? "The model led for this type in the latest 12 test months, but older months did not confirm it, so the average is recommended."
        : "The model did not win enough test months to beat the average, so the average is recommended."}
    </p>
  );
}

function ShadingNote({ f, month }: { f: Forecast; month: string }) {
  const care = f.average.filter((_, c) => f.level[c] === 2);
  const some = f.average.filter((v) => v > 0).length;
  const target = Math.round(f.average.length * 0.05);
  const least = Math.round(Math.min(...care) * 12);
  return (
    <p className="m">
      {plural(care.length, "square")} {care.length === 1 ? "has" : "have"} the highest counts
      {care.length < target && (some <= target
        ? `, fewer than the usual ${target} because no other square recorded any`
        : `, fewer than the usual ${target} because the next squares are tied and picking some would be arbitrary`)}.
      {" "}Each recorded at least {plural(least, "incident")} in the 12 months to {month}.
    </p>
  );
}

function About() {
  const items = [
    ["No personal data", "The forecast sees only a square, a month and an incident type. No names, ethnicity, age, income or home addresses."],
    ["Places still have people in them", "A forecast about a place can affect everyone who lives there. The results page shows where false alarms fall."],
    ["Drugs and weapons left out", "Those records partly reflect where police search. Forecasting from them could send officers back to the same streets."],
    ["Locations are approximate", "Police move published locations to nearby map points to protect victims, so an incident can fall in a neighbouring square."],
    ["Only recorded incidents", "Many incidents are never reported. A low count is not proof that nothing happened."],
    ["No per-person rates", "Dividing by residents would mislead in a city centre full of visitors, students and shoppers. That needs footfall data, which this project does not have."],
  ];
  return (
    <Page id="about-title" title="Built to forecast places, never people">
      <p className="lead">Lantern Durham is an independent machine learning project. It forecasts which 250 m squares of Durham City will have the most police-recorded incidents, and shows openly how well that works.</p>
      <p className="warning"><b>Use it for prevention:</b> lighting, design and support. It is never grounds to stop or search anyone.</p>
      <div className="safe">{items.map(([h, p]) => <div key={h}><h3>{h}</h3><p>{p}</p></div>)}</div>
      <h3>Before anyone could rely on it</h3>
      <p>It would need a data protection impact assessment, an equality impact assessment, independent testing and local consultation. Both assessments have been drafted for specialists to review, but not approved. The testing and consultation have not been done.</p>
    </Page>
  );
}

const licences = inside("licences");

function Credit() {
  return (
    <footer className="band">
      <div className="in">
        <p className="m credit">
          Contains public sector information licensed under
          the <a href="https://www.nationalarchives.gov.uk/doc/open-government-licence/version/3/">Open Government Licence v3.0</a>:
          crime records from <a href="https://data.police.uk/">data.police.uk</a> and the English Indices of Deprivation 2025. Streets and places: ©{" "}
          <a href="https://www.openstreetmap.org/copyright">OpenStreetMap contributors</a>, <a href="https://opendatacommons.org/licenses/odbl/1-0/">Open Database License</a>, supplied by the Overture Maps Foundation.
          {!licences && <>{" "}<a href="licences.txt">Software and font licences</a>.</>}
        </p>
        {licences && <>
          <p className="m">This is an offline copy. It needs no internet, does not update, and has no logins or shared log.</p>
          <details><summary>Software and font licences</summary><pre>{JSON.parse(licences)}</pre></details>
        </>}
      </div>
    </footer>
  );
}
