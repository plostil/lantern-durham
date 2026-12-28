import { useEffect, useId, useLayoutEffect, useMemo, useRef, useState } from "react";
import { cellAt, loadStreets, type Release } from "./data";

type Found = { name: string; detail: string; cell: number };
const plain = (s: string) => s.toLowerCase().normalize("NFD").replace(/[^a-z0-9 ]/g, "").trim();

/** Streets by name. One name can belong to streets in different villages, so each is listed with the place it is near. */
function streetList(r: Release, streets: GeoJSON.FeatureCollection): Found[] {
  const best = new Map<string, Found & { size: number }>();
  for (const { properties: p, geometry: g } of streets.features) {
    if (!p?.n || p.k === "green" || p.k === "water" || p.k === "stream" || (g.type !== "LineString" && g.type !== "MultiLineString")) continue;
    for (const line of g.type === "LineString" ? [g.coordinates] : g.coordinates) {
      const cell = cellAt(r, line[line.length >> 1] as [number, number]);
      if (cell === null) continue;
      const key = `${p.n}|${r.squares[cell].near}`;
      if ((best.get(key)?.size ?? 0) < line.length) best.set(key, { name: p.n, detail: `near ${r.squares[cell].near}`, cell, size: line.length });
    }
  }
  return [...best.values()];
}

/** Type a street, an area or a square, and choose from the matches. */
export function Search({ r, onPick, label = "Find a street, area or square", locate }: { r: Release; onPick: (cell: number) => void; label?: string; locate?: boolean }) {
  const id = useId();
  const [text, setText] = useState("");
  const [open, setOpen] = useState(false);
  const [at, setAt] = useState(0);
  const [streets, setStreets] = useState<Found[]>([]);
  const [ready, setReady] = useState<boolean | null>(null); // null while the street names load
  const alive = useRef(true);
  const list = useRef<HTMLUListElement>(null);
  useEffect(() => {
    alive.current = true;
    loadStreets().then((s) => { if (alive.current) { setStreets(streetList(r, s)); setReady(true); } }, () => { if (alive.current) setReady(false); }); // areas and squares still work
    return () => { alive.current = false; };
  }, [r]);
  const fixed = useMemo<Found[]>(() => [
    ...r.places.map((p) => ({ name: p.name, detail: "area", cell: cellAt(r, p.at)! })),
    ...r.squares.map((s, cell) => ({ name: `Square ${s.ref}`, detail: `near ${s.near}`, cell })),
  ], [r]);
  const want = plain(text).replace(/^square (?=.)/, "");
  const found = useMemo(() => {
    if (!want) return [];
    const score = (f: Found) => {
      const name = plain(f.name).replace(/^square /, "");
      return name === want ? 0 : name.startsWith(want) ? 1 : name.includes(` ${want}`) ? 2 : 9;
    };
    return [...fixed, ...streets].map((f) => [score(f), f] as const).filter(([s]) => s < 9)
      .sort(([a, x], [b, y]) => a - b || Number(y.detail === "area") - Number(x.detail === "area") || x.name.localeCompare(y.name, "en", { numeric: true }))
      .slice(0, 7).map(([, f]) => f);
  }, [want, fixed, streets]);
  const showing = open && want !== "";
  // Fit the list to the room left above an on-screen keyboard, moving the box up if that is too little.
  useLayoutEffect(() => {
    const ul = list.current!, box = ul.parentElement!;
    if (!showing || !found.length) return;
    const view = window.visualViewport, bottom = () => (view ? view.offsetTop + view.height : innerHeight) - ul.getBoundingClientRect().top - 8;
    ul.style.maxHeight = "";
    if (bottom() < Math.min(ul.scrollHeight, 240)) box.scrollIntoView();
    ul.style.maxHeight = `${Math.max(bottom(), 100)}px`;
  }, [showing, found]);
  useEffect(() => { list.current?.children[at]?.scrollIntoView({ block: "nearest" }); }, [at]);

  const [told, setTold] = useState(""); // what came of asking where the reader is
  /** The browser asks first. The position stays on this device: it only picks a square. */
  function here() {
    setTold("Finding you...");
    navigator.geolocation.getCurrentPosition((p) => {
      if (!alive.current) return;
      const cell = cellAt(r, [p.coords.longitude, p.coords.latitude]);
      setTold(cell === null ? "You are outside the area this map covers." : "");
      if (cell !== null) onPick(cell);
    }, () => { if (alive.current) setTold("Your location could not be read. Search for a street instead."); }, { timeout: 10_000 });
  }

  function pick(f: Found) {
    setText("");
    setOpen(false);
    onPick(f.cell);
  }
  return (
    <div className="search" onBlur={(e) => { if (!e.currentTarget.contains(e.relatedTarget)) setOpen(false); }}>
      <label htmlFor={id}>{label}</label>
      <div className="find">
      <input id={id} role="combobox" aria-expanded={showing && found.length > 0} aria-controls={`${id}-list`} aria-autocomplete="list" autoComplete="off" spellCheck={false}
        aria-activedescendant={showing && found[at] ? `${id}-${at}` : undefined} value={text} placeholder="Street, area or square"
        onChange={(e) => { setText(e.target.value); setOpen(true); setAt(0); }} onFocus={() => setOpen(true)}
        onKeyDown={(e) => {
          if (e.key === "Escape") setOpen(false);
          else if (e.key === "Enter" && showing && found[at]) { e.preventDefault(); pick(found[at]); }
          else if ((e.key === "ArrowDown" || e.key === "ArrowUp") && found.length) {
            e.preventDefault();
            setOpen(true);
            setAt((at + (e.key === "ArrowDown" ? 1 : found.length - 1)) % found.length);
          }
        }} />
      {locate && "geolocation" in navigator && <button type="button" onClick={here}>Use my location</button>}
      </div>
      <ul ref={list} id={`${id}-list`} role="listbox" aria-label="Matches" hidden={!showing || !found.length}>
        {showing && found.map((f, i) => (
          <li key={f.name + f.detail} id={`${id}-${i}`} role="option" aria-selected={i === at} onPointerDown={(e) => e.preventDefault()} onClick={() => pick(f)}>
            <b>{f.name}</b> <span>{f.detail}</span>
          </li>
        ))}
      </ul>
      <div role="status">
        {told && !showing && <p className="none">{told}</p>}
        {showing && (found.length ? <span className="sr">{found.length} {found.length === 1 ? "match" : "matches"}</span>
          : <p className="none">{ready === null ? "Street names are still loading." : ready ? "No match. Try a street or area in Durham City. Postcodes are not covered."
            : "Street names could not be loaded. Try an area, such as Belmont, or a square, such as L16."}</p>)}
      </div>
    </div>
  );
}
