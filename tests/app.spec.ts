// A guest's first visit, from the home page into Python Lab.
import { AxeBuilder } from "@axe-core/playwright";
import { test as base, expect } from "@playwright/test";

// Every test also fails if a page reports a script error or a file is missing.
const test = base.extend({
  page: async ({ page }, runTest) => {
    const problems: string[] = [];
    page.on("pageerror", error => problems.push(error.message));
    page.on("console", message => {
      if (message.type() === "error") problems.push(message.text());
    });
    page.on("response", response => {
      if (response.status() >= 400) problems.push(`${response.status()} ${response.url()}`);
    });
    await runTest(page);
    expect(problems).toEqual([]);
  },
});

test("a guest can miss an exercise, solve it, go on to the lab, and come back", async ({ page }) => {
  await page.goto("/");
  const check = page.getByRole("button", { name: "Check" });
  await expect(check).toBeDisabled();

  await page.getByRole("radio", { name: "[0, 0, 30, 40]", exact: true }).check();
  await check.click();
  await expect(page.getByRole("status")).toContainText("Not quite.");

  await page.getByRole("radio", { name: "[30, 40]", exact: true }).check();
  await expect(page.getByRole("status")).toBeEmpty();
  await check.click();
  await expect(page.getByRole("status")).toContainText("Right.");

  await page.getByRole("link", { name: "Try a variation in Python Lab" }).click();
  await expect(page).toHaveURL(/\/python\/#practice\/read-comprehension\/2$/);
  await expect(page.locator("#view h2").first()).toHaveText("Filter or choose?");

  await page.getByRole("link", { name: "Learning App" }).click();
  await expect(page.getByRole("heading", { level: 1, name: "Learning App" })).toBeVisible();
});

test("the home page leads to the lab, where each tab opens", async ({ page }) => {
  await page.goto("/");
  await page.getByRole("link", { name: "Open Python Lab" }).click();
  const tabs = page.getByRole("navigation", { name: "Views" });
  await expect(tabs.getByRole("link", { name: "Learn" })).toHaveAttribute("aria-current", "page");
  for (const [name, title] of [
    ["Review", "Review"],
    ["Practice", "Practice"],
    ["Test", "Test yourself"],
  ] as const) {
    await tabs.getByRole("link", { name }).click();
    await expect(tabs.getByRole("link", { name })).toHaveAttribute("aria-current", "page");
    await expect(page.locator("#view h2").first()).toHaveText(title);
  }
});

test("/python without the slash still finds the lab's files", async ({ page }) => {
  await page.goto("/python");
  await expect(page).toHaveURL(/\/python\/(#.*)?$/);
  await expect(page.locator("#view h2").first()).toBeVisible();
});

test("Python runs in the lab, and progress survives a reload", async ({ page }) => {
  test.setTimeout(120_000);
  await page.goto("/python/#playground");
  await page.getByRole("textbox", { name: "Python code" }).fill("print(6 * 7)");
  await page.getByRole("button", { name: "Run", exact: true }).click();
  await expect(page.getByLabel("Output", { exact: true })).toContainText("42", { timeout: 90_000 });
  await page.reload();
  await expect(page.getByRole("textbox", { name: "Python code" })).toHaveValue(/6 \* 7/);
});

for (const colorScheme of ["light", "dark"] as const) {
  test(`the home page is accessible and fits in ${colorScheme} mode`, async ({ page }) => {
    await page.emulateMedia({ colorScheme });
    await page.goto("/");
    expect((await new AxeBuilder({ page }).analyze()).violations).toEqual([]);
    await page.getByRole("radio", { name: "[30, 40]", exact: true }).check();
    await page.getByRole("button", { name: "Check" }).click();
    await expect(page.getByRole("status")).toContainText("Right.");
    expect((await new AxeBuilder({ page }).analyze()).violations).toEqual([]);
    const overflow = await page.evaluate(() => document.documentElement.scrollWidth - innerWidth);
    expect(overflow).toBeLessThanOrEqual(0);
  });
}
