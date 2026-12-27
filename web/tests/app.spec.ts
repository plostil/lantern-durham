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
const go = (page: Page, tab: string) => page.getByRole("navigation").getByRole("link", { name: tab, exact: true }).click();
const panel = (page: Page) => page.getByRole("complementary");
const type = async (page: Page, t: string) => {
  const folded = page.getByRole("button", { name: "Filters", exact: true }); // only on a phone
  if (await folded.isVisible()) await folded.click();
  await page.getByLabel("Incident type").selectOption(t);
};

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
  await expect(page.getByLabel("Forecast by").locator("option:checked")).toHaveText("12-month average (recommended)");
  const picks = levels(all.modelRank, all.model, LEAST).map((l) => l === 2);
  await page.getByLabel("Forecast by").selectOption("Machine learning model");
  await expect(page.getByText(`The model picked ${picks.filter(Boolean).length} squares for its highest 5%. The 12-month average also marks ${picks.filter((p, c) => p && all.level[c] === 2).length} of them`)).toBeVisible();
  await expect(page.getByText("for extra care. The model did not win enough test months to beat the average")).toBeVisible();
  await expect(page.locator(".key")).toContainText("Model's highest 5%");
  await expect(page.locator(".key")).not.toContainText("Extra care");
  await expect(page.locator(".best").first()).toContainText("Recommended");
  await go(page, "Table");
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
  await page.getByLabel("Forecast by").selectOption("Machine learning model");
  for (const t of r.types.filter((x) => x.forecast)) {
    await type(page, t.name);
    const f = r.forecasts[t.name], level = levels(f.modelRank, f.model, LEAST);
    expect(level.some((l, c) => l > 0 && f.model[c] < LEAST)).toBe(false);
    await expect(page.getByText(`The model picked ${level.filter((l) => l === 2).length} squares for its highest 5%`)).toBeVisible();
    await go(page, "Table");
    await expect(page.getByText(`of ${f.model.filter((v) => v >= LEAST).length} squares.`)).toBeVisible();
    await go(page, "Map");
    // The page must not say the model never won where the results say it did.
    const lead = r.tests.older.leads[t.name]?.result;
    await expect(page.getByText("did not win enough test months to beat the average")).toHaveCount(lead ? 0 : 1);
    await expect(page.getByText("On older months the model beat the 12-month average for this type")).toHaveCount(lead === "model" ? 1 : 0);
    await expect(page.getByText("older months did not confirm it")).toHaveCount(lead && lead !== "model" ? 1 : 0);
  }
});

test("explains what the model learned from", async ({ page }) => {
  await open(page);
  await go(page, "Machine learning");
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
    await go(page, "Table"); // the chosen type is kept
    await expect(page.getByRole("columnheader", { name: "Incidents" })).toBeVisible();
    await expect(page.getByRole("columnheader", { name: /average/i })).toHaveCount(0);
    await go(page, "Map");
  }
});

test("filters recorded counts by type and month", async ({ page }) => {
  await open(page);
  await page.getByRole("button", { name: "Recorded" }).click();
  await type(page, "Shoplifting");
  const m = r.months.length - 3;
  await page.getByRole("combobox", { name: "Month" }).selectOption(r.months[m]);
  const rows = r.counts.Shoplifting.filter(([, i]) => i === m).sort((a, b) => b[2] - a[2]);
  await expect(page.getByText(`${rows.reduce((a, x) => a + x[2], 0)} incidents in the squares`)).toBeVisible();
  await go(page, "Table");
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
  await go(page, "Table");
  const fifth = page.locator("tbody th button").nth(4);
  const name = (await fifth.textContent())!.replace(", ", ", square ");
  await fifth.click();
  await expect(title).toBeFocused(); // now on the map
  await expect(title).toHaveText(name);
  await page.waitForTimeout(1500); // the map moves to the square, so its middle is the square
  const at = (await page.locator(".map canvas").boundingBox())!;
  await page.mouse.click(at.x + at.width / 2, at.y + at.height / 2);
  await expect(title).toHaveText(name);
  await go(page, "Table");
  await expect(page.locator("tbody tr").nth(4)).toHaveClass("on");
});

