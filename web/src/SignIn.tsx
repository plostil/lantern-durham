import { useState, type FormEvent } from "react";
import { Page, Problem } from "./Page";
import { ask, type User } from "./session";

type Props = { onUser: (u: User) => void };
const value = (e: FormEvent<HTMLFormElement>, name: string) => String(new FormData(e.currentTarget).get(name));

export function SignIn({ onUser }: Props) {
  const [problem, setProblem] = useState("");
  const [busy, setBusy] = useState(false);
  async function send(e: FormEvent<HTMLFormElement>) {
    e.preventDefault();
    if (busy) return;
    const body = { username: value(e, "username"), password: value(e, "password") };
    setBusy(true);
    setProblem("");
    try {
      onUser((await ask<{ user: User }>("/login", "POST", body)).user);
    } catch (x) {
      setProblem((x as Error).message);
      setBusy(false);
    }
  }
  return (
    <Page title="Sign in">
      <p>For people testing the shared log. The map and forecast are open to everyone, with no account.</p>
      <p>This is an independent project, not a Durham Constabulary service. Do not use a work username or password here.</p>
      <form className="stack" onSubmit={send}>
        <label>Username<input name="username" autoComplete="username" autoCapitalize="none" spellCheck={false} maxLength={60} required /></label>
        <label>Password<input name="password" type="password" autoComplete="current-password" maxLength={128} required /></label>
        <Problem text={problem} />
        <button className="main" aria-disabled={busy}>Sign in</button>
      </form>
      <p className="m">Signing in sets one cookie, which keeps you signed in for up to 12 hours. Accounts are made by an admin.</p>
    </Page>
  );
}

/** The same rules as problem() in accounts.py. The server has the last word. */
export const rules = (username: string, current: string, next: string, again: string): [text: string, met: boolean][] => {
  const letters = [...next];
  return [
    ["At least 12 characters", letters.length >= 12],
    ["At least 6 different characters", new Set(letters).size >= 6],
    ["Does not contain your username", next !== "" && !next.toLowerCase().includes(username)],
    ["Different from your current password", next !== "" && next !== current],
    ["Typed the same both times", next !== "" && next === again],
  ];
};

export function Password({ user, onUser }: Props & { user: User }) {
  const [problem, setProblem] = useState("");
  const [done, setDone] = useState(false);
  const [typed, setTyped] = useState({ current: "", new: "", again: "" });
  const [show, setShow] = useState(false);
  const list = rules(user.username, typed.current, typed.new, typed.again);
  const left = list.filter(([, met]) => !met);
  const [busy, setBusy] = useState(false);
  async function send(e: FormEvent<HTMLFormElement>) {
    e.preventDefault();
    if (busy) return;
    const form = e.currentTarget;
    const [current, next, again] = ["current", "new", "again"].map((n) => value(e, n));
    setDone(false);
    setTyped({ current, new: next, again }); // a password manager may fill the boxes without typing
    const wrong = rules(user.username, current, next, again).filter(([, met]) => !met);
    if (wrong.length) {
      setProblem(`Not saved. Still needed: ${wrong.map(([t]) => t.charAt(0).toLowerCase() + t.slice(1)).join("; ")}.`);
      (form.elements.namedItem(wrong.length === 1 && next !== again ? "again" : "new") as HTMLInputElement).focus();
      return;
    }
    setBusy(true);
    setProblem("");
    try {
      const r = await ask<{ user: User }>("/password", "POST", { current, new: next });
      form.reset();
      setTyped({ current: "", new: "", again: "" });
      setShow(false);
      setDone(true);
      onUser(r.user);
    } catch (x) {
      setProblem((x as Error).message);
    }
    setBusy(false);
  }
  return (
    <Page title={user.mustChange ? "Choose your own password" : "Change your password"}>
      {user.mustChange && <p>Your present password is temporary and an admin has seen it. Choose your own to continue.</p>}
      <p>A few unrelated words work well. You do not need numbers, symbols or capitals.</p>
      <form className="stack" onSubmit={send} onInput={(e) => {
        const { name, value } = e.target as HTMLInputElement;
        if (name in typed) { setTyped((t) => ({ ...t, [name]: value })); setProblem(""); setDone(false); }
      }}>
        <input name="username" autoComplete="username" defaultValue={user.username} hidden readOnly />
        <label>Current password<input name="current" type={show ? "text" : "password"} autoCapitalize="none" spellCheck={false} autoComplete="current-password" maxLength={128} required /></label>
        <label>New password<input name="new" type={show ? "text" : "password"} autoCapitalize="none" spellCheck={false} aria-describedby="rules" autoComplete="new-password" maxLength={128} required /></label>
        <div className="rules" id="rules">
          <p><b>Your new password needs:</b></p>
          <ul>{list.map(([text, met]) => <li key={text} className={met ? "met" : ""}><i aria-hidden="true">{met ? "✓" : ""}</i>{text}<span className="sr">{met ? ", done" : ", not yet"}</span></li>)}</ul>
        </div>
        <label>New password again<input name="again" type={show ? "text" : "password"} autoCapitalize="none" spellCheck={false} autoComplete="new-password" maxLength={128} required /></label>
        <label className="check"><input type="checkbox" checked={show} onChange={(e) => setShow(e.target.checked)} />Show passwords</label>
        <div role="status" className="sr">{typed.new && !left.length ? "Your new password meets every rule." : ""}</div>
        <Problem text={problem} />
        <button className="main" aria-disabled={busy}>Save password</button>
      </form>
      <p role="status">{done && "Password saved. Any other device has been signed out."}</p>
    </Page>
  );
}
