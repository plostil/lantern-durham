import { execFileSync } from "node:child_process";
import AxeBuilder from "@axe-core/playwright";
import { expect, test, type Browser, type Page } from "@playwright/test";

// These sign in for real, so they run only against the server.
const python = process.env.LANTERN_PYTHON ?? (process.platform === "win32" ? "..\\.venv\\Scripts\\python.exe" : "../.venv/bin/python");
const OWN = "seven quiet river stones";
const name = (kind: string) => `${kind}-${Math.random().toString(36).slice(2, 9)}`;
const newAdmin = (username: string) =>
  /password: (\S+)/.exec(execFileSync(python, ["-m", "lantern", "admin", username], { encoding: "utf8" }))![1];

async function signIn(page: Page, username: string, password: string) {
  await page.goto("/#sign-in");
  await page.getByLabel("Username").fill(username);
  await page.getByLabel("Password").fill(password);
  await page.getByRole("main").getByRole("button", { name: "Sign in" }).click();
}

async function firstSignIn(page: Page, username: string, password: string) {
  await signIn(page, username, password);
  await expect(page.getByRole("heading", { name: "Choose your own password" })).toBeFocused();
  await page.getByLabel("Current password").fill(password);
  await page.getByLabel("New password", { exact: true }).fill(OWN);
  await page.getByLabel("New password again").fill(OWN);
  await page.getByRole("button", { name: "Save password" }).click();
  await expect(page.getByRole("status").filter({ hasText: "Password saved" })).toBeVisible();
}

async function admin(browser: Browser, options = {}) {
  const page = await (await browser.newContext(options)).newPage(), username = name("boss");
  await firstSignIn(page, username, newAdmin(username));
  return { page, username };
}

async function officer(browser: Browser, boss: Page, options = {}) {
  const username = name("officer");
  await boss.goto("/#accounts");
  await boss.getByLabel("Username").fill(username);
  await boss.getByRole("button", { name: "Make account" }).click();
  const password = (await boss.locator(".secret").textContent())!;
  const page = await (await browser.newContext(options)).newPage();
  await firstSignIn(page, username, password);
  await page.getByRole("link", { name: "Shared log" }).click();
  return { page, username };
}

async function add(page: Page, type: string, square: string) {
  await page.getByLabel("Incident type").selectOption(type);
  await page.getByLabel(/^Square/).fill(square);
  await page.getByRole("button", { name: "Add entry" }).click();
  await expect(page.getByText("Entry added.")).toBeVisible();
}

test("two people, one on a phone, see the same invented entry within 15 seconds", async ({ browser }) => {
  const boss = await admin(browser);
  const desk = await officer(browser, boss.page);
  const phone = await officer(browser, boss.page, { viewport: { width: 375, height: 740 }, isMobile: true, hasTouch: true });
  await add(desk.page, "Bicycle theft", "m17");
  const seen = phone.page.getByRole("listitem").filter({ hasText: `Added by ${desk.username}` });
  await expect(seen).toContainText("Bicycle theft", { timeout: 16_000 });
  await expect(seen).toContainText("Near the Cathedral, M17");
  await expect(seen.getByRole("button")).toHaveCount(0); // not theirs to change

  await boss.page.getByRole("link", { name: "Change record" }).click();
  await expect(boss.page.getByRole("row").filter({ hasText: desk.username }).first()).toContainText(/added entry \d+/);
});

