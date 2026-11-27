import os from "node:os";
import { expect, test } from "./fixtures";

test.describe.configure({ mode: "serial" });

const analyze = /Analyze & optimize/;

test("landing page loads and links to the workspace", async ({ page }) => {
  await page.goto("/");
  await expect(page.getByRole("heading", { level: 1 })).toContainText(
    "Every token",
  );
  await page.getByRole("link", { name: /Start optimizing/ }).click();
  await expect(page).toHaveURL(/\/optimizer$/);
  await expect(page.getByText("API online")).toBeVisible();
});

test("optimizer compresses the sample, shows diff, undo and cost", async ({
  page,
}) => {
  await page.goto("/optimizer");
  await page.getByRole("button", { name: analyze }).click();

  const results = page.getByRole("region", { name: "Optimization results" });
  await expect(results).toBeVisible();
  await expect(results.getByText(/per 1,000 requests/).first()).toBeVisible();
  const saved = Number(
    (await results.locator(".metric-saved strong").innerText()).replace(
      /,/g,
      "",
    ),
  );
  expect(saved).toBeGreaterThan(10);

  await expect(
    page.getByRole("region", { name: "What changed" }),
  ).toContainText("filler");

  // Undo one edit: the edited version is re-measured by the API.
  const diff = page.getByTestId("diff-view");
  await expect(diff).toBeVisible();
  await diff.locator(".diff-hunk:not(.subtle)").first().click();
  await expect(page.getByTestId("edited-count")).toBeVisible();
  await page.getByRole("button", { name: "Redo all" }).click();
  await expect(page.getByTestId("edited-count")).toHaveCount(0);

  // Clean view shows the final text without filler.
  await page.getByRole("button", { name: "Clean" }).click();
  const clean = page.getByTestId("result-text");
  await expect(clean).toContainText("type hints");
  await expect(clean).not.toContainText("Please");
});

test("free setup: no paid models are offered without an API key", async ({
  page,
}) => {
  await page.goto("/optimizer");
  const options = page.locator("#model option");
  // The menu starts with one fallback model and fills in from GET /models.
  await expect.poll(() => options.count()).toBeGreaterThan(5);
  await expect(page.locator("#model")).not.toContainText("Claude");
});

test("concise-answer line is added, visible, optional and remembered", async ({
  page,
}) => {
  await page.goto("/optimizer");
  const toggle = page.getByRole("checkbox", {
    name: /Ask for a concise answer/,
  });
  await expect(toggle).toBeChecked(); // on by default

  await page.getByRole("button", { name: analyze }).click();
  await expect(page.getByTestId("concise-note")).toBeVisible();
  await expect(
    page.getByTestId("diff-view").locator("ins").last(),
  ).toContainText("Be concise.");

  // Turning it off removes the line and is remembered after a reload.
  await toggle.uncheck();
  await page.getByRole("button", { name: analyze }).click();
  await expect(
    page.getByRole("region", { name: "Optimization results" }),
  ).toBeVisible();
  await expect(page.getByTestId("concise-note")).toHaveCount(0);
  await page.reload();
  await expect(toggle).not.toBeChecked();
  await toggle.check(); // restore the default for later tests
});

test("Bahasa Melayu prompt: filler removed, Malay concise line", async ({
  page,
}) => {
  await page.goto("/optimizer");
  await page
    .getByLabel("Original prompt")
    .fill(
      "Assalamualaikum! Boleh tak awak tolong terangkan apa itu fungsi async dalam Python? Sila berikan contoh yang mudah. Terima kasih banyak!",
    );
  await page.getByRole("button", { name: analyze }).click();

  const results = page.getByRole("region", { name: "Optimization results" });
  await expect(results).toContainText("Bahasa Melayu");
  await page.getByRole("button", { name: "Clean" }).click();
  const clean = page.getByTestId("result-text");
  await expect(clean).toContainText("Terangkan apa itu fungsi async");
  await expect(clean).toContainText("Jawab dengan ringkas.");
  await expect(clean).not.toContainText("Sila");
  await expect(clean).not.toContainText("Terima kasih");
});

