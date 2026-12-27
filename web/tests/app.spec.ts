import { readFileSync } from "node:fs";
import AxeBuilder from "@axe-core/playwright";
import { expect, test as base, type Page } from "@playwright/test";
import type { Release } from "../src/data";
import { LEAST, levels } from "../src/levels";

const r: Release = JSON.parse(readFileSync("public/data/release.json", "utf8"));
const all = r.forecasts.all;
const top = all.averageRank.indexOf(1);
const one = (v: number) => (v === 0 ? "0" : v < 0.05 ? "under 0.1" : v.toFixed(1));

// Every test blocks and reports anything the page asks of another site, and any script error.
const test = base.extend<{ clean: void }>({
  clean: [async ({ page }, use) => {
    const bad: string[] = [];
    await page.route((u) => !["localhost", ""].includes(u.hostname), (route) => { bad.push(route.request().url()); return route.abort(); });
    page.on("pageerror", (e) => bad.push(e.message));
    page.on("console", (m) => { if (m.type() === "error") bad.push(m.text()); });
    await use();
    expect(bad.filter((b) => !b.includes("503"))).toEqual([]);
  }, { auto: true }],
});

async function open(page: Page) {
  await page.goto("/");
  await expect(page.locator(".map")).toHaveAttribute("data-state", "ready");
  await expect(page.locator(".map")).toHaveAttribute("data-streets", "loaded");
}
const panel = (page: Page) => page.getByRole("complementary");
const type = (page: Page, t: string) => page.getByLabel("Incident type").selectOption(t);

test("shows the average as recommended, with the model beside it", async ({ page }) => {
  await open(page);
  await expect(page.getByRole("heading", { name: "Forecast for November 2026" })).toBeVisible();
  await expect(page.locator(".best").first()).toHaveText(`${one(all.average[top])}12-month averageRanked 1 of 812Recommended`);
  await expect(page.locator(".pair > div").nth(1)).toHaveText(`${one(all.model[top])}Machine learning modelRanked ${all.modelRank[top]} of 812`);
});

test("every forecast type shows both figures", async ({ page }) => {
  await open(page);
  for (const t of r.types.filter((x) => x.forecast)) {
    await type(page, t.name);
    const f = r.forecasts[t.name];
    await expect(page.locator(".pair b")).toHaveText([one(f.average[top]), one(f.model[top])]);
    await expect(page.getByText(`${f.level.filter((l) => l === 2).length} squares marked for extra care`)).toBeVisible();
  }
});

test("the machine learning forecast can be put on the map, and the average stays recommended", async ({ page }) => {
  await open(page);
  expect(levels(all.averageRank, all.average)).toEqual(all.level); // the same rule as the pipeline
  const picks = levels(all.modelRank, all.model, LEAST).map((l) => l === 2);
  await page.getByRole("button", { name: "Machine learning" }).click();
  await expect(page.getByRole("group", { name: "Forecast by" }).getByRole("button", { name: "12-month average (recommended)" })).toHaveAttribute("aria-pressed", "false");
  await expect(page.getByText(`The model picked ${picks.filter(Boolean).length} squares for its highest 5%. The 12-month average also marks ${picks.filter((p, c) => p && all.level[c] === 2).length} of them`)).toBeVisible();
  await expect(page.getByText("did not win enough test months to beat the average")).toBeVisible();
  await expect(page.locator(".key")).toContainText("Model's highest 5%");
  await expect(page.locator(".key")).not.toContainText("Extra care");
  await expect(page.locator(".best").first()).toContainText("Recommended");
  await expect(page.getByRole("columnheader", { name: "Model rank" })).toHaveAttribute("aria-sort", "ascending");
  await expect(page.locator("tbody tr").first()).toContainText(r.squares[all.modelRank.indexOf(1)].ref);
  const only = picks.findIndex((p, c) => p && all.level[c] !== 2 && all.average[c] > 0);
  while (!(await page.getByRole("button", { name: new RegExp(`, ${r.squares[only].ref}$`) }).count())) await page.getByRole("button", { name: "Show 50 more" }).click();
  await page.getByRole("button", { name: new RegExp(`, ${r.squares[only].ref}$`) }).click();
  await expect(panel(page).getByText("in its highest 5%. The average does not.")).toBeVisible();
  const found = await new AxeBuilder({ page }).analyze();
  expect(found.violations.map((v) => v.id)).toEqual([]);
});

