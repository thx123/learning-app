// A learner reads a lesson, makes an account and answers. Needs the API and its database.
import { randomUUID } from "node:crypto";
import { AxeBuilder } from "@axe-core/playwright";
import { expect, test, type Page } from "@playwright/test";

test.skip(!!process.env.APP_URL, "Would make accounts in a deployed copy");

const COURSE = "/courses/ai-at-work/";
const LESSON = `${COURSE}choose-the-task/`;
const PASSWORD = "correct horse battery";

async function signUp(page: Page) {
  const email = `${randomUUID()}@example.com`;
  // The sign-in page has the same fields, so wait until it is gone.
  await expect(page.getByRole("heading", { name: "Create an account" })).toBeVisible();
  await page.getByLabel("Email").fill(email);
  await page.getByLabel("Password").fill(PASSWORD);
  await page.getByRole("button", { name: "Create account" }).click();
  await expect(page.getByRole("button", { name: "Sign out" })).toBeVisible();
  return email;
}

const choose = (page: Page, text: string | RegExp) => page.getByRole("radio", { name: text }).check();

test("a guest reads, makes an account, and returns to the same lesson to answer", async ({ page }) => {
  await page.goto("/");
  await page.getByRole("link", { name: "See the lessons" }).click();
  await page.getByRole("link", { name: "Choose the right task" }).click();
  await expect(page.getByRole("table")).toBeVisible();
  await expect(page.getByRole("radio").first()).toBeDisabled();

  await page.getByRole("main").getByRole("link", { name: "Sign in" }).click();
  await page.getByRole("link", { name: "Create an account" }).click();
  await signUp(page);
  await expect(page).toHaveURL(new RegExp(`${LESSON}$`));

  const first = page.locator("form.exercise").first();
  const check = first.getByRole("button", { name: "Check" });
  await expect(check).toBeDisabled();
  await choose(page, /Decide which of two job candidates/);
  await check.click();
  await expect(first.getByRole("status")).toContainText("Not quite.");
  await choose(page, /Turn your own project notes/);
  await expect(first.getByRole("status")).toBeEmpty();
  await check.click();
  await expect(first.getByRole("status")).toContainText("Right.");

  await page.getByRole("link", { name: "AI skills for work" }).click();
  await expect(page.getByRole("listitem").first()).toContainText("1 of 3 solved");
});

test("progress is still there after signing out and in again", async ({ page }) => {
  await page.goto(`/sign-up/?next=${LESSON}`);
  const email = await signUp(page);
  for (const [index, right] of [/Turn your own project notes/, /^Very little/, /^Let AI draft it/].entries()) {
    const exercise = page.locator("form.exercise").nth(index);
    await choose(page, right);
    await exercise.getByRole("button", { name: "Check" }).click();
    await expect(exercise.getByRole("status")).toContainText("Right.");
  }

  await page.getByRole("button", { name: "Sign out" }).click();
  await expect(page.getByRole("listitem").first()).toContainText("0 of 3 solved");
  await page.getByRole("link", { name: "Sign in" }).click();

  await page.getByLabel("Email").fill(email);
  await page.getByLabel("Password").fill("not the password");
  await page.getByRole("button", { name: "Sign in" }).click();
  await expect(page.getByText("The email or password is wrong.")).toBeVisible();
  await expect(page.getByLabel("Email")).toHaveValue(email);

  await page.getByLabel("Password").fill(PASSWORD);
  await page.getByRole("button", { name: "Sign in" }).click();
  await expect(page.getByRole("listitem").first()).toContainText("Done");
});

test("scripts can't read the sign-in, and losing it leads to the sign-in page", async ({ page, context }) => {
  await page.goto(`/sign-up/?next=${LESSON}`);
  await signUp(page);
  expect((await context.cookies()).find(cookie => cookie.name === "session")?.httpOnly).toBe(true);
  expect(await page.evaluate(() => document.cookie)).not.toContain("session");

  await context.clearCookies();
  await choose(page, /^Very little/);
  await page.locator("form.exercise").nth(1).getByRole("button", { name: "Check" }).click();
  await expect(page).toHaveURL(/\/sign-in\/\?next=/);
});

test("a course or lesson that doesn't exist is not found", async ({ page }) => {
  for (const path of ["/courses/none/", `${COURSE}none/`]) {
    expect((await page.goto(path))?.status()).toBe(404);
  }
});

async function checkLayout(page: Page) {
  await expect(page).toHaveTitle(/Learning App/); // It can arrive just after the page.
  expect((await new AxeBuilder({ page }).analyze()).violations).toEqual([]);
  const overflow = await page.evaluate(() => document.documentElement.scrollWidth - innerWidth);
  expect(overflow, page.url()).toBeLessThanOrEqual(0);
}

for (const colorScheme of ["light", "dark"] as const) {
  test(`the course pages are accessible and fit in ${colorScheme} mode`, async ({ page, browserName }) => {
    await page.emulateMedia({ colorScheme });
    await page.goto(`/sign-up/?next=${LESSON}`);
    await signUp(page);
    for (const path of ["/sign-in/", "/sign-up/", COURSE, LESSON]) {
      await page.goto(path);
      await checkLayout(page);
    }
    // Playwright's Firefox 159 crashes when axe and an answer meet on one page. Without axe it is fine,
    // as the tests above show. Try again after an update; the other browsers check this state.
    if (browserName === "firefox") return;
    await choose(page, /Decide which of two job candidates/);
    await page.getByRole("button", { name: "Check" }).first().click();
    await expect(page.getByText("Not quite.")).toBeVisible();
    await checkLayout(page);
  });
}