test("says when a square is mostly one site", async ({ page }) => {
  await open(page);
  const c = r.squares.findIndex((s, i) => s.site && all.level[i] === 2);
  await go(page, "Table");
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
  await page.getByRole("link", { name: "Table", exact: true }).focus();
  await page.keyboard.press("Enter");
  const row = page.locator("tbody th button").nth(2);
  await row.focus();
  await page.keyboard.press("Enter");
  await expect(panel(page).getByRole("heading", { level: 3 })).toBeFocused();
});

test("the table sorts and can list every square", async ({ page }) => {
  await open(page);
  await go(page, "Table");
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
    for (const tab of ["Table", "Machine learning", "Results", "About"]) {
      await go(page, tab);
      await expect(page.getByRole("navigation").locator("[aria-current]")).toHaveText(tab);
      await check();
    }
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
  await go(page, "Table");
  const more = page.getByRole("button", { name: "Show 50 more" });
  await expect(more).toBeVisible();
  while (await more.count()) { await more.focus(); await page.keyboard.press("Enter"); }
  await expect(page.locator("tbody th button:focus")).toHaveCount(1);
});

test("names every crime type where the model won on older data", async ({ page }) => {
  await open(page);
  await go(page, "Results");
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
  await go(page, "Table");
  await expect(page.locator("tbody tr")).toHaveCount(20);
  await page.locator("tbody th button").nth(3).click();
  await expect(panel(page).getByRole("heading", { level: 3 })).toBeFocused();
});

test("uses the agreed wording", async ({ page }) => {
  await open(page);
  let text = "";
  for (const tab of ["Map", "Table", "Machine learning", "Results", "About"]) {
    await go(page, tab);
    await expect(page.getByRole("navigation").locator("[aria-current]")).toHaveText(tab);
    const here = (await page.locator("body").innerText()).toLowerCase();
    expect(here).toContain("contains public sector information"); // the licence asks for this wherever the figures are
    text += here;
  }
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
  await go(page, "Results");
  await expect(page.locator(".version")).toContainText(words);
  await expect(page.locator(".version")).toContainText(r.version.data.slice(0, 8));
});

test("says so when the figures cannot be loaded", async ({ page }) => {
  await page.route(/release/, (route) => route.fulfill({ status: 503 }));
  await page.goto("/");
  await expect(page.getByRole("alert")).toContainText("could not be loaded");
});