test("the model's map, key, note and table agree for every type", async ({ page }) => {
  await open(page);
  await page.getByRole("button", { name: "Machine learning" }).click();
  for (const t of r.types.filter((x) => x.forecast)) {
    await type(page, t.name);
    const f = r.forecasts[t.name], level = levels(f.modelRank, f.model, LEAST);
    expect(level.some((l, c) => l > 0 && f.model[c] < LEAST)).toBe(false);
    await expect(page.getByText(`The model picked ${level.filter((l) => l === 2).length} squares for its highest 5%`)).toBeVisible();
    await expect(page.getByText(`of ${f.model.filter((v) => v >= LEAST).length} squares.`)).toBeVisible();
    // The page must not say the model never won where the results say it did.
    const lead = r.tests.older.leads[t.name]?.result;
    await expect(page.getByText("did not win enough test months to beat the average")).toHaveCount(lead ? 0 : 1);
    await expect(page.getByText("On older months the model beat the 12-month average for this type")).toHaveCount(lead === "model" ? 1 : 0);
    await expect(page.getByText("older months did not confirm it")).toHaveCount(lead && lead !== "model" ? 1 : 0);
  }
});

test("explains what the model learned from", async ({ page }) => {
  await open(page);
  const part = page.getByRole("region", { name: "How the machine learning works" });
  const { examples, trees, inputs } = r.tests.learning;
  await expect(part).toContainText(`${examples.toLocaleString("en-GB")} examples`);
  await expect(part).toContainText(`builds ${trees} small decision trees`);
  await expect(part.locator(".bar-row").first()).toHaveText(`Incidents here in the last 12 months${(inputs[0].drop * 100).toFixed(1)}`);
});

test("no forecast is shown for drugs, weapons or sparse types", async ({ page }) => {
  await open(page);
  for (const t of r.types.filter((x) => !x.forecast)) {
    await type(page, t.name);
    await expect(page.getByRole("button", { name: "Forecast", exact: true })).toBeDisabled();
    await expect(page.locator(".pair")).toHaveCount(0);
    await expect(page.locator(".note").getByText(t.policeLed ? /partly reflect where police search/ : /Too few incidents to forecast/)).toBeVisible();
    await expect(page.getByRole("columnheader", { name: /average/i })).toHaveCount(0);
  }
});

test("filters recorded counts by type and month", async ({ page }) => {
  await open(page);
  await page.getByRole("button", { name: "Recorded" }).click();
  await type(page, "Shoplifting");
  const m = r.months.length - 3;
  await page.getByRole("combobox", { name: "Month" }).selectOption(r.months[m]);
  const rows = r.counts.Shoplifting.filter(([, i]) => i === m).sort((a, b) => b[2] - a[2]);
  await expect(page.getByText(`${rows.reduce((a, x) => a + x[2], 0)} incidents on the map`)).toBeVisible();
  await expect(page.locator("tbody tr").first().locator("td").first()).toHaveText(String(rows[0][2]));
});

test("a square can be chosen from the map, the place list and the table", async ({ page }) => {
  await open(page);
  const title = panel(page).getByRole("heading", { level: 3 });
  const list = page.getByRole("combobox", { name: "Find a place" });
  await list.focus();
  await page.keyboard.press("ArrowDown"); // browsing the list must not move the reader
  await expect(list).toBeFocused();
  await list.selectOption({ label: "Belmont" });
  await page.getByRole("button", { name: "Go", exact: true }).click();
  await expect(title).toContainText("Belmont");
  await expect(title).toBeFocused();
  const before = await title.textContent();
  await page.waitForTimeout(1200); // the map is moving to the place
  const box = (await page.locator(".map canvas").boundingBox())!;
  await page.mouse.click(box.x + box.width * 0.2, box.y + box.height * 0.3);
  await expect(title).not.toHaveText(before!);
  await page.locator("tbody th button").nth(4).click();
  await expect(title).toBeFocused();
  await expect(page.locator("tbody tr").nth(4)).toHaveClass("on");
});

test("says when a square is mostly one site", async ({ page }) => {
  await open(page);
  const c = r.squares.findIndex((s, i) => s.site && all.level[i] === 2);
  const button = page.getByRole("button", { name: new RegExp(`, ${r.squares[c].ref}$`) });
  await page.getByRole("button", { name: "Show 50 more" }).click();
  await button.click();
  await expect(panel(page).getByText(`map point for ${r.squares[c].site![0]}`)).toBeVisible();
  await expect(panel(page).getByText("Prevention:")).toHaveCount(0);
});

test("works from the keyboard alone", async ({ page }) => {
  await open(page);
  await page.keyboard.press("Tab");
  await expect(page.getByRole("link", { name: /Skip to/ })).toBeFocused();
  await page.keyboard.press("Enter");
  await page.keyboard.press("Tab");
  await expect(page.getByRole("button", { name: "Forecast", exact: true })).toBeFocused();
  await page.keyboard.press("Tab");
  await page.keyboard.press("Enter");
  await expect(page.getByRole("heading", { level: 2, name: /^Recorded incidents/ })).toBeVisible();
  const row = page.locator("tbody th button").nth(2);
  await row.focus();
  await page.keyboard.press("Enter");
  await expect(panel(page).getByRole("heading", { level: 3 })).toBeFocused();
});

