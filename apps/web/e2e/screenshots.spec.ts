/**
 * Visual review helper (skipped unless SCREENSHOT_DIR is set):
 *   SCREENSHOT_DIR=/tmp/shots npx playwright test e2e/screenshots.spec.ts
 */
import { test } from "@playwright/test";
import path from "node:path";

const dir = process.env.SCREENSHOT_DIR;
test.skip(!dir, "Set SCREENSHOT_DIR to capture screenshots");

const shot = (name: string) => ({
  path: path.join(dir ?? ".", `${name}.png`),
  fullPage: true,
});

test("capture key screens", async ({ page }) => {
  await page.setViewportSize({ width: 1280, height: 900 });

  await page.goto("/optimizer");
  await page.getByRole("button", { name: /Analyze & optimize/ }).click();
  await page.getByRole("region", { name: "Optimization results" }).waitFor();
  await page.screenshot(shot("optimizer-light"));

  await page.evaluate(() => {
    document.documentElement.dataset.theme = "dark";
  });
  await page.screenshot(shot("optimizer-dark"));
  await page.evaluate(() => {
    delete document.documentElement.dataset.theme;
  });

  await page.goto("/context");
  await page.getByRole("button", { name: /Select relevant context/ }).click();
  await page.getByRole("region", { name: "Context Savings" }).waitFor();
  await page.screenshot(shot("context-light"));

  await page.goto("/signin");
  await page.screenshot(shot("signin"));

  await page.goto("/history");
  await page.locator(".history-table, .activity-card").first().waitFor();
  await page.screenshot(shot("history"));

  await page.goto("/dashboard");
  await page
    .getByRole("heading", { name: /All users on this server/ })
    .waitFor();
  await page.screenshot(shot("dashboard"));

  await page.setViewportSize({ width: 390, height: 844 });
  await page.goto("/optimizer");
  await page.getByRole("button", { name: /Analyze & optimize/ }).click();
  await page.getByRole("region", { name: "Optimization results" }).waitFor();
  await page.screenshot({ ...shot("optimizer-mobile"), fullPage: false });
});
