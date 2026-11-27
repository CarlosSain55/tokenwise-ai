import { test as base, expect } from "@playwright/test";

/**
 * Every test fails if the browser logs an error (hydration, runtime, network).
 * A test that *expects* a specific error (e.g. the 404 status of a missing page)
 * lists it with:  test.use({ allowedConsoleErrors: [/pattern/] })
 */
export const test = base.extend<{
  allowedConsoleErrors: RegExp[];
  consoleErrors: string[];
}>({
  allowedConsoleErrors: [[], { option: true }],
  consoleErrors: [
    async ({ page, allowedConsoleErrors }, use) => {
      const errors: string[] = [];
      const record = (text: string) => {
        if (!allowedConsoleErrors.some((pattern) => pattern.test(text))) {
          errors.push(text);
        }
      };
      page.on("console", (message) => {
        if (message.type() === "error") record(message.text());
      });
      page.on("pageerror", (error) => record(error.message));
      await use(errors);
      expect(errors, `Browser console errors:\n${errors.join("\n")}`).toEqual(
        [],
      );
    },
    { auto: true },
  ],
});

export { expect };