test("an entry can be changed and removed, and a clash is explained", async ({ browser }) => {
  const boss = await admin(browser);
  const { page, username } = await officer(browser, boss.page);
  await add(page, "Robbery", "L16");
  const mine = page.getByRole("listitem").filter({ hasText: "Added by you" });

  // The same person changes it on a second device while this one is still editing.
  const second = await (await browser.newContext()).newPage();
  await signIn(second, username, OWN);
  await mine.getByRole("button", { name: /^Change/ }).click();
  await second.getByRole("button", { name: /^Change Robbery/ }).click();
  await second.getByLabel("Incident type").selectOption("Shoplifting");
  await second.getByRole("button", { name: "Save change" }).click();
  await expect(second.getByText("Entry changed.")).toBeVisible();

  await page.getByLabel("Incident type").selectOption("Burglary");
  await page.getByRole("button", { name: "Save change" }).click();
  await expect(page.getByRole("alert").filter({ hasText: "was changed first" })).toContainText("was changed first. It now says: Shoplifting");
  await expect(page.getByLabel("Incident type")).toHaveValue("Shoplifting");
  await page.getByLabel("Incident type").selectOption("Burglary");
  await page.getByRole("button", { name: "Save change" }).click();
  await expect(mine).toContainText("Burglary");

  await mine.getByRole("button", { name: /^Remove/ }).click();
  await mine.getByRole("button", { name: /^Yes, remove/ }).click();
  await expect(page.getByText("Entry removed.")).toBeVisible();
  await expect(mine).toHaveCount(0);
});

test("an entry can start from a square on the map, and never changes the map's figures", async ({ browser }) => {
  const boss = await admin(browser);
  const { page } = await officer(browser, boss.page);
  await page.getByRole("link", { name: "Map", exact: true }).click();
  const total = page.locator(".pair");
  await expect(total).toBeVisible();
  const before = await total.innerText();
  const figures = await (await page.request.get("/api/release")).text();
  await page.getByRole("button", { name: "Add a test entry here" }).click();
  await expect(page.getByLabel(/^Square/)).toHaveValue("L16");
  await add(page, "Burglary", "L16");
  await page.getByRole("link", { name: "Map", exact: true }).click();
  expect(await total.innerText()).toBe(before);
  expect(await (await page.request.get("/api/release")).text()).toBe(figures);

  // What was typed is still there after a look at the map, and the map fills in only the square.
  await page.getByRole("link", { name: "Shared log" }).click();
  await expect(page.getByRole("heading", { name: "Shared log" })).toBeVisible(); // the map has a crime type box too
  await page.getByLabel("Incident type").selectOption("Robbery");
  await page.getByLabel("Date").fill("2026-03-04");
  await page.getByRole("link", { name: "Map", exact: true }).click();
  await page.getByRole("button", { name: "Add a test entry here" }).click();
  await expect(page.getByLabel("Incident type")).toHaveValue("Robbery");
  await expect(page.getByLabel("Date")).toHaveValue("2026-03-04");
});

test("visitors see no log, and an admin can end someone's access", async ({ browser, page }) => {
  await page.goto("/#log");
  await expect(page.getByRole("heading", { name: "Sign in" })).toBeVisible();
  await expect(page.getByRole("link", { name: "Shared log" })).toHaveCount(0);
  await signIn(page, "nobody-here", "not the password");
  await expect(page.getByRole("alert")).toContainText("do not match an active account");

  const boss = await admin(browser);
  const { page: theirs, username } = await officer(browser, boss.page);
  await expect(theirs.getByRole("link", { name: "Accounts" })).toHaveCount(0);
  await theirs.goto("/#accounts");
  await expect(theirs.getByRole("heading", { name: "Shared log" })).toBeVisible();
  await boss.page.getByRole("button", { name: `Disable ${username}` }).click();
  await expect(boss.page.getByText(`${username} is now disabled and signed out.`)).toBeVisible();
  await expect(theirs.getByText("You have been signed out.")).toBeVisible({ timeout: 16_000 });
  await boss.page.getByRole("button", { name: "Sign out" }).click();
  await expect(boss.page.getByText("You have signed out.")).toBeVisible();
  await expect(boss.page.getByRole("link", { name: "Accounts" })).toHaveCount(0);
});