test("choices are kept while moving between pages, and each page has its own address", async ({ page }) => {
  await open(page);
  await type(page, "Burglary");
  await page.getByLabel("Forecast by").selectOption("Machine learning model");
  await go(page, "Results");
  await expect(page).toHaveURL(/#results$/);
  await expect(page.locator(".map")).toHaveCount(0);
  await go(page, "Table");
  await expect(page.getByLabel("Incident type")).toHaveValue("Burglary");
  await expect(page.getByLabel("Forecast by")).toHaveValue("model");
  await page.goBack();
  await expect(page.getByRole("heading", { level: 2, name: /simple average does as well/ })).toBeFocused();
  await page.goto("/#learning");
  await page.reload();
  await expect(page.getByRole("heading", { level: 2, name: "How the machine learning works" })).toBeVisible();
});

test("each page carries its own caveats", async ({ page }) => {
  await page.goto("/#table");
  const main = page.getByRole("main");
  await expect(main).toContainText("not risk per person");
  await expect(main).toContainText("Extra care marks the highest 5% of squares");
  await page.getByLabel("Forecast by").selectOption("Machine learning model");
  await expect(main).toContainText("so the average is recommended");
  await expect(main).toContainText("not risk per person");
  await page.goto("/#learning");
  await expect(main).toContainText("did not clearly beat a simple 12-month average, so this site recommends the average");
});

test("coming back to the table finds it as it was left", async ({ page }) => {
  await page.goto("/#table");
  await page.getByRole("button", { name: "Model", exact: true }).click();
  await page.getByRole("button", { name: "Show 50 more" }).click();
  const row = page.locator("tbody th button").nth(60);
  const name = await row.textContent();
  await row.click();
  await expect(panel(page).getByRole("heading", { level: 3 })).toBeFocused();
  await page.goBack();
  await expect(page.getByRole("button", { name: name!, exact: true })).toBeFocused();
  await expect(page.locator("tbody tr")).toHaveCount(70);
  await expect(page.getByRole("columnheader", { name: "Model", exact: true })).toHaveAttribute("aria-sort", "descending");
});

test("the map keeps its place, and an abandoned move is forgotten", async ({ page }) => {
  await page.emulateMedia({ reducedMotion: "reduce" });
  await open(page);
  await page.getByRole("combobox", { name: "Find a place" }).selectOption({ label: "Belmont" });
  await page.getByRole("button", { name: "Go", exact: true }).click();
  const title = panel(page).getByRole("heading", { level: 3 });
  const chosen = await title.textContent();
  await page.waitForTimeout(500);
  await go(page, "Results");
  await go(page, "Map");
  await expect(page.locator(".map")).toHaveAttribute("data-state", "ready");
  const box = (await page.locator(".map canvas").boundingBox())!;
  await page.mouse.click(box.x + box.width / 2, box.y + box.height / 2);
  await expect(title).toHaveText(chosen!);
  await go(page, "Table");
  await expect(page.locator("tbody tr")).toHaveCount(20);
  await page.evaluate(() => { document.querySelectorAll<HTMLElement>("tbody th button")[5].click(); location.hash = "results"; }); // before the map is ready
  await expect(page.getByRole("heading", { level: 2, name: /simple average/ })).toBeFocused();
  await go(page, "Map");
  await expect(page.locator(".map")).toHaveAttribute("data-state", "ready");
  await expect(title).not.toBeFocused();
});

for (const [width, height] of [[320, 568], [320, 640], [390, 664], [412, 915]]) {
  test(`a ${width} by ${height} phone: nothing covers the map credit, the card or the tabs`, async ({ page }) => {
    await page.setViewportSize({ width, height });
    await open(page);
    const box = async (s: string) => (await page.locator(s).first().boundingBox())!;
    const credit = page.locator(".map > small a");
    await credit.focus();
    // The topmost thing at the middle of the credit is the credit.
    expect(await credit.evaluate((a) => { const b = a.getBoundingClientRect(); return document.elementFromPoint(b.x + b.width / 2, b.y + b.height / 2) === a; })).toBe(true);
    await page.locator(".peek button").scrollIntoViewIfNeeded();
    const card = await box(".peek"), bar = await box(".tabs");
    expect(card.y + card.height).toBeLessThanOrEqual(bar.y);
    expect(await page.locator(".tabs a").evaluateAll((all) => all.every((a) => a.scrollWidth <= a.clientWidth))).toBe(true);
  });
}

test.describe("on a phone", () => {
  test.use({ viewport: { width: 390, height: 844 }, hasTouch: true });

  test("the pages, filters and chosen square are within reach", async ({ page }) => {
    await open(page);
    const tabs = page.getByRole("navigation").getByRole("link");
    for (const name of ["Map", "Table", "Machine learning", "Results", "About"]) {
      const box = (await tabs.filter({ hasText: name }).first().boundingBox())!;
      expect(box.y + box.height).toBeLessThanOrEqual(844);
      expect(box.y).toBeGreaterThan(760); // the bar at the foot of the screen
      expect(box.height).toBeGreaterThanOrEqual(44);
    }
    // The card shows the average beside the model without scrolling.
    const card = page.locator(".peek");
    await expect(card).toBeInViewport({ ratio: 1 });
    await expect(card).toContainText("12-month average");
    await expect(card).toContainText("Machine learning model");
    await card.getByRole("button", { name: "Details" }).click();
    await expect(panel(page).getByRole("heading", { level: 3 })).toBeFocused();

    const filters = page.getByRole("button", { name: "Filters" });
    await expect(page.getByLabel("Incident type")).toBeHidden();
    await filters.click();
    await type(page, "Burglary");
    await page.getByRole("button", { name: "Hide filters" }).click();
    await expect(page.getByLabel("Incident type")).toBeHidden();
    await expect(page.locator(".chosen")).toContainText("burglary"); // still said when folded away
    await page.getByRole("button", { name: "Recorded" }).click();
    await expect(card).toContainText(/incidents?, /);

    // The end of every page clears the bar.
    for (const name of ["Table", "Results", "About", "Map"]) {
      await go(page, name);
      await expect(page.getByRole("navigation").locator("[aria-current]")).toHaveText(name);
      await expect(async () => {
        await page.evaluate(() => scrollTo(0, document.body.scrollHeight));
        const end = (await page.locator("footer").boundingBox())!, bar = (await page.locator(".tabs").boundingBox())!;
        expect(end.y + end.height).toBeLessThanOrEqual(bar.y + 1);
      }).toPass({ timeout: 5000 });
      expect(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth)).toBe(true);
    }
  });
});