test("works when opened as 127.0.0.1 instead of localhost", async ({
  page,
}) => {
  // Regression: Next's dev server blocked its scripts for 127.0.0.1, so the page
  // rendered but buttons did nothing (fixed with allowedDevOrigins).
  await page.goto("http://127.0.0.1:3100/optimizer");
  await page.getByRole("button", { name: analyze }).click();
  await expect(
    page.getByRole("region", { name: "Optimization results" }),
  ).toBeVisible();
});

test("works via the computer's network address (plain http)", async ({
  page,
}) => {
  // Regression: on http://192.168.x.x the dev server blocked its scripts, and
  // browser APIs limited to secure pages (crypto.randomUUID, clipboard) were missing.
  const lan = Object.values(os.networkInterfaces())
    .flat()
    .find(
      (net) =>
        net?.family === "IPv4" &&
        !net.internal &&
        /^(192\.168|10\.|172\.(1[6-9]|2\d|3[01]))/.test(net.address),
    )?.address;
  test.skip(!lan, "No private network address on this machine");

  await page.goto(`http://${lan}:3100/optimizer`);
  await page.getByRole("button", { name: analyze }).click();
  await expect(
    page.getByRole("region", { name: "Optimization results" }),
  ).toBeVisible();
  await page.getByRole("button", { name: "Copy optimized prompt" }).click();
  await expect(page.getByRole("button", { name: "Copied" })).toBeVisible();
  await expect(page.locator(".error-banner")).toHaveCount(0);
});

test("diff: an added line starts on its own line, not glued to the text", async ({
  page,
}) => {
  await page.goto("/optimizer");
  await page
    .getByLabel("Original prompt")
    .fill("saya suka makan. saya suka minum\n");
  await page.getByRole("button", { name: analyze }).click();
  const diff = page.getByTestId("diff-view");
  await expect(diff).toContainText("Jawab dengan ringkas.");

  // Measure where "saya" (line start) and "Jawab" are drawn.
  const layout = await diff.evaluate((root) => {
    const rectOf = (needle: string) => {
      const walker = document.createTreeWalker(root, NodeFilter.SHOW_TEXT);
      for (let node = walker.nextNode(); node; node = walker.nextNode()) {
        const at = node.textContent?.indexOf(needle) ?? -1;
        if (at >= 0) {
          const range = document.createRange();
          range.setStart(node, at);
          range.setEnd(node, at + needle.length);
          return range.getBoundingClientRect();
        }
      }
      return null;
    };
    const first = rectOf("saya")!;
    const added = rectOf("Jawab")!;
    return {
      firstLeft: first.left,
      firstTop: first.top,
      left: added.left,
      top: added.top,
    };
  });
  expect(Math.abs(layout.left - layout.firstLeft)).toBeLessThan(3); // starts a line
  expect(layout.top).toBeGreaterThan(layout.firstTop + 10); // below the text
});

test("optimizer validates empty and too-long input", async ({ page }) => {
  await page.goto("/optimizer");
  await page.getByRole("button", { name: "Clear" }).click();
  await expect(page.getByRole("button", { name: analyze })).toBeDisabled();
  await page.getByLabel("Original prompt").fill("x".repeat(100_001));
  await expect(page.getByText(/longer than 100,000 characters/)).toBeVisible();
  await expect(page.getByRole("button", { name: analyze })).toBeDisabled();
});

test("context selection: auto-split, upload, select", async ({ page }) => {
  await page.goto("/context");
  const doc = [
    "# Async",
    "Python async functions use async and await.",
    "# Styling",
    "CSS controls the layout of websites.",
    "# Loops",
    "Event loops schedule coroutines in Python.",
  ].join("\n\n");
  await page.locator("#context-blocks").fill(doc);
  await page.getByRole("button", { name: "Split automatically" }).click();
  await expect(page.getByText(/Split into \d+ block\(s\)/)).toBeVisible();

  await page.getByTestId("context-file").setInputFiles({
    name: "notes.md",
    mimeType: "text/markdown",
    buffer: Buffer.from(
      "Python async functions use await.\n\nCSS controls layout.\n\nPython event loops run tasks.",
    ),
  });
  await expect(page.getByText(/Loaded “notes.md” as/)).toBeVisible();

  await page.getByRole("button", { name: /Select relevant context/ }).click();
  await expect(
    page.getByRole("region", { name: "Context Savings" }),
  ).toBeVisible();
  await expect(
    page.getByRole("region", { name: "Final Optimized Prompt" }),
  ).toContainText("USER QUERY");
});