test("removing is hard to do by accident, and never removes a version you have not seen", async ({ browser }) => {
  const boss = await admin(browser, { viewport: { width: 360, height: 740 } }); // where a double tap lands on "Yes, remove"
  const { page, username } = await officer(browser, boss.page);
  await add(page, "Robbery", "L16");
  const admins = boss.page, row = admins.getByRole("listitem").filter({ hasText: `Added by ${username}` });
  await admins.getByRole("link", { name: "Shared log" }).click();

  await row.getByRole("button", { name: /^Remove/ }).dblclick();
  await expect(row.getByRole("button", { name: /^Yes, remove/ })).toBeEnabled();
  await expect(row).toHaveCount(1);
  await row.getByRole("button", { name: /^Keep/ }).click();
  await expect(row.getByRole("button", { name: /^Remove/ })).toBeFocused();

  await row.getByRole("button", { name: /^Remove/ }).click();
  await expect(row.getByRole("button", { name: /^Keep/ })).toBeFocused();
  await page.getByRole("button", { name: /^Change Robbery/ }).click();
  await expect(page.getByLabel("Incident type")).toBeFocused();
  await page.getByLabel("Incident type").selectOption("Shoplifting");
  await page.getByRole("button", { name: "Save change" }).click();
  await expect(admins.getByRole("alert").filter({ hasText: "changed before you removed it. It now says: Shoplifting" })).toBeVisible({ timeout: 16_000 });
  await expect(row).toContainText("Shoplifting");
  await expect(row.getByRole("button", { name: /^Yes, remove/ })).toHaveCount(0);

  // A refused removal leaves alone what is being typed for another entry.
  await admins.getByLabel("Incident type").selectOption("Drugs");
  await row.getByRole("button", { name: /^Remove/ }).click();
  await admins.route("**/api/log/*", (r) => r.fulfill({ status: 404, json: { detail: "This entry has already been removed." } }));
  await row.getByRole("button", { name: /^Yes, remove/ }).click();
  await expect(admins.getByRole("alert").filter({ hasText: "already been removed" })).toBeVisible();
  await expect(admins.getByLabel("Incident type")).toHaveValue("Drugs");
});

test("a lost reply neither doubles an entry nor claims a saved change failed", async ({ browser }) => {
  const boss = await admin(browser);
  const { page } = await officer(browser, boss.page);
  const mine = page.getByRole("listitem").filter({ hasText: "Added by you" });
  const loseOne = async (method: string) => {
    let lost = false;
    await page.route(/\/api\/log(\/\d+)?$/, async (r) => {
      if (lost || r.request().method() !== method) return r.fallback();
      lost = true;
      await r.fetch(); // the server saves it, then the reply goes missing or a host answers in its place
      await (method === "POST" ? r.fulfill({ status: 504, body: "<h1>Gateway timeout</h1>" }) : r.abort());
    });
  };
  await loseOne("POST");
  await page.getByLabel("Incident type").selectOption("Robbery");
  await page.getByLabel(/^Square/).fill("L16");
  await page.getByRole("button", { name: "Add entry" }).click();
  await expect(page.getByRole("alert").filter({ hasText: "may or may not have been saved" })).toBeVisible();
  await page.getByRole("button", { name: "Add entry" }).click();
  await expect(page.getByText("Entry added.")).toBeVisible();
  await expect(mine).toHaveCount(1);

  await loseOne("PUT");
  await mine.getByRole("button", { name: /^Change/ }).click();
  await page.getByLabel("Incident type").selectOption("Burglary");
  await page.getByRole("button", { name: "Save change" }).click();
  await expect(page.getByRole("alert").filter({ hasText: "may or may not have been saved" })).toBeVisible();
  await page.getByRole("button", { name: "Save change" }).click();
  await expect(page.getByText("Entry changed.")).toBeVisible();
  await expect(mine).toContainText("Burglary");
});

