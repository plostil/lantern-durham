import { useCallback, useEffect, useRef, useState, type FormEvent } from "react";
import { Page, Problem } from "./Page";
import { ask, day, Refused, roleName, type Account, type Change, type User } from "./session";

type Props = { user: User; onSignedOut: () => void };

export function Accounts({ user, onSignedOut }: Props) {
  const [accounts, setAccounts] = useState<Account[] | null>(null);
  const [fresh, setFresh] = useState<{ username: string; password: string } | null>(null);
  const [problem, setProblem] = useState("");
  const [said, setSaid] = useState("");
  const [busy, setBusy] = useState(false);
  const working = useRef(false);
  const shown = useRef<HTMLDivElement>(null);

  const issued = useRef(0), applied = useRef(0);
  const refresh = useCallback(async () => {
    const turn = ++issued.current;
    try {
      const x = await ask<{ users: Account[] }>("/admin/users");
      if (turn < applied.current) return; // a slow reply must not replace a newer one
      applied.current = turn;
      setAccounts(x.users);
    } catch (x) {
      if (turn > applied.current) throw x;
    }
  }, []);
  const failed = useCallback((x: unknown) => {
    if (x instanceof Refused && x.status === 401) onSignedOut();
    else setProblem((x as Error).message);
  }, [onSignedOut]);
  useEffect(() => { refresh().catch(failed); }, [refresh, failed]);
  useEffect(() => { if (fresh) shown.current?.focus(); }, [fresh]);

  async function change(work: () => Promise<{ user: Account; password?: string }>, done: (a: Account) => string, then?: () => void) {
    if (working.current) return;
    working.current = true;
    setBusy(true);
    setProblem("");
    setSaid("");
    setFresh(null);
    try {
      const x = await work();
      then?.();
      setSaid(done(x.user));
      if (x.password) setFresh({ username: x.user.username, password: x.password });
    } catch (x) {
      failed(x);
    }
    await refresh().catch(failed); // after a failure too, as the change may have been saved
    working.current = false;
    setBusy(false);
  }

  async function create(e: FormEvent<HTMLFormElement>) {
    e.preventDefault();
    const form = e.currentTarget, f = new FormData(form);
    const body = { username: String(f.get("username")).trim().toLowerCase(), role: f.get("role") };
    const box = form.elements.namedItem("username") as HTMLInputElement, typed = box.value;
    await change(() => ask("/admin/users", "POST", body), (a) => `Account ${a.username} made.`, () => { if (box.value === typed) form.reset(); });
  }

  return (
    <Page title="Accounts">
      <p>Use made-up usernames, not real names. No email address is kept.</p>
      <Problem text={problem} />
      <p role="status">{said}</p>
      {fresh && (
        <div className="warning" ref={shown} tabIndex={-1} role="group" aria-label="Temporary password">
          <p>Temporary password for <b>{fresh.username}</b>:</p>
          <p className="secret">{fresh.password}</p>
          <p>It is shown only now. Give it to them privately. They will choose their own when they sign in.</p>
          <button onClick={() => { setFresh(null); document.getElementById("accounts-title")!.focus(); }}>I have noted it</button>
        </div>
      )}
      <div className="split">
        <form className="stack" onSubmit={create} aria-labelledby="new-title">
          <h3 id="new-title">Make an account</h3>
          <label>Username
            <input name="username" pattern="[A-Za-z0-9][A-Za-z0-9_\-]{2,29}" maxLength={30} autoCapitalize="none" autoComplete="off" spellCheck={false} required aria-describedby="name-hint" /></label>
          <p className="m" id="name-hint">3 to 30 letters, numbers, hyphens or underscores.</p>
          <label>Role<select name="role" defaultValue="officer"><option value="officer">Officer (demo)</option><option value="admin">Admin</option></select></label>
          <button className="main" aria-disabled={busy}>Make account</button>
        </form>
        <div>
          <h3 id="accounts-title" tabIndex={-1}>All accounts</h3>
          {accounts === null ? !problem && <p>Loading...</p> : (
            <ul className="entries">
              {accounts.map((a) => (
                <li key={a.id}>
                  <div><b>{a.username}</b><span>{roleName(a.role)}</span>
                    <span className="m">{a.disabled ? "Disabled" : a.mustChange ? "Has a temporary password" : "Active"}{a.username === user.username && ", this is you"}</span></div>
                  {a.username !== user.username && (
                    <div className="row">
                      <button aria-disabled={busy} aria-label={`Reset password for ${a.username}`} onClick={() => change(() => ask(`/admin/users/${a.id}/reset`, "POST"), (x) => `Password reset for ${x.username}.`)}>Reset password</button>
                      <button aria-disabled={busy} aria-label={`${a.disabled ? "Enable" : "Disable"} ${a.username}`} onClick={() => change(() => ask(`/admin/users/${a.id}/access`, "PUT", { disabled: !a.disabled }), (x) => `${x.username} is now ${x.disabled ? "disabled and signed out" : "enabled"}.`)}>{a.disabled ? "Enable" : "Disable"}</button>
                    </div>
                  )}
                </li>
              ))}
            </ul>
          )}
        </div>
      </div>
    </Page>
  );
}

