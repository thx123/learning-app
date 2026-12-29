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
  await expect(page.getByRole("navigation")).toContainText(/Guest [0-9a-f]{8}\. Deleted on \d+ \w+\./);
  await expect(page.getByRole("button", { name: "Sign out" })).toHaveCount(0);
  await checkLayout(page, { axe });

  // Change something, publish it, and see it as a learner.
  const title = page.getByLabel("Lesson title");
  await title.fill("Write a first email that is worth reading");
  await page.getByRole("button", { name: "Send for review" }).click();
  await expect(page.getByRole("heading", { name: "Changes since version 1" })).toBeVisible();
  await expect(page.getByText("In this demo, you are the reviewer too.")).toBeVisible();
  await page.getByRole("button", { name: "Approve and publish" }).click();
  await page.getByRole("link", { name: "See the course" }).click();
  await page.getByRole("link", { name: "Write a first email that is worth reading" }).first().click();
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

test("a link that doesn't exist leads nowhere", async ({ page }) => {
  expect((await page.goto("/try/nothing/"))?.status()).toBe(404);
});