test("a slow save never doubles an entry or wipes what is typed next", async ({ browser }) => {
  const boss = await admin(browser);
  const { page } = await officer(browser, boss.page);
  await add(page, "Robbery", "L16");
  const mine = page.getByRole("listitem").filter({ hasText: "Added by you" });
  const kind = page.getByLabel("Incident type");
  let release = () => {};
  await page.route(/\/api\/log$/, async (r) => {
    if (r.request().method() !== "POST") return r.fallback();
    const reply = await r.fetch();
    await new Promise<void>((go) => { release = go; });
    await r.fulfill({ response: reply });
  });
  const begin = async () => {
    const sent = page.waitForRequest((q) => q.method() === "POST");
    await page.getByLabel(/^Square/).fill("M17");
    await kind.selectOption("Drugs");
    await page.getByRole("button", { name: "Add entry" }).click();
    await sent;
    await page.waitForTimeout(500);
  };
  // Start changing another entry before the reply comes.
  await begin();
  await mine.filter({ hasText: "Robbery" }).getByRole("button", { name: /^Change/ }).click();
  await kind.selectOption("Shoplifting");
  release();
  await expect(page.getByText("Entry added.")).toBeVisible();
  await expect(kind).toHaveValue("Shoplifting");
  await page.getByRole("button", { name: "Cancel" }).click();

  // Look at the map before the reply comes. The saved entry is not offered again.
  await begin();
  await page.getByRole("link", { name: "Map", exact: true }).click();
  await page.getByRole("link", { name: "Shared log" }).click();
  await expect(kind).toHaveValue("Drugs");
  release();
  await expect(kind).toHaveValue("");
  await expect(mine).toHaveCount(3);

  // A slow removal leaves the reader where they are typing.
  await page.route("**/api/log/*", async (r) => { await page.waitForTimeout(1500); await r.fallback(); });
  await mine.first().getByRole("button", { name: /^Remove/ }).click();
  await mine.first().getByRole("button", { name: /^Yes, remove/ }).click();
  await page.getByLabel(/^Square/).pressSequentially("AB");
  await expect(page.getByText("Entry removed.")).toBeVisible();
  await page.keyboard.type("29");
  await expect(page.getByLabel(/^Square/)).toHaveValue("AB29");
});

test("a half-typed entry comes back for the same person and nobody else", async ({ browser }) => {
  const boss = await admin(browser);
  const { page, username } = await officer(browser, boss.page);
  await page.getByRole("link", { name: "Map", exact: true }).click();
  await page.getByRole("button", { name: "Add a test entry here" }).click();
  const square = page.getByLabel(/^Square/);
  await expect(square).toHaveValue("L16");
  await square.fill("AB29");
  const expire = async () => {
    await page.context().clearCookies();
    await page.evaluate(() => dispatchEvent(new Event("focus")));
    await expect(page.getByText("You have been signed out.")).toBeVisible();
  };
  const back = async (who: string) => {
    await page.getByLabel("Username").fill(who);
    await page.getByLabel("Password").fill(OWN);
    await page.getByRole("main").getByRole("button", { name: "Sign in" }).click();
  };
  await expire();
  await back(username);
  await expect(square).toHaveValue("AB29");
  await expire();
  await back(boss.username);
  await expect(square).toHaveValue("");
});

test("a tab left open follows whoever is signed in, and says when it cannot tell", async ({ browser }) => {
  const boss = await admin(browser);
  const { username } = await officer(browser, boss.page);
  const other = await boss.page.context().newPage();
  await other.goto("/");
  await other.getByRole("button", { name: "Sign out" }).click();
  await expect(other.getByText("You have signed out.")).toBeVisible();
  await signIn(other, username, OWN);
  await expect(boss.page.getByText(`${username}, Officer (demo)`)).toBeVisible({ timeout: 16_000 });
  await expect(boss.page.getByRole("heading", { name: "Accounts" })).toHaveCount(0);

  let down = true;
  await other.route("**/api/me", (r) => (down ? r.fulfill({ status: 503, json: { detail: "Down" } }) : r.fallback()));
  await other.reload();
  await expect(other.getByText("could not check whether you are signed in")).toBeVisible();
  await expect(other.getByRole("link", { name: "Sign in" })).toHaveCount(0);
  down = false;
  await expect(other.getByRole("button", { name: "Sign out" })).toBeVisible({ timeout: 16_000 });
});