const devLoginSkip = [
  Boolean(process.env.E2E_PRODUCTION),
  "The developer login is disabled in production builds (by design).",
] as const;

/** Developer login; the name "Admin" maps to admin@dev.local (ADMIN_EMAILS). */
async function signInAs(page: import("@playwright/test").Page, name: string) {
  await page.getByRole("link", { name: "Sign in" }).click();
  await expect(page).toHaveURL(/\/signin/);
  await page.getByPlaceholder("Your name").fill(name);
  await page
    .getByRole("button", { name: /Sign in without Google\/GitHub/ })
    .click();
  await expect(page).toHaveURL(/\/optimizer/);
  await expect(page.getByText(name, { exact: true })).toBeVisible();
}

test.describe("admin-only pages", () => {
  // Blocked pages answer 404, which the browser logs: expected here.
  test.use({ allowedConsoleErrors: [/status of 404/] });

  test("guests cannot see Overview or History", async ({ page, request }) => {
    await page.goto("/optimizer");
    const nav = page.getByRole("navigation", { name: "Workspace navigation" });
    await expect(
      nav.getByRole("link", { name: "Prompt Optimizer" }),
    ).toBeVisible();
    await expect(nav.getByRole("link", { name: "Overview" })).toHaveCount(0);
    await expect(nav.getByRole("link", { name: "History" })).toHaveCount(0);

    for (const route of ["/dashboard", "/history"]) {
      const response = await request.get(route);
      expect(response.status(), route).toBe(404);
      await page.goto(route);
      await expect(
        page.getByRole("heading", { name: "Page not found" }),
      ).toBeVisible();
    }
  });

  test("signed-in non-admins cannot see Overview or History", async ({
    page,
  }) => {
    test.skip(...devLoginSkip);
    await page.goto("/optimizer");
    await signInAs(page, "Ada Tester");
    const nav = page.getByRole("navigation", { name: "Workspace navigation" });
    await expect(nav.getByRole("link", { name: "History" })).toHaveCount(0);
    await page.goto("/history");
    await expect(
      page.getByRole("heading", { name: "Page not found" }),
    ).toBeVisible();
    await page.goto("/dashboard");
    await expect(
      page.getByRole("heading", { name: "Page not found" }),
    ).toBeVisible();
    // The 404 page has no account menu; sign out from the workspace.
    await page.goto("/optimizer");
    await page.getByRole("button", { name: "Sign out" }).click();
    await expect(page).toHaveURL(/\/$/);
  });

  test("admin: import guest runs, save to account, reuse, delete, sign out", async ({
    page,
  }) => {
    test.skip(...devLoginSkip);
    // A guest run first, so there is something to import.
    await page.goto("/optimizer");
    await page.getByRole("button", { name: analyze }).click();
    await expect(
      page.getByRole("region", { name: "Optimization results" }),
    ).toBeVisible();

    await signInAs(page, "Admin");
    const nav = page.getByRole("navigation", { name: "Workspace navigation" });
    await expect(nav.getByRole("link", { name: "Overview" })).toBeVisible();
    await nav.getByRole("link", { name: "History" }).click();
    await expect(page).toHaveURL(/\/history/);
    await expect(page.getByText("Saved to your account")).toBeVisible();
    await page.getByRole("button", { name: "Import to my account" }).click();
    await expect(
      page.getByRole("button", { name: "Import to my account" }),
    ).toHaveCount(0);
    const rows = page.locator(".history-table tbody tr");
    await expect(rows.first()).toBeVisible();
    const imported = await rows.count();

    // New runs go to the account, with text when opted in.
    await page.goto("/optimizer");
    await page.getByRole("checkbox", { name: /Save prompt text/ }).check();
    await page.getByRole("button", { name: analyze }).click();
    await expect(
      page.getByRole("region", { name: "Optimization results" }),
    ).toBeVisible();
    await page.goto("/history");
    await expect(rows).toHaveCount(imported + 1);

    // Delete one run.
    await rows
      .first()
      .getByRole("button", { name: /Delete run/ })
      .click();
    await expect(rows).toHaveCount(imported);

    // Reuse a saved prompt from the account.
    await page.goto("/optimizer");
    await page.getByRole("checkbox", { name: /Save prompt text/ }).check();
    await page.getByRole("button", { name: analyze }).click();
    await expect(
      page.getByRole("region", { name: "Optimization results" }),
    ).toBeVisible();
    await page.goto("/history");
    await page.getByText("View prompts").first().click();
    await page
      .getByRole("link", { name: "Reuse optimized prompt" })
      .first()
      .click();
    await expect(
      page.getByText("Loaded a prompt from your history."),
    ).toBeVisible();

    // Overview shows personal and server-wide statistics to the admin.
    await page.goto("/dashboard");
    await expect(
      page.getByRole("heading", { name: /All users on this server/ }),
    ).toBeVisible();
    await expect(page.locator(".stat-row dd").first()).not.toHaveText("0");

    await page.getByRole("button", { name: "Sign out" }).click();
    await expect(page).toHaveURL(/\/$/);
    await page.goto("/history");
    await expect(
      page.getByRole("heading", { name: "Page not found" }),
    ).toBeVisible();
  });
});

