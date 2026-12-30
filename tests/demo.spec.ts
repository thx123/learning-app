// Someone opens a link that they were sent, and tries the studio without an account.
import { randomUUID } from "node:crypto";
import { expect, test } from "@playwright/test";
import { checkLayout, runInApi, standing } from "./helpers";

test.skip(!!process.env.APP_URL, "Would make a link and guests in a deployed copy");

const makeLink = (name: string, ...options: string[]) =>
  new URL(runInApi("-m", "learning_api.demo", "add", name, ...options).split("\n")[0]!).pathname;

test("a guest tries the studio, and nobody else sees it", async ({ page, browser, browserName }) => {
  const axe = browserName !== "firefox"; // As in courses.spec.ts.
  const name = `Harbor Lane ${randomUUID()}`;
  const link = makeLink(name, "--guests", "2");
  await page.goto(link);
  await checkLayout(page, { axe });
  await page.getByRole("button", { name: "Start" }).click();
  await expect(page.getByRole("heading", { level: 1, name: "Open source at work" })).toBeVisible();
  await expect(page.getByRole("navigation")).toContainText(/Demo guest\. Your work is kept until \d+ \w+\./);
  await expect(page.getByRole("button", { name: "Sign out" })).toHaveCount(0);
  await checkLayout(page, { axe });

  // Nothing has changed yet, so the main button is the one for AI.
  await expect(standing(page)).toContainText("Published. Learners see version 1.");
  const review = page.getByRole("button", { name: "Review changes" });
  const ai = page.getByRole("link", { name: "Draft a lesson with AI" });
  await expect(review).toHaveCount(0);
  await expect(ai).not.toHaveClass(/quiet/);
  await expect(ai).toBeInViewport();
  await ai.click();
  await expect(page.getByRole("heading", { level: 1, name: "Draft a lesson with AI" })).toBeVisible();
  const size = page.viewportSize()!;
  await page.setViewportSize(size.width < 500 ? { width: 390, height: 844 } : size); // A whole phone screen.
  await expect(page.getByRole("button", { name: "Draft a lesson" })).toBeInViewport({ ratio: 1 }); // Without scrolling.
  await page.setViewportSize(size);
  await page.getByRole("link", { name: "Back to Open source at work" }).click();

  // Change something, publish it, and see it as a learner.
  await page.getByRole("link", { name: "Edit Choose a package that will last" }).click();
  await page.getByLabel("Lesson title").fill("Choose a package that you can rely on");
  await page.getByRole("button", { name: "Done" }).click();
  await expect(standing(page)).toContainText(
    "You changed “Choose a package that you can rely on”. Learners still see version 1.",
  );
  await expect(review).toBeInViewport(); // Without scrolling, and before AI has drafted anything.
  await expect(review).not.toHaveClass("quiet");
  await expect(ai).toHaveClass(/quiet/);
  await review.click();
  await expect(page.getByRole("heading", { name: "Changes since version 1" })).toBeVisible();
  await expect(page.getByText("Usually, another person reviews and approves your changes.")).toBeVisible();
  const temporal = page.getByRole("link", { name: "See it in Temporal" });
  const workflow = `http://temporal.example.com/namespaces/default/workflows/review%2F${page.url().match(/-(\w+)\/2\/$/)![1]}%2F2`;
  await expect(temporal).toHaveAttribute("href", workflow);
  await page.getByRole("button", { name: "Approve and publish" }).click();
  await expect(page.getByText("A Temporal workflow waited for this decision.")).toBeVisible();
  await expect(temporal).toHaveAttribute("href", workflow);
  await page.getByRole("link", { name: "Try the changed lesson" }).click();
  await expect(page.getByRole("heading", { level: 1, name: "Choose a package that you can rely on" })).toBeVisible();
  await page.getByLabel("The one with regular releases and answered bug reports").check();
  await page.getByRole("button", { name: "Check" }).first().click();
  await expect(page.getByText("When you hit a problem, someone is there to fix it.")).toBeVisible();
  const lesson = page.url();

  // The link leads back, and doesn't take another place.
  await page.goto(link);
  await page.getByRole("link", { name: "Go on where you were" }).click();
  await expect(page.getByRole("link", { name: "Open source at work" })).toHaveCount(1);

  const stranger = await browser.newPage();
  expect((await stranger.goto(lesson))?.status()).toBe(404);
  await stranger.goto(link);
  await stranger.getByRole("button", { name: "Start" }).click();
  await expect(stranger.getByRole("link", { name: "Edit Choose a package that will last" })).toBeVisible();
  await stranger.close();

  // Both places are taken.
  const late = await browser.newPage();
  await late.goto(link);
  await expect(late.getByText("This link has ended.")).toBeVisible();
  await late.close();

  runInApi("-m", "learning_api.demo", "stop", name);
  await page.goto("/studio/");
  await expect(page).toHaveURL(/\/sign-in\//);
});

test("a guest adds a lesson from AI, and the course's page says what to do next", async ({ page, browserName }) => {
  await page.goto(makeLink(`Harbor Lane ${randomUUID()}`));
  await page.getByRole("button", { name: "Start" }).click();
  await page.getByRole("link", { name: "Draft a lesson with AI" }).click();
  await page.getByRole("button", { name: "Draft a lesson" }).click();
  await expect(page.getByRole("heading", { name: "AI is about to start" })).toBeVisible();
  runInApi("tests/draft_now.py", new URL(page.url()).pathname.split("/").at(-2)!);
  await page.getByRole("button", { name: "Add to the course" }).click();

  const title = "Check the license before you use a package";
  await expect(standing(page)).toContainText(`You added “${title}”. Learners still see version 1.`);
  await expect(page.getByRole("button", { name: "Review changes" })).toBeInViewport();
  const lessons = page.locator(".outline > li");
  await expect(lessons.filter({ hasText: title }).getByText("New", { exact: true })).toBeVisible();
  await expect(lessons.first().locator(".tag")).toHaveCount(0);
  await checkLayout(page, { axe: browserName !== "firefox" }); // As in courses.spec.ts.
  await page.getByRole("button", { name: "Review changes" }).click();
  await expect(page.getByRole("button", { name: "Approve and publish" })).toBeVisible();
});

test("the bar with the button doesn't cover the field that someone tabs to", async ({ page }) => {
  await page.goto(makeLink(`Harbor Lane ${randomUUID()}`));
  await page.getByRole("button", { name: "Start" }).click();
  await page.getByRole("link", { name: "Edit Choose a package" }).click();
  const field = page.getByLabel("Why it is right or wrong").first();
  await field.evaluate(element => scrollBy(0, element.getBoundingClientRect().top - innerHeight - 5)); // Just below the window.
  await page.getByLabel("Choice", { exact: true }).first().evaluate(element => element.focus({ preventScroll: true }));
  await page.keyboard.press("Tab");
  await expect(field).toBeFocused();
  const bar = (await page.locator(".save").boundingBox())!;
  const focused = (await field.boundingBox())!;
  expect(focused.y + focused.height).toBeLessThanOrEqual(bar.y);
});

test("a guest answers each question once, and has finished the course", async ({ page, browserName }) => {
  await page.goto(makeLink(`Harbor Lane ${randomUUID()}`));
  await page.getByRole("button", { name: "Start" }).click();
  await page.getByRole("link", { name: "See the course" }).click();
  const lesson = page.getByRole("listitem").first();
  await expect(lesson).toContainText("0 of 2 solved");
  await lesson.getByRole("link").click();
  for (const text of ["The one with regular releases and answered bug reports", "Write the six lines yourself"]) {
    const exercise = page.locator("form.exercise").filter({ has: page.getByLabel(text) });
    await exercise.getByLabel(text).check();
    await exercise.getByRole("button", { name: "Check" }).click();
    await expect(exercise.getByRole("status")).toContainText("Right.");
  }
  await expect(page.getByText("You solved every question in this lesson.")).toBeVisible();
  await checkLayout(page, { axe: browserName !== "firefox" }); // As in courses.spec.ts.
  await page.getByRole("link", { name: "Back to all lessons" }).click();
  await expect(lesson).toContainText("Done");
  const finished = page.getByRole("region", { name: "Congratulations!" });
  await expect(finished).toContainText("You finished the course.");
  await checkLayout(page, { axe: browserName !== "firefox" }); // As in courses.spec.ts.

  await finished.getByRole("link", { name: "Back to the studio" }).click();
  await expect(page.getByRole("heading", { level: 1, name: "Studio" })).toBeVisible();
});

test("a guest can start over with a new course", async ({ page, browserName }) => {
  const link = makeLink(`Harbor Lane ${randomUUID()}`, "--guests", "2");
  await page.goto(link);
  await page.getByRole("button", { name: "Start" }).click();
  const heading = page.getByRole("heading", { level: 1, name: "Open source at work" });
  await expect(heading).toBeVisible();
  const first = page.url();

  await page.goto(link);
  await checkLayout(page, { axe: browserName !== "firefox" }); // As in courses.spec.ts.
  await page.getByRole("button", { name: "Start over with a new course" }).click();
  await expect(heading).toBeVisible();
  await expect(page).not.toHaveURL(first);
  expect((await page.goto(first))?.status()).toBe(404);

  // Both places are taken, so all that is left is to go on.
  await page.goto(link);
  await expect(page.getByRole("link", { name: "Go on where you were" })).toBeVisible();
  await expect(page.getByRole("button", { name: "Start over with a new course" })).toHaveCount(0);
});

test("a link that doesn't exist leads to the home page, which offers one that does", async ({ page, browserName }) => {
  expect((await page.goto("/try/nothing/"))?.status()).toBe(404);
  await checkLayout(page, { axe: browserName !== "firefox" }); // As in courses.spec.ts.
  await page.getByRole("link", { name: "Go to the home page" }).click();
  await expect(page.getByRole("link", { name: "Try the studio" })).toHaveAttribute("href", "/try/example/");
});