const words = (d: Change["before"]) => (d ? [d.crimeType, d.date && day(d.date), d.square && `square ${d.square}`].filter(Boolean).join(", ") : "");

export function Changes({ onSignedOut }: Pick<Props, "onSignedOut">) {
  const [changes, setChanges] = useState<Change[] | null>(null);
  const [more, setMore] = useState(false);
  const [problem, setProblem] = useState("");
  const reading = useRef(false);
  const goTo = useRef<number | null>(null);
  useEffect(() => { // the button goes away with the last page, so carry on from the first change it brought
    if (goTo.current !== null) document.getElementById(`record-${goTo.current}`)?.focus();
    goTo.current = null;
  }, [changes]);
  const read = useCallback(async (before?: number) => {
    if (reading.current) return;
    reading.current = true;
    try {
      const x = await ask<{ changes: Change[]; more: boolean }>(`/admin/changes${before ? `?before=${before}` : ""}`);
      setChanges((old) => (before && old ? [...old, ...x.changes] : x.changes));
      setMore(x.more);
      if (before && !x.more) goTo.current = x.changes[0]?.id ?? null;
      setProblem("");
    } catch (x) {
      if (x instanceof Refused && x.status === 401) onSignedOut();
      else setProblem((x as Error).message);
    }
    reading.current = false;
  }, [onSignedOut]);
  useEffect(() => { read(); }, [read]);
  return (
    <Page title="Change record">
      <p>Who added, changed or removed each invented entry, and who changed an account. This site cannot edit or delete it.</p>
      <Problem text={problem} />
      {changes && (
        <div className="wrap" role="region" aria-label="Change record" tabIndex={0}>
          <table className="record">
            <caption>Newest first. Entries are invented.</caption>
            <thead><tr>{["When", "Who", "What", "Before", "After"].map((h) => <th key={h} scope="col">{h}</th>)}</tr></thead>
            <tbody>
              {changes.map((c) => (
                <tr key={c.id}>
                  <th scope="row" id={`record-${c.id}`} tabIndex={-1}>{new Date(c.at).toLocaleString("en-GB", { dateStyle: "medium", timeStyle: "short", timeZone: "Europe/London" })}</th>
                  <td data-l="Who">{c.actor}</td>
                  <td data-l="What">{c.subject === "entry" ? `${c.action} entry ${c.subjectId}` : `${c.action}: ${c.after?.username}, ${roleName(c.after?.role as User["role"])}`}</td>
                  <td data-l="Before">{words(c.before) || "-"}</td>
                  <td data-l="After">{(c.subject === "entry" && words(c.after)) || "-"}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
      {more && <p className="more"><button onClick={() => read(changes!.at(-1)!.id)}>Show older changes</button></p>}
    </Page>
  );
}
