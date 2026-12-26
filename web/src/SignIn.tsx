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

export function Password({ user, onUser }: Props & { user: User }) {
  const [problem, setProblem] = useState("");
  const [done, setDone] = useState(false);
  const [busy, setBusy] = useState(false);
  async function send(e: FormEvent<HTMLFormElement>) {
    e.preventDefault();
    if (busy) return;
    const form = e.currentTarget;
    const [current, next, again] = ["current", "new", "again"].map((n) => value(e, n));
    setDone(false);
    if (next !== again) return setProblem("The two new passwords are different.");
    setBusy(true);
    setProblem("");
    try {
      const r = await ask<{ user: User }>("/password", "POST", { current, new: next });
      form.reset();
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
      <p>Use at least 15 characters. A few unrelated words work well.</p>
      <form className="stack" onSubmit={send}>
        <input name="username" autoComplete="username" defaultValue={user.username} hidden readOnly />
        <label>Current password<input name="current" type="password" autoComplete="current-password" maxLength={128} required /></label>
        <label>New password<input name="new" type="password" autoComplete="new-password" minLength={15} maxLength={128} required /></label>
        <label>New password again<input name="again" type="password" autoComplete="new-password" minLength={15} maxLength={128} required /></label>
        <Problem text={problem} />
        <button className="main" aria-disabled={busy}>Save password</button>
      </form>
      <p role="status">{done && "Password saved. Any other device has been signed out."}</p>
    </Page>
  );
}
