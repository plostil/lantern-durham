import { useCallback, useEffect, useRef, useState, type FormEvent } from "react";
import type { Release } from "./data";
import { Page, Problem } from "./Page";
import { ask, day, Refused, today, type Entry, type User } from "./session";

const EVERY = 15_000;
type Draft = { crimeType: string; date: string; square: string };
/** What is being typed, the entry it changes if any, and a key that is new whenever either differs. The server
    uses the key to add an entry once, however often it is sent. App holds this, so it outlasts a look at the map. */
export type Form = { draft: Draft; editing: Entry | null; key: string };
type SetForm = (next: (now: Form) => Form) => void;
const newKey = () => [...crypto.getRandomValues(new Uint8Array(16))].map((b) => b.toString(16).padStart(2, "0")).join("");
export const fill = (draft: Draft, editing: Entry | null = null): Form => ({ draft, editing, key: newKey() });
export const blank = (): Draft => ({ crimeType: "", date: today(), square: "" });
type Props = { r: Release; user: User; form: Form; setForm: SetForm; onSignedOut: () => void };
type Message = { text: string; bad: boolean; at: "form" | "list" };

export function Log({ r, user, form, setForm, onSignedOut }: Props) {
  const ref = (cell: number) => r.squares[cell].ref;
  const { draft, editing } = form;
  const [entries, setEntries] = useState<Entry[] | null>(null);
  const [total, setTotal] = useState(0);
  const [asking, setAsking] = useState<Entry | null>(null); // the entry, as it was when Remove was pressed
  const [ready, setReady] = useState(false); // a moment after asking, so a double tap cannot also press "Yes, remove"
  const [message, setMessage] = useState<Message | null>(null);
  const [stale, setStale] = useState("");
  const [busy, setBusy] = useState(false);
  const working = useRef(false);
  const issued = useRef(0), applied = useRef(0);
  const focusOn = useRef<string | null>(null);
  const current = useRef(form);
  const unheard = useRef<(Draft & { id: number }) | null>(null); // a change to an entry whose reply was lost
  current.current = form;
  useEffect(() => setForm((f) => (f.editing || f.draft.crimeType || f.draft.square ? f : fill(blank()))), [setForm]); // the day may have changed
  useEffect(() => { // the button that was pressed may have gone, so say where the reader goes next
    if (!focusOn.current) return;
    (document.getElementById(focusOn.current) ?? document.getElementById("entries-title"))?.focus();
    focusOn.current = null;
  });
  useEffect(() => {
    setReady(false);
    const wait = setTimeout(() => setReady(true), 600);
    return () => clearTimeout(wait);
  }, [asking]);

  const cell = r.squares.findIndex((s) => s.ref === draft.square.trim().toUpperCase());
  const where = (c: number) => `Near ${r.squares[c].near}, ${ref(c)}`;
  const label = (e: Entry) => `${e.crimeType}, ${day(e.date)}, ${where(e.square)}`;
  const asDraft = (e: Entry): Draft => ({ crimeType: e.crimeType, date: e.date, square: ref(e.square) });
  const type = (part: Partial<Draft>) => setForm((f) => fill({ ...f.draft, ...part }, f.editing));
  const say = (text: string, at: Message["at"], bad = false) => setMessage({ text, at, bad });

  const refresh = useCallback(async () => {
    const turn = ++issued.current;
    try {
      const reply = await ask<{ entries: Entry[]; total: number }>("/log");
      if (turn < applied.current) return; // a slow reply must not replace a newer one
      applied.current = turn;
      const held = document.activeElement?.closest("li[id^=entry-]")?.id;
      if (held && !reply.entries.some((e) => `entry-${e.id}` === held)) focusOn.current = "entries-title"; // it is about to go
      setEntries(reply.entries);
      setTotal(reply.total);
      setStale("");
    } catch (x) {
      if (turn < applied.current) return;
      if (x instanceof Refused && x.status === 401) return onSignedOut();
      setStale((x as Error).message);
    }
  }, [onSignedOut]);

  useEffect(() => {
    const look = () => { if (document.visibilityState === "visible") refresh(); };
    applied.current = issued.current;
    look();
    const timer = setInterval(look, EVERY);
    addEventListener("focus", look);
    document.addEventListener("visibilitychange", look);
    return () => {
      applied.current = Infinity; // ignore replies that arrive after leaving
      clearInterval(timer);
      removeEventListener("focus", look);
      document.removeEventListener("visibilitychange", look);
    };
  }, [refresh]);

  // If someone changes an entry while its removal is being confirmed, ask again about the entry as it is now.
  useEffect(() => {
    if (!asking || !entries || working.current) return;
    const present = entries.find((e) => e.id === asking.id);
    if (present?.version === asking.version) return;
    if (document.activeElement?.closest(`#entry-${asking.id}`) || document.activeElement === document.body) focusOn.current = `remove-${asking.id}`;
    setAsking(null);
    say(present ? `This entry was changed before you removed it. It now says: ${label(present)}.` : "This entry is no longer in the list.", "list", true);
  }, [entries, asking]);

  /** Do one change, show any refusal, then read the log again. `target` is the entry it acts on. */
  async function change<T>(work: () => Promise<T>, done: string, at: Message["at"], target?: Entry): Promise<T | Entry | false> {
    if (working.current) return false;
    working.current = true;
    setBusy(true);
    setMessage(null);
    const sent = form.key;
    const next = (to: Form) => setForm((f) => (f.key === sent ? to : f)); // they may have moved on while this was being saved
    const inForm = target !== undefined && editing?.id === target.id;
    try {
      const result = await work();
      say(done, at);
      return result;
    } catch (x) {
      if (!(x instanceof Refused) && inForm && at === "form") unheard.current = { ...draft, square: ref(cell), id: target.id };
      if (x instanceof Refused && x.status === 401) { onSignedOut(); return false; }
      const present = x instanceof Refused ? x.entry : undefined;
      if (present) {
        if (at === "form" && present.crimeType === draft.crimeType && present.date === draft.date && present.square === cell) {
          say(done, at); // it already says what was asked for, perhaps because the first reply was lost
          return present;
        }
        const was = unheard.current;
        if (at === "form" && was?.id === present.id && was.crimeType === present.crimeType && was.date === present.date && was.square === ref(present.square)) {
          setForm((f) => (f.editing?.id === present.id ? fill(f.draft, present) : f));
          say("Your earlier change had been saved after all. Press Save change again to save this one.", at, true);
          return false;
        }
        say(`${present.mine ? "Your" : `${present.addedBy}'s`} entry was changed first. It now says: ${label(present)}. Your ${at === "form" ? "change was not saved" : "removal did not go ahead"}.`, at, true);
        if (inForm) next(fill(asDraft(present), present));
      } else {
        say((x as Error).message, at, true);
        if (x instanceof Refused) {
          if (inForm && x.status === 404) next(fill(blank()));
          else if (at === "form") next(fill(draft, editing)); // a definite no, so the next try is a new request
        }
      }
      return false;
    } finally {
      working.current = false;
      setBusy(false);
      refresh();
    }
  }

  async function save(e: FormEvent<HTMLFormElement>) {
    e.preventDefault();
    const box = e.currentTarget;
    const sent = form.key;
    if (cell < 0) return say("There is no square with that reference. They run from A1 to AB29.", "form", true);
    const body = { crimeType: draft.crimeType, date: draft.date, square: cell };
    const ok = editing
      ? await change(() => ask<Entry>(`/log/${editing.id}`, "PUT", { ...body, version: editing.version }), "Entry changed.", "form", editing)
      : await change(() => ask<Entry>("/log", "POST", { ...body, key: sent }), "Entry added.", "form");
    if (!ok) return;
    if (current.current.key === sent && (document.activeElement === document.body || box.contains(document.activeElement))) focusOn.current = "type-box";
    // Typing that went on during the save stays, now as a change to the entry as saved.
    setForm((f) => (f.key === sent ? fill(blank()) : editing && f.editing?.id === editing.id ? fill(f.draft, ok as Entry) : f));
  }

  async function remove(entry: Entry) {
    if (!ready || working.current) return;
    const before = form.key;
    const ok = await change(() => ask(`/log/${entry.id}?version=${entry.version}`, "DELETE"), "Entry removed.", "list", entry);
    if (document.activeElement === document.body || document.activeElement?.closest(`#entry-${entry.id}`)) focusOn.current = ok ? "entries-title" : `remove-${entry.id}`;
    setAsking(null);
    if (ok) setForm((f) => (f.key !== before ? f : editing?.id === entry.id ? fill(blank()) : fill(draft, editing)));
  }

  function edit(entry: Entry) {
    setMessage(null);
    setForm(() => fill(asDraft(entry), entry));
    focusOn.current = "type-box";
  }

  const news = (at: Message["at"]) => (
    <>
      <Problem text={message?.at === at && message.bad ? message.text : ""} />
      <p role="status">{message?.at === at && !message.bad && message.text}</p>
    </>
  );

  return (
    <Page title="Shared log">
      <p className="warning"><b>Invented test entries.</b> Do not enter real incidents, names or personal details.</p>
      <p>Everyone who signs in sees the same list. Entries never change the map, the forecast or any police figure.</p>
      <div className="split">
        <form className="stack" onSubmit={save} aria-labelledby="form-title">
          <h3 id="form-title">{editing ? "Change your entry" : "Add an invented entry"}</h3>
          <label>Incident type
            <select id="type-box" value={draft.crimeType} required onChange={(e) => type({ crimeType: e.target.value })}>
              <option value="" disabled>Choose a type</option>
              {r.types.map((t) => t.name).sort().map((t) => <option key={t}>{t}</option>)}
            </select>
          </label>
          <label>Date<input type="date" value={draft.date} min="2020-01-01" max={today()} required onChange={(e) => type({ date: e.target.value })} /></label>
          <label>Square, such as L16
            <input value={draft.square} required maxLength={4} autoCapitalize="characters" autoComplete="off" spellCheck={false} aria-describedby="square-hint"
              onChange={(e) => type({ square: e.target.value })} />
          </label>
          <p className="m" id="square-hint" role="status">{cell >= 0 ? `Near ${r.squares[cell].near}` : "You can also choose a square on the map, then press \"Add a test entry here\"."}</p>
          <div className="row">
            <button className="main" aria-disabled={busy}>{editing ? "Save change" : "Add entry"}</button>
            {editing && <button type="button" onClick={() => { focusOn.current = `change-${editing.id}`; setForm(() => fill(blank())); setMessage(null); }}>Cancel</button>}
          </div>
          {news("form")}
        </form>
        <div>
          <h3 id="entries-title" tabIndex={-1}>Entries</h3>
          {news("list")}
          {stale && <p className="problem" role="alert">This list may be out of date. {stale}</p>}
          {entries === null ? !stale && <p>Loading the log...</p> : entries.length === 0 ? <p>No entries yet.</p> : (
            <ul className="entries" aria-labelledby="entries-title">
              {entries.map((e) => (
                <li key={e.id} id={`entry-${e.id}`} className={editing?.id === e.id ? "on" : ""}>
                  <div><b>{e.crimeType}</b><span>{day(e.date)}</span><span>{where(e.square)}</span><span className="m">Added by {e.mine ? "you" : e.addedBy}</span></div>
                  <div className="row">
                    {e.mine && <button id={`change-${e.id}`} aria-label={`Change ${label(e)}`} onClick={() => edit(e)}>Change</button>}
                    {(e.mine || user.role === "admin") && (asking?.id === e.id
                      ? <><button className="main" aria-disabled={!ready || busy} aria-label={`Yes, remove ${label(asking)}`} onClick={() => remove(asking)}>Yes, remove</button>
                          <button id={`keep-${e.id}`} aria-label={`Keep ${label(asking)}`} onClick={() => { focusOn.current = `remove-${e.id}`; setAsking(null); }}>Keep</button></>
                      : <button id={`remove-${e.id}`} aria-label={`Remove ${label(e)}`} onClick={() => { focusOn.current = `keep-${e.id}`; setAsking(e); setMessage(null); }}>Remove</button>)}
                  </div>
                </li>
              ))}
            </ul>
          )}
          {entries && total > entries.length && <p className="m">Showing the latest {entries.length} of {total} entries by date.</p>}
          <p className="m">Invented test entries. This list checks for changes every 15 seconds.</p>
        </div>
      </div>
    </Page>
  );
}
