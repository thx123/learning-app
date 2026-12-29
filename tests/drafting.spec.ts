// AI drafts a lesson from a source, and an editor decides what goes into the course. The answers
// are prepared, so nothing goes to an AI service.
import { expect, test, type Page } from "@playwright/test";
import { checkLayout, openStudio, runInApi, SAVED } from "./helpers";

test.skip(!!process.env.APP_URL, "Would make accounts and courses in a deployed copy");

const state = (page: Page) => page.getByRole("heading", { level: 2 }).first();

// What the workflow does while the page waits.
const work = (page: Page) => runInApi("tests/draft_now.py", new URL(page.url()).pathname.split("/").at(-2)!);

async function askForLesson(page: Page) {
  await openStudio(page);
  await page.getByLabel("Title of a new course").fill("AI for sales");
  await page.getByRole("button", { name: "Create" }).click();
  await page.getByRole("link", { name: "Draft a lesson with AI" }).click();
  await expect(page.getByText("isn't connected to an AI service")).toBeVisible();
  await page.getByRole("button", { name: "Draft a lesson" }).click();
  await expect(state(page)).toHaveText("AI is about to start");
}

test("AI drafts a lesson, and the editor keeps what the source supports", async ({ page }) => {
  await askForLesson(page);
  const temporal = page.getByRole("link", { name: "See it in Temporal" });
  await expect(page.getByText("A Temporal workflow runs the writing and the checks.")).toBeVisible();
  await expect(temporal).toHaveCount(0); // There may be no workflow to open yet.
  work(page);
  await expect(state(page)).toHaveText("Ready for you to check"); // Without a reload.
  await expect(temporal).toHaveAttribute(
    "href",
    `http://temporal.example.com/namespaces/default/workflows/draft%2F${new URL(page.url()).pathname.split("/").at(-2)}`,
  );
  await expect(page.getByRole("list", { name: "What happened" }).getByRole("listitem")).toContainText([
    "Wrote: 10 sentences and 2 questions.",
    "Checked it against the source: 4 problems.",
    "Rewrote it to fix that: 9 sentences and 2 questions.",
    "Checked it against the source: 1 problem.",
  ]);
  await page.locator("summary", { hasText: "What it found" }).first().click();
  await expect(page.getByText("“Teams that prepare this way win 30% more deals.”")).toBeVisible();
  const flagged = page.getByRole("checkbox", { name: "Customers can tell when you have prepared." });
  await expect(flagged).not.toBeChecked();
  await expect(page.getByText("Check this: This states a fact that the source doesn't mention.")).toBeVisible();
  await expect(page.getByText("1 sentence isn't in the source.")).toBeVisible();
  await page.getByRole("link", { name: "Go to the sentence" }).click();
  const unsourced = page.getByRole("listitem").filter({ has: flagged });
  await expect(unsourced).toBeFocused();
  await expect(unsourced).toBeInViewport();
  await expect(unsourced).toContainText("Not in the source.");
  await page.getByRole("checkbox", { name: /^Ask for the line behind each point/ }).uncheck();

  await page.getByRole("button", { name: "Add to the course" }).click();
  await expect(page.getByLabel("Lesson title")).toHaveValue("Prepare for a customer call in ten minutes");
  const text = page.getByLabel("Lesson text");
  await expect(text).toHaveValue(/## Open with one question\n\nStart the call with the question/);
  await expect(text).not.toHaveValue(/Customers can tell|Ask for the line/);
  await expect(page.getByRole("group", { name: /^Question/ })).toHaveCount(2);
  await expect(page.getByRole("list", { name: "Lessons from AI" })).toHaveCount(0);
});

test("the editor asks for a change, and can discard the lesson", async ({ page }) => {
  await askForLesson(page);
  const lesson = page.url();
  await page.getByRole("link", { name: "Back to AI for sales" }).click();
  const list = page.getByRole("list", { name: "Lessons from AI" });
  await expect(list).toContainText("AI is about to start");
  await page.getByLabel("Course summary").fill("Sell without making things up.");
  runInApi("tests/draft_now.py", new URL(lesson).pathname.split("/").at(-2)!);
  await expect(list).toContainText("Ready for you to check"); // Without a reload.
  await expect(page.getByLabel("Course summary")).toHaveValue("Sell without making things up.");
  await expect(page.locator(".save").getByRole("status")).toHaveText(SAVED);
  await page.goto(lesson);
  await page.getByRole("button", { name: "Ask AI to change it" }).click();
  await expect(page.getByText("You asked for: “Make it shorter")).toBeVisible();
  await expect(page.getByRole("link", { name: "See it in Temporal" })).toBeVisible(); // It exists by now.
  work(page);
  await expect(page.getByText("The checks found nothing wrong.")).toBeVisible();
  await expect(page.getByRole("link", { name: /^Go to the/ })).toHaveCount(0); // Every sentence has a source.
  await expect(page.getByRole("checkbox", { name: /price list marked confidential/ })).toBeChecked();

  await page.getByRole("link", { name: "Back to AI for sales" }).click();
  await page.getByRole("link", { name: "Prepare for a customer call" }).click();
  page.on("dialog", dialog => dialog.accept());
  await page.getByRole("button", { name: "Discard" }).click();
  await expect(state(page)).toHaveText("Discarded");
});

test("the example is shown short, and can still be read with the keyboard", async ({ page }) => {
  await openStudio(page);
  await page.getByLabel("Title of a new course").fill("AI for sales");
  await page.getByRole("button", { name: "Create" }).click();
  await page.getByRole("link", { name: "Draft a lesson with AI" }).click();
  const source = page.getByLabel("Source");
  await source.focus();
  // Safari's engine doesn't scroll a read-only box with the arrows, and can miss a key that comes at once.
  await expect(async () => {
    await page.keyboard.press("PageDown");
    expect(await source.evaluate(element => element.scrollTop)).toBeGreaterThan(0);
  }).toPass({ timeout: 10_000 });
});

for (const colorScheme of ["light", "dark"] as const) {
  test(`drafting is accessible and fits in ${colorScheme} mode`, async ({ page, browserName }) => {
    // Playwright's Firefox 159 crashes when axe looks at these pages, as in courses.spec.ts.
    const axe = browserName !== "firefox";
    await page.emulateMedia({ colorScheme });
    await askForLesson(page);
    await checkLayout(page, { axe });
    work(page);
    await expect(state(page)).toHaveText("Ready for you to check");
    await checkLayout(page, { axe });
  });
}
