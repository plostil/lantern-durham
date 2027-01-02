import { readFileSync } from "node:fs";
import AxeBuilder from "@axe-core/playwright";
import { expect, test as base, type Page } from "@playwright/test";
import type { Release } from "../src/data";
import { tipFor, usual } from "../src/area";
import { ahead, forecastFor, LEAST, levels, opening } from "../src/levels";

const r: Release = JSON.parse(readFileSync("public/data/release.json", "utf8"));
const all = r.forecasts.all;
const top = all.averageRank.indexOf(1);
const NOW = "2026-12", now = forecastFor(r, "all", NOW)!; // the site opens on the reader's month, so the tests fix the date
const one = (v: number) => (v === 0 ? "0" : v < 0.05 ? "under 0.1" : v.toFixed(1));

// Every test blocks and reports anything the page asks of another site, and any script error.
const test = base.extend<{ clean: void }>({
  clean: [async ({ page }, use) => {
    const bad: string[] = [];
    await page.route((u) => !["localhost", ""].includes(u.hostname), (route) => { bad.push(route.request().url()); return route.abort(); });
    await page.clock.setFixedTime("2026-12-28T12:00:00Z");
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
const go = async (page: Page, tab: string) => {
  const swap = page.getByRole("link", { name: "Show as a table" }); // the table is a view of the map page
  if (tab === "Table" && !(await swap.isVisible())) await go(page, "Map");
  await (tab === "Table" ? swap : page.getByRole("navigation").getByRole("link", { name: tab, exact: true })).click();
  await expect(page.getByRole("navigation").locator("[aria-current]")).toHaveText(tab === "Table" ? "Map" : tab);
  if (tab === "Table") await expect(page.getByRole("table")).toBeVisible();
};
const find = async (page: Page, words: string) => {
  await page.getByRole("combobox", { name: /^Find a street/ }).fill(words);
  await page.keyboard.press("Enter");
};
const area = (page: Page) => page.getByRole("combobox", { name: "Area" });
const panel = (page: Page) => page.getByRole("complementary");
const type = async (page: Page, t: string) => {
  const folded = page.getByRole("button", { name: "Filters", exact: true }); // only on a phone
  if (await folded.isVisible()) await folded.click();
  await page.getByLabel("Incident type").selectOption(t);
};

test("shows the average as recommended, with the model beside it", async ({ page }) => {
  await open(page);
  await expect(page.getByRole("heading", { name: "Forecast for December 2026" })).toBeVisible();
  await expect(page.locator(".expect")).toHaveText(`About ${Math.round(all.average[top])} recorded incidents expected in December 2026, this month`);
  await expect(page.locator(".best").first()).toHaveText(`${one(all.average[top])}12-month averageRecommendedRank 1 of 812`);
  await expect(page.locator(".pair > div").nth(1)).toHaveText(`${one(now.model[top])}Machine learning modelRank ${now.modelRank[top]} of 812`);
});

test("opens on the reader's month, and the nearest forecast outside that", async ({ page }) => {
  expect(ahead(r)).toHaveLength(6);
  for (const [date, words] of [["2026-10-05", "November 2026"], ["2027-01-31", "January 2027"], ["2027-09-01", "April 2027"]]) {
    await page.clock.setFixedTime(`${date}T12:00:00Z`);
    await page.goto("/");
    await page.reload();
    await expect(page.getByRole("heading", { name: `Forecast for ${words}` })).toBeVisible();
  }
  await expect(page.getByText("the latest when this was made")).toBeVisible(); // long after the data, it no longer claims to be up to date
  expect(opening(r, "2027-01")).toBe("2027-01");
});

test("another month changes the model's figures and keeps the average", async ({ page }) => {
  await open(page);
  for (const m of ahead(r)) {
    await page.getByRole("combobox", { name: "Month" }).selectOption(m);
    const f = forecastFor(r, "all", m)!;
    await expect(page.locator(".pair b")).toHaveText([one(f.average[top]), one(f.model[top])]);
  }
  await expect(page.getByRole("heading", { name: "Forecast for April 2027" })).toBeVisible();
  await go(page, "Machine learning"); // the chosen month is kept
  await expect(page.getByText("Incidents forecast for April 2027.")).toBeVisible();
});

test("a location picks a square, and one outside the map is explained", async ({ page, context }) => {
  await context.grantPermissions(["geolocation"]);
  await context.setGeolocation({ latitude: 54.7865, longitude: -1.5273 });
  await open(page);
  await page.getByRole("button", { name: "Use my location" }).click();
  await expect(panel(page).getByRole("heading", { level: 3 })).toHaveText("Near Belmont, square Z12");
  await context.setGeolocation({ latitude: 51.5, longitude: -0.1 });
  await page.getByRole("button", { name: "Use my location" }).click();
  await expect(page.getByText("You are outside the area this map covers.")).toBeVisible();
});

test("every forecast type shows both figures", async ({ page }) => {
  await open(page);
  for (const t of r.types.filter((x) => x.forecast)) {
    await type(page, t.name);
    const f = forecastFor(r, t.name, NOW)!;
    await expect(page.locator(".pair b")).toHaveText([one(f.average[top]), one(f.model[top])]);
    await expect(page.getByText(`${f.level.filter((l) => l === 2).length} squares have the highest counts`)).toBeVisible();
  }
});

test("the machine learning forecast can be put on the map, and the average stays recommended", async ({ page }) => {
  await open(page);
  expect(levels(all.averageRank, all.average)).toEqual(all.level); // the same rule as the pipeline
  await expect(page.getByLabel("Forecast by").locator("option:checked")).toHaveText("12-month average (recommended)");
  const picks = levels(now.modelRank, now.model, LEAST).map((l) => l === 2);
  await page.getByLabel("Forecast by").selectOption("Machine learning model");
  await expect(page.getByText(`The model picked ${picks.filter(Boolean).length} squares for its highest 5%. The 12-month average also puts ${picks.filter((p, c) => p && all.level[c] === 2).length} of them`)).toBeVisible();
  const { verdict } = r.tests.learning.ahead.tests[1]; // December is two months ahead
  await expect(page.getByText(`in its highest 5%. This far ahead the model won ${verdict.wins} of 48 test months`)).toBeVisible();
  await expect(page.locator(".key")).toContainText("Model's highest 5%");
  await expect(page.locator(".key")).not.toContainText("Highest counts");
  await expect(page.locator(".best").first()).toContainText("Recommended");
  await go(page, "Table");
  await expect(page.getByRole("columnheader", { name: "Model rank" })).toHaveAttribute("aria-sort", "ascending");
  await expect(page.locator("tbody tr").first()).toContainText(r.squares[now.modelRank.indexOf(1)].ref);
  const only = picks.findIndex((p, c) => p && all.level[c] !== 2 && all.average[c] > 0);
  while (!(await page.getByRole("button", { name: new RegExp(`, ${r.squares[only].ref}$`) }).count())) await page.getByRole("button", { name: "Show 50 more" }).click();
  await page.getByRole("button", { name: new RegExp(`, ${r.squares[only].ref}$`) }).click();
  await panel(page).getByText("More about this square").click();
  await expect(panel(page).getByText("in its highest 5%. The average does not.")).toBeVisible();
  const found = await new AxeBuilder({ page }).analyze();
  expect(found.violations.map((v) => v.id)).toEqual([]);
});

test("the model's map, key, note and table agree for every type", async ({ page }) => {
  await open(page);
  await page.getByLabel("Forecast by").selectOption("Machine learning model");
  for (const t of r.types.filter((x) => x.forecast)) {
    await type(page, t.name);
    const f = forecastFor(r, t.name, NOW)!, level = levels(f.modelRank, f.model, LEAST);
    expect(level.some((l, c) => l > 0 && f.model[c] < LEAST)).toBe(false);
    await expect(page.getByText(`The model picked ${level.filter((l) => l === 2).length} squares for its highest 5%`)).toBeVisible();
    await go(page, "Table");
    await expect(page.getByText(`of ${f.model.filter((v) => v >= LEAST).length} squares.`)).toBeVisible();
    await go(page, "Map");
    await expect(page.getByText("Single incident types use the first version of the model.")).toBeVisible();
    await expect(page.locator(".pair .mod")).toContainText("Machine learning model, first version");
    const won = r.tests.learning.ahead.types[t.name].find((x) => x.lead === 2)!.wins;
    await expect(page.getByText(`This far ahead it won ${won} of 12 test months for this type`)).toBeVisible();
  }
});

test("explains what the model learned from", async ({ page }) => {
  await open(page);
  await go(page, "Machine learning");
  const part = page.getByRole("region", { name: "How the machine learning works" });
  const { examples, trees, inputs, final } = r.tests.learning, growing = r.tests.learning.ahead.growing[NOW];
  await expect(part).toContainText(`${examples.toLocaleString("en-GB")} examples`);
  await expect(part).toContainText(`${trees} small decision trees`);
  // The scores are the full model's, less what each input was worth.
  const full = final.share["Trees trained on the whole county"], inputsPart = page.getByRole("region", { name: "What the model depends on" });
  await expect(inputsPart.locator(".bar-row").nth(0)).toHaveText(`Nothing scrambled${(full * 100).toFixed(1)}%`);
  await expect(inputsPart.locator(".bar-row").nth(1)).toHaveText(`${inputs[0].name}${((full - inputs[0].drop) * 100).toFixed(1)}%`);
  // The growing forecast is the chosen square's own, and ends at the figure on the map.
  const grow = page.getByRole("region", { name: "Watch a forecast take shape" });
  await expect(grow.locator(".bar-row b")).toHaveText([...growing.map((f) => one(f[top])), one(now.model[top])]);
  await grow.getByRole("combobox").fill("Belmont");
  await page.keyboard.press("Enter");
  const belmont = r.squares.findIndex((q) => q.ref === "Z12");
  await expect(grow.getByRole("heading", { name: "Near Belmont, square Z12" })).toBeVisible();
  await expect(grow.locator(".bar-row b")).toHaveText([...growing.map((f) => one(f[belmont])), one(now.model[belmont])]);
  await go(page, "Map");
  await expect(page.locator(".pair b").nth(1)).toHaveText(one(now.model[belmont]));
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

test("a square can be chosen from the map, the search and the table", async ({ page }) => {
  await open(page);
  const title = panel(page).getByRole("heading", { level: 3 });
  await find(page, "Belmont");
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
  await page.getByRole("link", { name: "Show as a table" }).focus();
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
  await expect(page.locator("tbody tr").first().locator("td").nth(3)).toHaveText(one(Math.max(...now.model)));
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
    for (const tab of ["Table", "My area", "Machine learning", "Results", "About"]) {
      await go(page, tab);
      if (tab === "My area") await area(page).selectOption("City centre");
      for (const shut = page.locator("details:not([open]) > summary"); await shut.count();) await shut.first().click(); // and what is folded away
      await check();
    }
  });
}

const seasonal = r.tests.learning.seasonal;

test("my area shows the counts recorded there, for every area", async ({ page }) => {
  await page.goto("/#area");
  await expect(page.getByRole("heading", { level: 2, name: "My area" })).toBeFocused();
  await expect(page.locator(".most")).toHaveCount(0); // nothing is assumed about the reader
  for (const [i, { name }] of seasonal.areas.entries()) {
    await area(page).selectOption(name);
    // Worked out again from the raw counts, without the page's own code.
    const sums = Object.keys(seasonal.types).map((t) => [t, r.counts[t].filter(([c, m]) => seasonal.squares[c] === i && m >= r.months.length - 12).reduce((a, [, , k]) => a + k, 0)] as const)
      .sort((a, b) => b[1] - a[1]);
    await expect(page.getByRole("heading", { name: `Recorded most in ${name}` })).toBeVisible();
    await expect(page.locator(".most li")).toHaveText(sums.slice(0, 3).map(([t, n]) => `${n < 12 ? "Under 1" : `About ${Math.round(n / 12)}`}${t[0].toLowerCase()}${t.slice(1)}`));
    await expect(page.locator(".do")).toContainText(tipFor(r, i)!.words);
  }
});

test("a tip never rests on shoplifting, a rare type or a single site", () => {
  for (const [i] of seasonal.areas.entries()) {
    const tip = tipFor(r, i)!;
    expect(tip.type).not.toBe("Shoplifting");
    expect(tip.here).toBeGreaterThanOrEqual(0.05);
    expect(usual(r, i)).toHaveLength(11);
  }
  // With every incident moved into squares that are one site, there is nothing to go by.
  expect(tipFor({ ...r, squares: r.squares.map((s) => ({ ...s, site: ["a prison", 1] as [string, number] })) }, 0)).toBeNull();
});

test("my area is remembered on this device, can be forgotten, and ignores an unknown name", async ({ page }) => {
  await page.goto("/#area");
  await area(page).selectOption("Gilesgate");
  await page.reload();
  await expect(area(page)).toHaveValue("Gilesgate");
  await expect(page.getByRole("heading", { name: "Recorded most in Gilesgate" })).toBeVisible();
  await area(page).selectOption("Choose an area");
  expect(await page.evaluate(() => localStorage.length)).toBe(0);
  await page.evaluate(() => localStorage.setItem("lantern-area", "Atlantis"));
  await page.reload();
  await expect(area(page)).toHaveValue("");
});

test("my area works when the browser keeps nothing", async ({ page }) => {
  await page.addInitScript(() => Object.defineProperty(window, "localStorage", { get() { throw new Error("refused"); } }));
  await page.goto("/#area");
  await area(page).selectOption("Gilesgate");
  await expect(page.getByRole("heading", { name: "Recorded most in Gilesgate" })).toBeVisible();
});

test("my area works from the keyboard and leads to the map", async ({ page }) => {
  await page.goto("/#area");
  await expect(page.getByRole("heading", { level: 2, name: "My area" })).toBeFocused();
  await page.keyboard.press("Tab");
  await expect(area(page)).toBeFocused();
  await page.keyboard.type("Gil");
  await expect(area(page)).toHaveValue("Gilesgate");
  await page.keyboard.press("Tab");
  await expect(page.getByRole("button", { name: "See it on the map" })).toBeFocused();
  await page.keyboard.press("Enter");
  await expect(page.locator(".map")).toHaveAttribute("data-state", "ready");
  const title = panel(page).getByRole("heading", { level: 3 });
  await expect(title).toHaveText(`Near Gilesgate, square ${r.squares[seasonal.areas.find((a) => a.name === "Gilesgate")!.centre].ref}`);
  await expect(title).toBeFocused();
});

test("my area says what was tested, and claims no season", async ({ page }) => {
  await page.goto("/#area");
  await area(page).selectOption("City centre");
  const main = page.getByRole("main");
  await expect(main).toContainText("not your personal risk");
  await expect(main).toContainText("the same for every month");
  await page.getByText("How sure is this?").click();
  await expect(main).toContainText("Machine learning did a little better for shoplifting and theft from the person");
  await expect(main).toContainText("The gain was 3% and 2% less error");
  await expect(main).toContainText("most incidents are placed at a prison");
  expect((await main.innerText()).toLowerCase()).not.toMatch(/higher than usual|lower than usual/);
});

test("a colour theme change keeps the page, the square and the map position", async ({ page }) => {
  await page.emulateMedia({ colorScheme: "light", reducedMotion: "reduce" });
  await open(page);
  await find(page, "Belmont");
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
  await page.getByText("Burglary and other theft").click();
  await expect(page.getByText(/burglary \(by 3.4 percentage points\) and other theft \(by 0.8 percentage points\)/)).toBeVisible();
});

test("the figures still work without the street map", async ({ page }) => {
  await page.route("**/data/streets.json", (route) => route.fulfill({ status: 503 }));
  await page.goto("/");
  await expect(page.getByText("Street map not loaded")).toBeVisible();
  await expect(page.locator(".map")).toHaveAttribute("data-state", "ready");
  await page.getByRole("combobox", { name: /^Find a street/ }).fill("Silver Street");
  await expect(page.getByText("Street names could not be loaded.")).toBeVisible();
  await find(page, "Belmont"); // areas still work
  await expect(panel(page).getByRole("heading", { level: 3 })).toContainText("Belmont");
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
  for (const tab of ["Map", "Table", "My area", "Machine learning", "Results", "About"]) {
    await go(page, tab);
    if (tab === "My area") await area(page).selectOption("Viaduct and Crossgate");
    const here = (await page.locator("body").innerText()).toLowerCase();
    expect(here).toContain("contains public sector information"); // the licence asks for this wherever the figures are
    text += here;
  }
  for (const word of ["dangerous", "avoid", "hotspot", "next month", "extra care"]) expect(text).not.toContain(word);
  for (const words of ["not a durham constabulary service", "not your personal risk", "openstreetmap contributors"]) expect(text).toContain(words);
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
  await page.goBack(); // the map, which the table is reached from
  await page.goBack();
  await expect(page.getByRole("heading", { level: 2, name: "Machine learning wins sometimes, but not at every distance" })).toBeFocused();
  await page.goto("/#learning");
  await page.reload();
  await expect(page.getByRole("heading", { level: 2, name: "How the machine learning works" })).toBeVisible();
});

test("each page carries its own caveats", async ({ page }) => {
  await page.goto("/#table");
  const main = page.getByRole("main");
  await expect(main).toContainText("not your personal risk");
  await expect(main).toContainText("Highest counts marks the top 5% of squares");
  await page.getByLabel("Forecast by").selectOption("Machine learning model");
  await expect(main).toContainText("so the average is recommended");
  await expect(main).toContainText("not your personal risk");
  await page.goto("/#learning");
  await expect(main).toContainText("it has no proven lead, so this site recommends the average");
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
  await find(page, "Belmont");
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
  await expect(page.getByRole("heading", { level: 2, name: /not at every distance/ })).toBeFocused();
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

  test("a search shows the square on the map, with its card", async ({ page }) => {
    await page.emulateMedia({ reducedMotion: "reduce" });
    await open(page);
    await find(page, "Belmont");
    const card = page.getByRole("group", { name: "Near Belmont, square Z12" });
    await expect(card).toBeFocused();
    await expect(card).toBeInViewport({ ratio: 1 });
    await page.waitForTimeout(500);
    // The square sits in the part of the map that the card leaves clear.
    const map = (await page.locator(".map canvas").boundingBox())!, top = (await card.boundingBox())!.y;
    expect(map.y).toBeGreaterThanOrEqual(0);
    expect(Math.min(top, map.y + map.height) - map.y).toBeGreaterThan(200);
  });

  test("the matches fit a short screen and follow the arrow keys", async ({ page }) => {
    await page.setViewportSize({ width: 390, height: 380 }); // about what an on-screen keyboard leaves
    await open(page);
    await page.getByRole("combobox", { name: /^Find a street/ }).fill("front");
    const options = page.locator(".search").getByRole("option");
    await expect(options.nth(5)).toBeAttached();
    for (let i = 0; i < 5; i++) await page.keyboard.press("ArrowDown");
    await expect(options.nth(5)).toHaveAttribute("aria-selected", "true");
    await expect(options.nth(5)).toBeInViewport({ ratio: 0.9 });
  });

  test("the pages, filters and chosen square are within reach", async ({ page }) => {
    await open(page);
    const tabs = page.getByRole("navigation").getByRole("link");
    for (const name of ["Map", "My area", "Machine learning", "Results", "About"]) {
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
    for (const name of ["Table", "My area", "Results", "About", "Map"]) {
      await go(page, name);
      await expect(async () => {
        await page.evaluate(() => scrollTo(0, document.body.scrollHeight));
        const end = (await page.locator("footer").boundingBox())!, bar = (await page.locator(".tabs").boundingBox())!;
        expect(end.y + end.height).toBeLessThanOrEqual(bar.y + 1);
      }).toPass({ timeout: 5000 });
      expect(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth)).toBe(true);
    }
  });
});

test("the search finds streets, areas and squares, by keyboard or touch", async ({ page }) => {
  await open(page);
  const box = page.getByRole("combobox", { name: /^Find a street/ }), title = panel(page).getByRole("heading", { level: 3 });
  await box.fill("clayp");
  await expect(page.locator(".search").getByRole("option").first()).toContainText("Claypath"); // the area first, then the street
  await expect(page.locator(".search").getByRole("option").nth(1)).toHaveText(/Claypath near/);
  await page.keyboard.press("ArrowDown");
  await expect(page.locator(".search").getByRole("option").nth(1)).toHaveAttribute("aria-selected", "true");
  await page.keyboard.press("Escape");
  await expect(page.locator(".search").getByRole("option")).toHaveCount(0);
  await box.fill("square l3");
  await page.locator(".search").getByRole("option", { name: /^Square L3 / }).click();
  await expect(title).toHaveText(/square L3$/);
  await expect(title).toBeFocused();
  await box.fill("DH1 3AA");
  await expect(page.getByText("Postcodes are not covered")).toBeVisible();
  await page.keyboard.press("Enter"); // nothing to choose, so nothing moves
  await expect(title).toHaveText(/square L3$/);
});

test("the results open with the verdict and agree with the test figures", async ({ page }) => {
  await page.goto("/#results");
  const { recent, older, learning: { final } } = r.tests, avg = "12-month average", model = "Trees trained on the whole county", pct = (v: number) => `${(v * 100).toFixed(1)}%`;
  await expect(page.locator(".stat b")).toHaveText([pct(final.share[avg]), pct(final.share[model]), "+0.4"]);
  await expect(page.locator(".stat").first()).toContainText("Recommended");
  await expect(page.locator(".stat").nth(2)).toContainText("anywhere from −0.2 to +0.8");
  await expect(page.locator(".rule em")).toHaveText(["Met", "Not met"]);
  await expect(page.locator("svg.months rect:not(.hit)")).toHaveCount(48 - final.verdict.ties);
  const far = r.tests.learning.ahead.tests.slice(1);
  await expect(page.locator(".far tbody tr")).toHaveText(far.map((t) => `${t.lead} months ahead${pct(t.average)}${pct(t.model)}${t.verdict.wins} of 48${t.verdict.result === "better" ? "Yes" : "No"}`));
  await page.getByText("The first version of the model", { exact: true }).click();
  await page.getByText("Compared with other methods", { exact: true }).click();
  for (const { verdict: v } of [final, recent, older]) await expect(page.getByText(`Model won ${v.wins}, tied ${v.ties}, lost ${v.losses}. It needed ${v.needed} wins`)).toBeVisible();
  await expect(page.locator(".yard .bar-row")).toHaveCount(Object.keys(final.share).length + 2);
  // A miss is a busiest square nobody highlighted; a false alarm is a highlight that was not among the busiest.
  const g = recent.groups!.find((x) => x.method === avg && x.group.startsWith("Most"))!;
  await expect(page.locator(".fair tbody tr").first().locator("td")).toHaveText([g.per_month.toFixed(1), `${Math.round((1 - g.right) * 100)}%`, `${Math.round((1 - (g.per_month * g.right) / g.busiest_month) * 100)}%`]);
  await expect(page.getByText("Never use a forecast to justify stopping or searching anyone.")).toBeVisible();
});

test("a tap on a month keeps its figures on screen", async ({ browser, baseURL }) => {
  const page = await (await browser.newContext({ baseURL, viewport: { width: 390, height: 844 }, hasTouch: true, isMobile: true })).newPage();
  await page.goto("/#results");
  await page.locator("svg.months .hit").nth(27).tap();
  await page.waitForTimeout(300);
  const m = r.tests.learning.final.monthly[27];
  await expect(page.getByText(`February 2025: average ${(m.average * 100).toFixed(1)}%, model ${(m.model * 100).toFixed(1)}%`)).toBeVisible();
});

test("the range check names its own months, not the model's", async ({ page }) => {
  await open(page);
  await page.getByText("How to read these figures").click();
  await expect(page.getByText("the ranges held 83% of the counts from November 2025 to October 2026")).toBeVisible();
});

test("the likely range is shown only where there is enough to go by", async ({ page }) => {
  await open(page);
  const a = Math.round(all.average[top] * 12) / 12, b = r.tests.learning.ahead.ranges[NOW].all.bands.at(-1)!;
  await expect(panel(page)).toContainText(`Likely range: ${Math.ceil(a + b.low * Math.sqrt(a))} to ${Math.floor(a + b.high * Math.sqrt(a))}.`);
  const quiet = all.average.findIndex((v) => v > 0 && v < 1);
  await find(page, `square ${r.squares[quiet].ref}`);
  await expect(panel(page)).toContainText("Too few incidents here to give a reliable range.");
  // An average of 1.5 whose low edge is exactly nothing: rounding once pushed the zero out.
  await find(page, "square K4");
  await expect(panel(page)).toContainText(/Likely range: 0 to \d/);
  // Too busy to have a range is not the same as too quiet.
  await find(page, `square ${r.squares[top].ref}`);
  await type(page, "Violence and sexual offences");
  await expect(panel(page)).toContainText("Too few past months had counts this high");
});

test.describe("on a PC", () => {
  test.use({ viewport: { width: 1366, height: 650 } });
  const slack = (page: Page) => page.evaluate(() => document.documentElement.scrollHeight - innerHeight);

  test("the tabs stay in view on long pages", async ({ page }) => {
    for (const at of ["results", "learning", "table"]) {
      await page.goto(`/#${at}`);
      await expect(page.getByRole("main").getByRole("heading", { level: 2 }).first()).toBeVisible();
      expect(await slack(page)).toBeGreaterThan(300);
      await page.evaluate(() => scrollTo(0, 1e6));
      const tabs = page.getByRole("navigation", { name: "Pages" });
      await expect(tabs.getByRole("link", { name: "Results" })).toBeInViewport({ ratio: 1 });
      expect((await tabs.boundingBox())!.y).toBeCloseTo(0, 0);
    }
  });

  test("the map page fits the window and its details scroll alone", async ({ page }) => {
    await open(page);
    expect(await slack(page)).toBeLessThanOrEqual(0);
    for (const seen of [".map canvas", ".key", ".search input"]) await expect(page.locator(seen)).toBeInViewport({ ratio: 0.99 });
    const side = page.getByRole("group", { name: "About this square and the map" }), top = () => side.evaluate((e) => e.scrollTop);
    await side.hover();
    await page.mouse.wheel(0, 5000);
    await expect.poll(top).toBeGreaterThan(200);
    await expect(side.getByRole("link", { name: "OpenStreetMap contributors" })).toBeInViewport(); // the licence notice is still here
    expect(await page.evaluate(() => scrollY)).toBe(0);
    await find(page, "Belmont"); // another square is read from its top
    await expect.poll(top).toBe(0);
    await expect(panel(page).getByRole("heading", { level: 3 })).toBeInViewport({ ratio: 1 });
  });

  test("the heading and controls never overlap", async ({ page }) => {
    for (const [width, height] of [[1024, 710], [1216, 710], [1280, 700], [1366, 650], [1920, 950]]) {
      await page.setViewportSize({ width, height });
      await open(page);
      for (const view of ["Forecast", "Recorded"]) {
        await page.getByRole("button", { name: view, exact: true }).click();
        const box = async (s: string) => (await page.locator(s).boundingBox())!;
        const bar = await box("main .bar"), tool = await box(".tool");
        for (const s of ["#view-title", "#view-title + p"]) {
          const text = await page.locator(s).evaluate((e) => { const g = document.createRange(); g.selectNodeContents(e); const b = g.getBoundingClientRect(); return { right: b.right, bottom: b.bottom }; });
          expect(text.right <= bar.x || text.bottom <= bar.y, `${width} ${view} ${s}`).toBe(true);
          expect(text.bottom).toBeLessThanOrEqual(tool.y);
        }
        expect(bar.y + bar.height).toBeLessThanOrEqual(tool.y);
        expect(await slack(page)).toBeLessThanOrEqual(0);
      }
    }
  });

  test("a type with no forecast still shows the map key", async ({ page }) => {
    for (const [width, height] of [[1000, 704], [1280, 608]]) {
      await page.setViewportSize({ width, height });
      await open(page);
      await expect(page.locator(".fit")).toHaveCount(1);
      await page.getByLabel("Incident type").selectOption("Drugs");
      await expect(page.locator(".note")).toBeVisible();
      await expect(page.locator(".key")).toBeInViewport({ ratio: 0.99 });
    }
  });

  test("printing the map page keeps all the details", async ({ page }) => {
    await open(page);
    // Paper gets whatever the map's canvas still holds. An empty one is a tiny picture.
    await expect.poll(() => page.locator(".map canvas").evaluate((c: HTMLCanvasElement) => new Promise<number>((done) => setTimeout(() => done(c.toDataURL().length), 100)))).toBeGreaterThan(100_000);
    await page.emulateMedia({ media: "print" });
    const cut = await page.evaluate(() => ["#root", ".side", ".fit > div"].filter((s) => { const e = document.querySelector(s)!; return e.scrollHeight > e.clientHeight + 1 && getComputedStyle(e).overflowY !== "visible"; }));
    expect(cut).toEqual([]);
    expect(await slack(page)).toBeGreaterThan(300);
  });

  test("an unfolded section stays open when the layout changes", async ({ page }) => {
    await open(page);
    await page.getByText("How to read these figures").click();
    await page.setViewportSize({ width: 820, height: 1180 });
    await expect(page.locator(".fit")).toHaveCount(0);
    await expect(page.getByText("Is this my chance of being a victim?")).toBeVisible();
  });

  test("a short window scrolls as an ordinary page", async ({ page }) => {
    await page.setViewportSize({ width: 1366, height: 500 });
    await open(page);
    expect(await slack(page)).toBeGreaterThan(100);
    await expect(page.locator(".fit")).toHaveCount(0);
  });
});
