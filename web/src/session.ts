export type User = { username: string; role: "officer" | "admin"; mustChange: boolean };
export type Entry = { id: number; crimeType: string; date: string; square: number; addedBy: string; version: number; mine: boolean };
export type Account = { id: number; username: string; role: User["role"]; disabled: boolean; mustChange: boolean };
type Detail = { crimeType?: string; date?: string; square?: string; username?: string; role?: string } | null;
export type Change = { id: number; at: string; actor: string; action: string; subject: "entry" | "account"; subjectId: number; before: Detail; after: Detail };

/** A refusal from the server, with a message that can be shown as it is. */
export class Refused extends Error {
  constructor(public status: number, message: string, public entry?: Entry) { super(message); }
}

let shown: string | null = null;
/** Remember whose name the page is showing. The server refuses a request made in anyone else's session. */
export const showing = (username: string | null) => { shown = username; };

/** Nothing came back. A change may have been saved all the same. */
export class NoReply extends Error {}

export async function ask<T>(path: string, method = "GET", body?: unknown): Promise<T> {
  const lost = () => new NoReply(method === "GET" || path === "/login" ? "The site could not be reached. Check your connection."
    : "No reply came back, so this may or may not have been saved. Check your connection and look before you try again.");
  let r: Response;
  try {
    r = await fetch(`/api${path}`, { method, signal: AbortSignal.timeout(10_000),
      headers: { ...(body ? { "Content-Type": "application/json" } : {}), ...(shown && path !== "/me" && path !== "/login" ? { "Lantern-User": shown } : {}) },
      body: body ? JSON.stringify(body) : undefined });
  } catch {
    throw lost();
  }
  const reply = await r.json().catch(() => null);
  if (r.ok && reply === null) throw lost(); // not from this server, such as a host's holding page
  if (r.status >= 500 && method !== "GET" && path !== "/login") throw lost(); // it may have failed after saving
  if (r.ok) return reply;
  const d = reply?.detail;
  throw new Refused(r.status, typeof d === "string" ? d : d?.message ?? "Something went wrong. Try again.", d?.entry);
}

export const roleName = (role: User["role"]) => (role === "admin" ? "Admin" : "Officer (demo)");
export const day = (iso: string) => new Date(`${iso}T12:00:00`).toLocaleDateString("en-GB", { day: "numeric", month: "short", year: "numeric" });
export const today = () => new Intl.DateTimeFormat("en-CA", { timeZone: "Europe/London", year: "numeric", month: "2-digit", day: "2-digit" }).format(new Date());