test("the form keeps its place and its typing through refreshes and slow saves", async ({ browser }) => {
  const boss = await admin(browser);
  const { page } = await officer(browser, boss.page);
  const kind = page.getByLabel("Incident type"), square = page.getByLabel(/^Square/);
  await add(page, "Robbery", "L16");
  await expect(kind).toBeFocused();
  const refreshed = page.waitForResponse((r) => r.url().endsWith("/api/log"));
  await page.evaluate(() => dispatchEvent(new Event("focus")));
  await refreshed;
  await page.waitForTimeout(300);
  await expect(kind).toBeFocused();

  // Typing on while a change is being saved is not a clash with yourself.
  const mine = page.getByRole("listitem").filter({ hasText: "Added by you" });
  await page.route("**/api/log/*", async (r) => { const reply = await r.fetch(); await page.waitForTimeout(1200); await r.fulfill({ response: reply }); }, { times: 1 });
  await mine.getByRole("button", { name: /^Change/ }).click();
  await kind.selectOption("Drugs");
  await page.getByRole("button", { name: "Save change" }).click();
  await square.fill("AB28");
  await expect(page.getByText("Entry changed.")).toBeVisible();
  await expect(square).toHaveValue("AB28");
  await page.getByRole("button", { name: "Save change" }).click();
  await expect(mine).toContainText("AB28");

  // Nor is typing on after a reply was lost.
  await page.route("**/api/log/*", async (r) => { await r.fetch(); await r.fulfill({ status: 502, body: "" }); }, { times: 1 });
  await mine.getByRole("button", { name: /^Change/ }).click();
  await kind.selectOption("Burglary");
  await page.getByRole("button", { name: "Save change" }).click();
  await expect(page.getByRole("alert").filter({ hasText: "may or may not have been saved" })).toBeVisible();
  await square.fill("AB29");
  await page.getByRole("button", { name: "Save change" }).click();
  await expect(page.getByRole("alert").filter({ hasText: "had been saved after all" })).toBeVisible();
  await expect(square).toHaveValue("AB29");
  await page.getByRole("button", { name: "Save change" }).click();
  await expect(mine).toContainText("AB29");
  await expect(mine).toContainText("Burglary");
});

test("the change record can be read to its end by keyboard", async ({ browser }) => {
  const { page } = await admin(browser);
  const row = (id: number) => ({ id, at: "2026-11-02T09:00:00+00:00", actor: "made-up", action: "added", subject: "entry", subjectId: id, before: null, after: null });
  await page.route("**/api/admin/changes*", (r) => {
    const older = r.request().url().includes("before");
    return r.fulfill({ json: { changes: older ? [row(2), row(1)] : [row(4), row(3)], more: !older } });
  });
  await page.getByRole("link", { name: "Change record" }).click();
  await page.getByRole("button", { name: "Show older changes" }).press("Enter");
  await expect(page.getByRole("row")).toHaveCount(5);
  await expect(page.locator("#record-2")).toBeFocused();
});

test("anyone can read the privacy page, on a phone and without faults", async ({ browser }) => {
  const context = await browser.newContext({ viewport: { width: 360, height: 740 } }), page = await context.newPage();
  await page.goto("/");
  await page.getByRole("link", { name: "Privacy" }).click();
  await expect(page.getByRole("heading", { name: "Privacy", exact: true })).toBeFocused();
  expect(await page.evaluate(() => document.documentElement.scrollWidth - innerWidth)).toBeLessThanOrEqual(0);
  expect((await new AxeBuilder({ page }).analyze()).violations).toEqual([]);
  expect(await context.cookies()).toEqual([]); // as the page says
});

test("a slow log says it may be out of date", async ({ browser }) => {
  const boss = await admin(browser);
  const { page } = await officer(browser, boss.page);
  await expect(page.getByText("checks for changes every 15 seconds")).toBeVisible();
  await page.route("**/api/log", () => {}); // never answers
  await expect(page.getByRole("alert").filter({ hasText: "may be out of date" })).toBeVisible({ timeout: 28_000 });
});

