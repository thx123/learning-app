// Someone opens a link that they were sent, and tries the studio without an account.
import { randomUUID } from "node:crypto";
import { expect, test } from "@playwright/test";
import { checkLayout, runInApi } from "./helpers";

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
  await expect(page.getByRole("heading", { level: 1, name: "AI for sales" })).toBeVisible();
  await expect(page.getByRole("navigation")).toContainText(/Demo guest\. Your work is kept until \d+ \w+\./);
  await expect(page.getByRole("button", { name: "Sign out" })).toHaveCount(0);
  await checkLayout(page, { axe });

  // Nothing has changed yet, so the page only offers AI.
  const nextStep = page.getByRole("region", { name: "Let AI draft a lesson" });
  const send = page.getByRole("button", { name: "Send for review" });
  await expect(send).toHaveCount(0);
  await nextStep.getByRole("link", { name: "Draft a lesson with AI" }).click();
  await expect(page.getByRole("heading", { level: 1, name: "Draft a lesson with AI" })).toBeVisible();
  const size = page.viewportSize()!;
  await page.setViewportSize(size.width < 500 ? { width: 390, height: 844 } : size); // A whole phone screen.
  await expect(page.getByRole("button", { name: "Draft a lesson" })).toBeInViewport({ ratio: 1 }); // Without scrolling.
  await page.setViewportSize(size);
  await page.getByRole("link", { name: "Back to AI for sales" }).click();

  // Change something, publish it, and see it as a learner.
  const title = page.getByLabel("Lesson title");
  await title.fill("Write a first email that is worth reading");
  await expect(send).toBeInViewport(); // Without scrolling, and before AI has drafted anything.
  await expect(send).not.toHaveClass("quiet");
  await send.click();
  await expect(page.getByRole("heading", { name: "Changes since version 1" })).toBeVisible();
  await expect(page.getByText("In this demo, you are the reviewer too.")).toBeVisible();
  await page.getByRole("button", { name: "Approve and publish" }).click();
  await page.getByRole("link", { name: "Try the changed lesson" }).click();
  await expect(page.getByRole("heading", { level: 1, name: "Write a first email that is worth reading" })).toBeVisible();
  await page.getByLabel("Check it, and cut it if you can't confirm it").check();
  await page.getByRole("button", { name: "Check" }).first().click();
  await expect(page.getByText("You sign the email, so every fact in it is yours.")).toBeVisible();
  const lesson = page.url();

  // The link leads back, and doesn't take another place.
  await page.goto(link);
  await page.getByRole("link", { name: "Go on where you were" }).click();
  await expect(page.getByRole("link", { name: "AI for sales" })).toHaveCount(1);

  const stranger = await browser.newPage();
  expect((await stranger.goto(lesson))?.status()).toBe(404);
  await stranger.goto(link);
  await stranger.getByRole("button", { name: "Start" }).click();
  await expect(stranger.getByLabel("Lesson title")).toHaveValue("Write a first email that gets a reply");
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

test("the bar with the buttons doesn't cover what someone just clicked", async ({ page }) => {
  await page.goto(makeLink(`Harbor Lane ${randomUUID()}`));
  await page.getByRole("button", { name: "Start" }).click();
  const choice = page.getByLabel("Right answer").first();
  await choice.evaluate(element => scrollBy(0, element.getBoundingClientRect().bottom - innerHeight + 5));
  const { x, y, width, height } = (await choice.boundingBox())!;
  await page.mouse.click(x + width / 2, y + height / 2); // Without scrolling first, as click() would.
  await expect(page.getByRole("button", { name: "Send for review" })).toBeVisible();
  const bar = (await page.locator(".save").boundingBox())!;
  const clicked = (await choice.boundingBox())!;
  expect(clicked.y + clicked.height).toBeLessThanOrEqual(bar.y);
});

test("a guest finishes a lesson, and skips to its reviews instead of waiting", async ({ page, browserName }) => {
  const axe = browserName !== "firefox"; // As in courses.spec.ts.
  await page.goto(makeLink(`Harbor Lane ${randomUUID()}`));
  await page.getByRole("button", { name: "Start" }).click();
  await page.getByRole("link", { name: "See the course" }).click();
  const lesson = page.getByRole("listitem").first();
  const skip = page.getByRole("button", { name: "Skip to the next review" });
  await expect(lesson).toContainText("0 of 2 solved");
  await expect(skip).toHaveCount(0);
  await lesson.getByRole("link").click();

  const answers = ["Check it, and cut it if you can't confirm it", "Who looks after onboarding on your team?"];
  async function solve(texts: string[]) {
    for (const text of texts) {
      const exercise = page.locator("form.exercise").filter({ has: page.getByLabel(text) });
      await exercise.getByLabel(text).check();
      await exercise.getByRole("button", { name: "Check" }).click();
      await expect(exercise.getByRole("status")).toContainText("Right.");
    }
  }
  await solve(answers.slice(0, 1));
  await page.getByRole("link", { name: "AI for sales" }).click();
  await expect(lesson).toContainText("1 of 2 solved");
  await expect(skip).toBeVisible(); // Even before the lesson is finished.
  await lesson.getByRole("link").click();
  await solve(answers.slice(1));
  await page.getByRole("link", { name: "AI for sales" }).click();
  await expect(lesson).toContainText("Done, 33% mastered");
  await expect(page.getByText("The next review is in 16 hours.")).toBeVisible();
  await checkLayout(page, { axe });

  for (const progress of ["Done, 67% mastered", "Mastered"]) {
    await skip.click();
    await expect(page.getByRole("heading", { level: 1, name: "Review" })).toBeVisible();
    await solve(answers);
    await page.getByRole("link", { name: "Back to the course" }).click();
    await expect(lesson).toContainText(progress);
  }
  await page.goto(`${page.url()}review/`);
  await expect(page.getByText("Nothing to review now. The next question comes back in 7 days.")).toBeVisible();
  await checkLayout(page, { axe });
  await skip.click();
  await expect(page.locator("form.exercise")).toHaveCount(2);
});

test("a link that doesn't exist leads to the home page, which offers one that does", async ({ page, browserName }) => {
  expect((await page.goto("/try/nothing/"))?.status()).toBe(404);
  await checkLayout(page, { axe: browserName !== "firefox" }); // As in courses.spec.ts.
  await page.getByRole("link", { name: "Go to the home page" }).click();
  await expect(page.getByRole("link", { name: "Try the studio" })).toHaveAttribute("href", "/try/example/");
});
