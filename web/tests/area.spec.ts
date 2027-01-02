import { readFileSync } from "node:fs";
import AxeBuilder from "@axe-core/playwright";
import { expect, test, type Page } from "@playwright/test";
import type { Release } from "../src/data";

const r: Release = JSON.parse(readFileSync("public/data/release.json", "utf8"));
const { areas, area: of } = r.tests.learning.seasonal;
const sum = (v: number[]) => v.reduce((a, b) => a + b, 0);
/** Counted here from the raw figures, apart from the page's own sums. */
const recorded = (type: string, month: string, area?: string) =>
  sum(r.counts[type].filter(([c, m]) => r.months[m] === month && (!area || areas[of[c]] === area)).map(([, , k]) => k));

test.beforeEach(async ({ page }) => { await page.clock.setFixedTime("2027-01-10T12:00:00Z"); });
const open = async (page: Page) => {
  await page.goto("/#area");
  await expect(page.getByRole("heading", { level: 2, name: "My area" })).toBeVisible();
};
const pick = (page: Page, label: string, option: string) => page.getByRole("combobox", { name: label }).selectOption({ label: option });

test("opens on the whole city and this month", async ({ page }) => {
  await open(page);
  await expect(page.getByRole("heading", { name: "January in Durham City" })).toBeVisible();
  await expect(page.getByText("Past records, not a forecast or your personal risk.")).toBeVisible();
  await expect(page.getByRole("columnheader")).toHaveText(["Type", "January 2024", "January 2025", "January 2026", "12-month average"]);
});

test("every figure for an area and month matches the police counts", async ({ page }) => {
  await open(page);
  await pick(page, "Area", "Gilesgate");
  await pick(page, "Month", "November");
  await expect(page.getByRole("heading", { name: "November in Gilesgate" })).toBeVisible();
  const months = ["2023-11", "2024-11", "2025-11"], types = r.types.filter((t) => !t.policeLed).map((t) => t.name);
  for (const t of types) {
    const row = page.getByRole("row", { name: new RegExp(`^${t} `) });
    await expect(row.getByRole("cell").filter({ hasText: /^\d+$/ }).first()).toHaveText(String(recorded(t, months[0], "Gilesgate")));
    const cells = (await row.getByRole("cell").allTextContents()).slice(0, 3);
    expect(cells).toEqual(months.map((m) => String(recorded(t, m, "Gilesgate"))));
  }
  const all = (await page.getByRole("row", { name: /^All of these/ }).getByRole("cell").allTextContents()).slice(0, 3);
  expect(all).toEqual(months.map((m) => String(sum(types.map((t) => recorded(t, m, "Gilesgate"))))));
  await expect(page.getByText(/^(Drugs|Possession of weapons)$/)).toHaveCount(0);
  await expect(page.locator(".do li").first()).toBeVisible();
  await expect(page.locator(".do")).not.toContainText("Shoplifting:");
});

test("the areas add up to the city in every month", () => {
  for (const t of r.types) for (const m of r.months) expect(sum(areas.map((a) => recorded(t.name, m, a)))).toBe(recorded(t.name, m));
});

test("the area is remembered on this device, and the whole city forgets it", async ({ page }) => {
  await open(page);
  expect(await page.evaluate(() => localStorage.length)).toBe(0);
  await pick(page, "Area", "Viaduct and Crossgate");
  await page.reload();
  await expect(page.getByRole("heading", { name: "January in Viaduct and Crossgate" })).toBeVisible();
  await pick(page, "Area", "Whole city");
  expect(await page.evaluate(() => localStorage.length)).toBe(0);
});

test("works when the browser refuses to remember, or remembers an area that is gone", async ({ page }) => {
  await page.addInitScript(() => { Storage.prototype.setItem = () => { throw new Error("no"); }; Storage.prototype.getItem = () => "Atlantis"; });
  await open(page);
  await expect(page.getByRole("heading", { name: "January in Durham City" })).toBeVisible();
  await pick(page, "Area", "Gilesgate");
  await expect(page.getByRole("heading", { name: "January in Gilesgate" })).toBeVisible();
});

test("the year planner adds the three years together, and prints on its own", async ({ page }) => {
  await open(page);
  await pick(page, "Area", "City centre");
  await page.getByRole("button", { name: "Year planner" }).click();
  const cells = await page.getByRole("row", { name: /^Burglary / }).getByRole("cell").allTextContents();
  const want = Array.from({ length: 12 }, (_, k) => sum(r.months.filter((m) => +m.slice(5) === k + 1).map((m) => recorded("Burglary", m, "City centre"))));
  expect(cells.map(Number)).toEqual([...want, sum(want)]);
  await expect(page.getByRole("button", { name: "Print" })).toBeVisible();
  await page.emulateMedia({ media: "print" });
  await expect(page.getByRole("navigation")).toBeHidden();
  await expect(page.getByRole("combobox")).toHaveCount(0);
  await expect(page.getByRole("heading", { name: "Year planner for City centre" })).toBeVisible();
  await expect(page.getByText("Past records, not a forecast")).toBeVisible();
});

test("works from the keyboard, and opens the area on the map", async ({ page }) => {
  await open(page);
  await expect(page.getByRole("heading", { level: 2, name: "My area" })).toBeFocused();
  await page.keyboard.press("Tab");
  await expect(page.getByRole("combobox", { name: "Area" })).toBeFocused();
  await page.keyboard.type("Newton");
  await expect(page.getByRole("heading", { name: "January in Newton Hall and Brasside" })).toBeVisible();
  await page.getByRole("button", { name: "See this area on the map" }).focus();
  await page.keyboard.press("Enter");
  const title = page.getByRole("complementary").getByRole("heading", { level: 3 });
  await expect(title).toBeFocused();
  const ref = (await title.textContent())!.split("square ")[1];
  expect(areas[of[r.squares.findIndex((s) => s.ref === ref)]]).toBe("Newton Hall and Brasside");
});

test("says why there is no forecast, and never calls a place dangerous", async ({ page }) => {
  await open(page);
  await page.getByText("How to read these figures").click();
  await expect(page.getByText("Only one type passed: theft from the person, with just 150 incidents")).toBeVisible();
  for (const view of ["Year planner", "One month"]) {
    await page.getByRole("button", { name: view }).click();
    await expect(page.getByRole("main")).not.toContainText(/dangerous|unsafe|avoid|safest|worst/i);
  }
});

for (const [name, width, scheme] of [["desktop", 1280, "light"], ["dark", 1280, "dark"], ["phone", 360, "light"], ["small phone", 320, "dark"]] as const) {
  test(`${name}: both views are accessible and do not scroll sideways`, async ({ page }) => {
    await page.setViewportSize({ width, height: 800 });
    await page.emulateMedia({ colorScheme: scheme });
    await open(page);
    await page.getByText("How to read these figures").click();
    for (const view of ["One month", "Year planner"]) {
      await page.getByRole("button", { name: view }).click();
      expect(await page.evaluate(() => document.documentElement.scrollWidth - innerWidth)).toBeLessThanOrEqual(0);
      const found = await new AxeBuilder({ page }).analyze();
      expect(found.violations.map((v) => `${v.id}: ${v.nodes.map((n) => n.html.slice(0, 120)).join(" | ")}`)).toEqual([]);
    }
  });
}
