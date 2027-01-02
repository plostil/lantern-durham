import { execFileSync } from "node:child_process";
import { resolve } from "node:path";
import { expect, test } from "@playwright/test";

test.use({ viewport: { width: 1366, height: 768 }, offline: true });

test("one saved file shows the whole site with no server and no internet", async ({ page }, info) => {
  test.skip(info.project.name !== "saved", "The file is the same whichever server is running.");
  execFileSync("node", ["offline.mjs"]);
  const bad: string[] = [], asked: string[] = [];
  page.on("pageerror", (e) => bad.push(e.message));
  page.on("console", (m) => { if (m.type() === "error") bad.push(m.text()); });
  page.on("request", (q) => { if (!/^(blob|data):/.test(q.url())) asked.push(q.url()); });
  await page.goto(`file://${resolve("dist-offline/lantern-durham-offline.html")}`);
  const map = page.locator(".map");
  await expect(map).toHaveAttribute("data-state", "ready");
  await expect(map).toHaveAttribute("data-streets", "loaded");
  // An undrawn map is one flat colour, so its picture is tiny.
  await expect.poll(async () => (await page.locator(".map canvas").screenshot()).length).toBeGreaterThan(100_000);
  await page.getByRole("combobox", { name: /^Find a street/ }).fill("Belmont");
  await page.keyboard.press("Enter");
  await expect(page.getByRole("complementary").getByRole("heading", { level: 3 })).toContainText("Belmont");
  for (const tab of ["My area", "Results", "Machine learning", "About"]) {
    await page.getByRole("navigation").getByRole("link", { name: tab, exact: true }).click();
    await expect(page.getByRole("heading", { level: 2 }).first()).toBeVisible();
    await expect(page).toHaveTitle(/ - Lantern Durham$/);
  }
  await expect(page.getByText("This is an offline copy.")).toBeVisible();
  await expect(page.getByRole("link", { name: "Sign in" })).toHaveCount(0);
  await page.getByText("Software and font licences").click();
  await expect(page.getByText("MapLibre GL JS").first()).toBeVisible();
  expect(asked).toHaveLength(1); // the file itself
  expect(bad).toEqual([]);
});