test.describe("production only", () => {
  // Visiting a missing page makes the browser log its 404 status: expected here.
  test.use({ allowedConsoleErrors: [/status of 404/] });

  test("production: security headers and a friendly 404 page", async ({
    page,
    request,
  }) => {
    test.skip(
      !process.env.E2E_PRODUCTION,
      "Security policy is production-only",
    );
    const response = await request.get("/optimizer");
    const headers = response.headers();
    expect(headers["content-security-policy"]).toContain(
      "frame-ancestors 'none'",
    );
    expect(headers["x-frame-options"]).toBe("DENY");
    expect(headers["x-content-type-options"]).toBe("nosniff");
    expect(headers["x-powered-by"]).toBeUndefined();

    // No sign-in button without real Google/GitHub sign-in configured.
    await page.goto("/optimizer");
    await expect(
      page.getByRole("button", { name: /Analyze & optimize/ }),
    ).toBeEnabled();
    await expect(page.getByRole("link", { name: "Sign in" })).toHaveCount(0);

    await page.goto("/this-page-does-not-exist");
    await expect(
      page.getByRole("heading", { name: "Page not found" }),
    ).toBeVisible();
  });
});

test("theme choice persists across reloads", async ({ page }) => {
  await page.goto("/optimizer");
  const toggle = page.getByRole("button", {
    name: /Switch to (dark|light) theme/,
  });
  const before = await page.evaluate(
    () => document.documentElement.dataset.theme ?? "",
  );
  await toggle.click();
  const after = await page.evaluate(
    () => document.documentElement.dataset.theme,
  );
  expect(after).not.toBe(before);
  await page.reload();
  await expect
    .poll(() => page.evaluate(() => document.documentElement.dataset.theme))
    .toBe(after);
});

test("pages fit a phone screen without horizontal scrolling", async ({
  page,
}) => {
  await page.setViewportSize({ width: 390, height: 844 });
  for (const route of ["/", "/optimizer", "/context", "/signin"]) {
    await page.goto(route);
    const overflow = await page.evaluate(
      () =>
        document.documentElement.scrollWidth -
        document.documentElement.clientWidth,
    );
    expect(overflow, `horizontal overflow on ${route}`).toBeLessThanOrEqual(1);
  }
});