for (const [label, options] of [["phone", { viewport: { width: 360, height: 740 } }], ["dark", { viewport: { width: 1280, height: 900 }, colorScheme: "dark" }]] as const) {
  test(`${label}: every members' page has no accessibility faults, no sideways scroll and the right labels`, async ({ browser }) => {
    const page = await (await browser.newContext(options)).newPage();
    const check = async () => {
      expect(await page.evaluate(() => document.documentElement.scrollWidth - innerWidth)).toBeLessThanOrEqual(0);
      const found = await new AxeBuilder({ page }).analyze();
      expect(found.violations.map((v) => `${v.id}: ${v.nodes.map((n) => n.html.slice(0, 120)).join(" | ")}`)).toEqual([]);
    };
    await page.goto("/#sign-in");
    await expect(page.getByText("not a Durham Constabulary service. Do not")).toBeVisible();
    await check();
    const username = name("boss");
    await firstSignIn(page, username, newAdmin(username));
    await check();
    await page.getByRole("link", { name: "Shared log" }).click();
    await add(page, "Violence and sexual offences", "AB29");
    await expect(page.getByText("Invented test entries. Do not enter real incidents, names or personal details.")).toBeVisible();
    await page.getByRole("button", { name: /^Remove Violence/ }).first().click();
    await check();
    await page.getByRole("link", { name: "Accounts" }).click();
    await page.getByLabel("Username").fill(name("officer"));
    await page.getByRole("button", { name: "Make account" }).click();
    await expect(page.locator(".secret")).toBeVisible();
    await check();
    await page.getByRole("link", { name: "Change record" }).click();
    await expect(page.getByRole("row").nth(1)).toBeVisible();
    await check();
  });
}

test("the password rules tick off as they are met, and the server agrees", async ({ browser }) => {
  const username = name("rules"), first = newAdmin(username);
  const page = await (await browser.newContext({ viewport: { width: 390, height: 844 } })).newPage();
  await signIn(page, username, first);
  await expect(page.getByRole("heading", { name: "Choose your own password" })).toBeFocused();
  const met = page.locator(".rules li.met"), rule = (text: string) => page.locator(".rules li").filter({ hasText: text });
  const next = page.getByLabel("New password", { exact: true }), again = page.getByLabel("New password again");
  await expect(page.locator(".rules li")).toHaveCount(5);
  await expect(met).toHaveCount(0);

  await page.getByLabel("Current password").fill(first);
  await next.fill("eleven char");
  await expect(rule("At least 12 characters")).not.toHaveClass("met");
  await next.fill("twelve chars");
  await expect(rule("At least 12 characters")).toHaveClass("met");
  await next.fill("aaaaaaaaaaaaaaaa"); // long, but one character
  await expect(rule("At least 12 characters")).toHaveClass("met");
  await expect(rule("At least 6 different characters")).not.toHaveClass("met");
  await next.fill(`${username.toUpperCase()} quiet stones`);
  await expect(rule("Does not contain your username")).not.toHaveClass("met");
  await next.fill(first);
  await expect(rule("Different from your current password")).not.toHaveClass("met");
  await again.fill(OWN);
  await page.getByRole("button", { name: "Save password" }).click();
  await expect(page.getByRole("alert")).toHaveText("Not saved. Still needed: different from your current password; typed the same both times.");
  await expect(next).toBeFocused();

  // The server refuses the same things when the page is bypassed.
  for (const bad of ["eleven char", "aaaaaaaaaaaaaaaa", `${username.toUpperCase()} quiet stones`, first])
    expect(await page.evaluate(async ([current, bad]) => (await fetch("/api/password", { method: "POST",
      headers: { "Content-Type": "application/json" }, body: JSON.stringify({ current, new: bad }) })).status, [first, bad]), bad).toBe(400);

  await next.fill(OWN);
  await expect(met).toHaveCount(5);
  await expect(page.getByText("Your new password meets every rule.")).toBeAttached();
  await page.getByLabel("Show passwords").check();
  await expect(next).toHaveAttribute("type", "text");
  expect((await new AxeBuilder({ page }).analyze()).violations.map((v) => v.id)).toEqual([]);
  expect(await page.evaluate(() => document.documentElement.scrollWidth - innerWidth)).toBeLessThanOrEqual(0);
  if (process.env.SHOT) { await page.getByLabel("Show passwords").uncheck(); await next.fill("seven quiet river"); await page.locator("main").screenshot({ path: process.env.SHOT }); await next.fill(OWN); }
  await page.getByRole("button", { name: "Save password" }).click();
  await expect(page.getByRole("status").filter({ hasText: "Password saved" })).toBeVisible();
});