test("the table sorts and can list every square", async ({ page }) => {
  await open(page);
  await page.getByRole("button", { name: "Model", exact: true }).click();
  await expect(page.getByRole("columnheader", { name: "Model", exact: true })).toHaveAttribute("aria-sort", "descending");
  await expect(page.locator("tbody tr").first().locator("td").nth(3)).toHaveText(one(Math.max(...all.model)));
  await page.getByLabel(/Include squares/).check();
  await expect(page.getByText("Showing 20 of 812 squares.")).toBeVisible();
});

for (const [name, width, scheme] of [["desktop", 1280, "light"], ["dark", 1280, "dark"], ["phone", 360, "light"]] as const) {
  test(`${name}: no accessibility faults and no sideways scroll`, async ({ page }) => {
    await page.setViewportSize({ width, height: 800 });
    await page.emulateMedia({ colorScheme: scheme });
    await open(page);
    const check = async () => {
      expect(await page.evaluate(() => document.documentElement.scrollWidth - innerWidth)).toBeLessThanOrEqual(0);
      const found = await new AxeBuilder({ page }).analyze();
      expect(found.violations.map((v) => `${v.id}: ${v.nodes.map((n) => n.html.slice(0, 120)).join(" | ")}`)).toEqual([]);
    };
    await check();
    await type(page, "Robbery");
    await check();
  });
}

test("a colour theme change keeps the page, the square and the map position", async ({ page }) => {
  await page.emulateMedia({ colorScheme: "light", reducedMotion: "reduce" });
  await open(page);
  await page.getByRole("combobox", { name: "Find a place" }).selectOption({ label: "Belmont" });
  await page.getByRole("button", { name: "Go", exact: true }).click();
  const title = panel(page).getByRole("heading", { level: 3 });
  const chosen = await title.textContent();
  for (const colorScheme of ["dark", "light"] as const) {
    await page.emulateMedia({ colorScheme });
    await page.waitForTimeout(300);
    await expect(page.locator(".map")).toHaveAttribute("data-state", "ready");
    await expect(title).toHaveText(chosen!);
    // The map is still centred on Belmont, so its middle is still the chosen square.
    const box = (await page.locator(".map canvas").boundingBox())!;
    await page.mouse.click(box.x + box.width / 2, box.y + box.height / 2);
    await expect(title).toHaveText(chosen!);
  }
});

test("showing the last rows keeps the keyboard in the table", async ({ page }) => {
  await open(page);
  const more = page.getByRole("button", { name: "Show 50 more" });
  while (await more.count()) { await more.focus(); await page.keyboard.press("Enter"); }
  await expect(page.locator("tbody th button:focus")).toHaveCount(1);
});

test("names every crime type where the model won on older data", async ({ page }) => {
  await open(page);
  await expect(page.getByText(/burglary \(by 3.4 percentage points\) and other theft \(by 0.8 percentage points\)/)).toBeVisible();
});

test("the figures still work without the street map", async ({ page }) => {
  await page.route("**/data/streets.json", (route) => route.fulfill({ status: 503 }));
  await page.goto("/");
  await expect(page.getByText("Street map not loaded")).toBeVisible();
  await expect(page.locator(".map")).toHaveAttribute("data-state", "ready");
});

test("the table still works when the map cannot start", async ({ page }) => {
  await page.addInitScript(() => { HTMLCanvasElement.prototype.getContext = () => null; });
  await page.goto("/");
  await expect(page.getByText(/The map can't be drawn/)).toBeVisible();
  await expect(page.locator("tbody tr")).toHaveCount(20);
});

test("uses the agreed wording", async ({ page }) => {
  await open(page);
  const text = (await page.locator("body").innerText()).toLowerCase();
  for (const word of ["dangerous", "avoid", "hotspot", "next month"]) expect(text).not.toContain(word);
  for (const words of ["not a durham constabulary service", "not risk per person", "openstreetmap contributors"]) expect(text).toContain(words);
});

test("reads its figures from the right place and says so", async ({ page }, info) => {
  const asked: string[] = [];
  page.on("request", (q) => asked.push(new URL(q.url()).pathname));
  await open(page);
  const [wanted, other, words] = info.project.name === "live"
    ? ["/api/release", "/data/release.json", "The project database"]
    : ["/data/release.json", "/api/release", "A file saved with this page"];
  expect(asked).toContain(wanted);
  expect(asked).not.toContain(other);
  await expect(page.locator(".version")).toContainText(words);
  await expect(page.locator(".version")).toContainText(r.version.data.slice(0, 8));
});

test("says so when the figures cannot be loaded", async ({ page }) => {
  await page.route(/release/, (route) => route.fulfill({ status: 503 }));
  await page.goto("/");
  await expect(page.getByRole("alert")).toContainText("could not be loaded");
});
