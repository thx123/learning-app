// A learner reads a lesson, makes an account and answers. Needs the API and its database.
import { execFileSync } from "node:child_process";
import { expect, test, type Page } from "@playwright/test";
import { checkLayout, PASSWORD, signUp } from "./helpers";

test.skip(!!process.env.APP_URL, "Would make accounts in a deployed copy");

const COURSE = "/courses/ai-at-work/";
const LESSON = `${COURSE}choose-the-task/`;

// The API works out what is due from the time of each answer.
function wait(email: string, days: number) {
  execFileSync("uv", ["run", "--directory", "api", "--locked", "python", "tests/move_back.py", email, String(days)], {
    env: { ...process.env, DATABASE_URL: process.env.BROWSER_DATABASE_URL },
  });
}

const RIGHT = [/Turn your own project notes/, /^Very little/, /^Let AI draft it/];

async function solveFirstLesson(page: Page) {
  for (const right of RIGHT) {
    const exercise = page.locator("form.exercise").filter({ has: page.getByRole("radio", { name: right }) });
    await choose(page, right);
    await exercise.getByRole("button", { name: "Check" }).click();
    await expect(exercise.getByRole("status")).toContainText("Right.");
  }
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
  const congratulations = page.getByRole("heading", { name: "Congratulations!" });
  await choose(page, /Decide which of two job candidates/);
  await check.click();
  await expect(first.getByRole("status")).toContainText("Not quite.");
  await choose(page, /Turn your own project notes/);
  await expect(first.getByRole("status")).toBeEmpty();
  await check.click();
  await expect(first.getByRole("status")).toContainText("Right.");

  await expect(congratulations).toHaveCount(0);

  await page.getByRole("link", { name: "AI skills for work" }).click();
  await expect(page.getByRole("listitem").first()).toContainText("1 of 3 solved");

  // What was solved on an earlier visit counts too, and nobody is congratulated twice.
  await page.goto(LESSON);
  for (const right of RIGHT.slice(1)) {
    await expect(congratulations).toHaveCount(0);
    const exercise = page.locator("form.exercise").filter({ has: page.getByRole("radio", { name: right }) });
    await choose(page, right);
    await exercise.getByRole("button", { name: "Check" }).click();
    await expect(exercise.getByRole("status")).toContainText("Right.");
  }
  await expect(congratulations).toBeVisible();
  await page.reload();
  await expect(page.getByText("You solved this before.")).toHaveCount(3);
  await expect(congratulations).toHaveCount(0);
});

test("progress is still there after signing out and in again", async ({ page }) => {
  await page.goto(`/sign-up/?next=${LESSON}`);
  const email = await signUp(page);
  await solveFirstLesson(page);

  await page.getByRole("button", { name: "Sign out" }).click();
  await expect(page.getByRole("listitem").first()).toContainText("0 of 3 solved");
  await page.getByRole("link", { name: "Sign in" }).click();

  await page.getByLabel("Email").fill(email);
  await page.getByLabel("Password", { exact: true }).fill("not the password");
  await page.getByRole("button", { name: "Sign in" }).click();
  await expect(page.getByText("The email or password is wrong.")).toBeVisible();
  await expect(page.getByLabel("Email")).toHaveValue(email);

  await page.getByLabel("Password", { exact: true }).fill(PASSWORD);
  await page.getByRole("button", { name: "Sign in" }).click();
  await expect(page.getByRole("listitem").first()).toContainText("Done, 33% mastered");
});

test("what is due comes back for review until the lesson is mastered", async ({ page }) => {
  await page.goto(`/sign-up/?next=${COURSE}`);
  const email = await signUp(page);
  const next = page.getByRole("region", { name: "What to do next" });
  await next.getByRole("link", { name: "Choose the right task" }).click();
  await solveFirstLesson(page);

  await page.goto(COURSE);
  await expect(next.getByRole("link", { name: "Brief it like a new colleague" })).toBeVisible();
  await page.goto(`${COURSE}review/`);
  await expect(page.getByText("Nothing to review now. The next question comes back in 16 hours.")).toBeVisible();

  for (const [days, progress] of [
    [1, "Done, 67% mastered"],
    [3, "Mastered"],
  ] as const) {
    wait(email, days);
    await page.goto(COURSE);
    await expect(next).toContainText("3 questions are due for review.");
    await next.getByRole("link", { name: "Start the review" }).click();
    await expect(page.getByRole("heading", { name: "Review" })).toBeVisible();
    await solveFirstLesson(page);
    await page.getByRole("link", { name: "Back to the course" }).click();
    await expect(page.getByRole("listitem").first()).toContainText(progress);
    await expect(next.getByRole("link", { name: "Brief it like a new colleague" })).toBeVisible();
  }
});

test("a password can be shown, and is hidden again when it is sent", async ({ page }) => {
  await page.goto("/sign-in/");
  const password = page.getByLabel("Password", { exact: true });
  const show = page.getByLabel("Show password");
  await page.getByLabel("Email").fill("nobody@example.com");
  await password.fill("not the password");
  await expect(password).toHaveAttribute("type", "password");
  await show.check();
  await expect(password).toHaveAttribute("type", "text");
  await expect(password).toHaveValue("not the password");
  await page.getByRole("button", { name: "Sign in" }).click();
  await expect(page.getByText("The email or password is wrong.")).toBeVisible();
  await expect(password).toHaveAttribute("type", "password");
  await expect(show).not.toBeChecked();
});

test("a guest who opens the review signs in first", async ({ page }) => {
  await page.goto(`${COURSE}review/`);
  await expect(page).toHaveURL(/\/sign-in\/\?next=.*review/);
});

test("an answer isn't saved for someone who signed in later in another tab", async ({ page, context }) => {
  await page.goto(`/sign-up/?next=${LESSON}`);
  await signUp(page);
  const other = await context.newPage();
  await other.goto(COURSE);
  await other.getByRole("button", { name: "Sign out" }).click();
  await expect(other.getByRole("link", { name: "Sign in" })).toBeVisible();
  await other.goto(`/sign-up/?next=${COURSE}`);
  await signUp(other);

  await choose(page, /Turn your own project notes/);
  await page.getByRole("button", { name: "Check" }).first().click();
  await expect(page.getByText("Someone else is signed in now.")).toBeVisible();
  await other.reload();
  await expect(other.getByRole("listitem").first()).toContainText("0 of 3 solved");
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

for (const colorScheme of ["light", "dark"] as const) {
  test(`the course pages are accessible and fit in ${colorScheme} mode`, async ({ page, browserName }) => {
    await page.emulateMedia({ colorScheme });
    await page.goto(`/sign-up/?next=${LESSON}`);
    const email = await signUp(page);
    await solveFirstLesson(page);
    wait(email, 1);
    for (const path of ["/sign-in/", "/sign-up/", COURSE, `${COURSE}review/`, LESSON]) {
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
