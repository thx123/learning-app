// The course's page in the studio suggests one next step, and only one that works now.
import { expect, test, type Page } from "@playwright/test";
import { checkLayout, openStudio, standing, status } from "./helpers";

test.skip(!!process.env.APP_URL, "Would make accounts and courses in a deployed copy");

const back = (page: Page) => page.getByRole("link", { name: /^Back to / }).click();
const review = (page: Page) => page.getByRole("button", { name: /^Review/ });
const field = (page: Page, name: string) => page.getByRole("textbox", { name, exact: true });

/** What is blue on the page: the next step, or nothing. */
const blue = (page: Page) => page.locator("main :is(.next, button):not(.quiet, .as-link)");

async function createCourse(page: Page) {
  await page.getByLabel("Title of a new course").fill("AI for sales");
  await page.getByRole("button", { name: "Create" }).click();
  await expect(page.getByRole("heading", { level: 1, name: "AI for sales" })).toBeVisible();
}

async function writeLesson(page: Page, title: string) {
  await page.getByRole("button", { name: "Write a lesson" }).click();
  await field(page, "Lesson title").fill(title);
  await field(page, "Lesson summary").fill("Ask again, politely.");
  await field(page, "Lesson text").fill("One short follow up is enough.");
  await field(page, "Question").fill("No reply after a week. What now?");
  for (const [n, text] of [[1, "Send one short note"], [2, "Write every day"]] as const) {
    const choice = page.getByRole("group", { name: `Choice ${n}`, exact: true });
    await choice.getByLabel("Choice", { exact: true }).fill(text);
    await choice.getByLabel("Why").fill("It is easy to answer, or not.");
  }
  await page.getByRole("button", { name: "Done" }).click();
  await expect(page.getByRole("link", { name: `Edit ${title}` })).toBeVisible();
}

async function openDetails(page: Page) {
  const details = page.getByText("Course title and summary");
  await expect(details).toBeVisible();
  if (!(await field(page, "Course title").isVisible())) await details.click();
}

/** Changes the title or summary, and waits until that is saved. */
async function change(page: Page, name: "Course title" | "Course summary", text: string) {
  await openDetails(page);
  await field(page, name).fill(text);
  await expect(status(page)).toHaveText("Saved");
}

async function editLesson(page: Page, title: string, text: string) {
  await page.getByRole("link", { name: `Edit ${title}` }).click();
  await field(page, "Lesson text").fill(text);
  await page.getByRole("button", { name: "Done" }).click();
}

async function openReview(page: Page) {
  await review(page).click();
  await expect(page.getByRole("heading", { level: 1, name: /^Review version/ })).toBeVisible();
}

async function publish(page: Page) {
  await openReview(page);
  await page.getByRole("button", { name: "Approve and publish" }).click();
  await expect(page.getByRole("heading", { level: 1, name: /is live$/ })).toBeVisible();
  await back(page);
}

async function sendBack(page: Page, note = "Say it shorter.") {
  await openReview(page);
  await page.getByText("Send back with a note").click();
  await page.getByLabel("Note to the author").fill(note);
  await page.getByRole("button", { name: "Send back", exact: true }).click();
  await expect(page.getByRole("heading", { level: 1, name: /was sent back$/ })).toBeVisible();
}

async function takeDown(page: Page) {
  page.once("dialog", dialog => dialog.accept());
  await page.locator("summary", { hasText: "Versions (" }).click();
  await page.getByRole("button", { name: "Take the course down" }).click();
  await expect(standing(page)).toContainText("Not published");
}

const versions = (page: Page) => page.locator("summary", { hasText: "Versions (" });

/** The next save takes until `finish` is called. */
async function holdSave(page: Page) {
  let finish = () => {};
  const wait = new Promise<void>(resolve => (finish = resolve));
  await page.route("**/studio/**", async route => {
    if (route.request().method() === "POST") await wait;
    await route.continue();
  });
  return finish;
}

const SUMMARY = "Prepare, write and follow up.";

async function start(page: Page, { published }: { published: boolean }) {
  await openStudio(page);
  await createCourse(page);
  await change(page, "Course summary", SUMMARY);
  await writeLesson(page, "Follow up once");
  if (published) await publish(page);
}

test("a course that was never published leads to what is missing, and then to a review", async ({ page, browserName }) => {
  const axe = browserName !== "firefox"; // As in courses.spec.ts.
  await openStudio(page);
  await createCourse(page);
  const card = standing(page);
  await expect(card).toContainText("Only editors see this course.");
  await expect(card.getByRole("listitem")).toHaveText(["The course needs a summary.", "The course needs a lesson."]);
  await expect(blue(page)).toHaveText(["Draft a lesson with AI"]);
  await expect(review(page)).toHaveCount(0);
  await checkLayout(page, { axe });

  await change(page, "Course title", "");
  await page.getByText("Course title and summary").click(); // Closes it.
  await card.getByRole("button", { name: "The course needs a title." }).click();
  await expect(field(page, "Course title")).toBeFocused();
  await change(page, "Course title", "AI for sales");
  await card.getByRole("button", { name: "The course needs a summary." }).click();
  await expect(field(page, "Course summary")).toBeFocused();
  await change(page, "Course summary", SUMMARY);

  await page.getByRole("button", { name: "Write a lesson" }).click();
  await field(page, "Lesson title").fill("Half done");
  await page.getByRole("button", { name: "Done" }).click();
  await expect(card.getByRole("link", { name: "Lesson 1 needs a summary." })).toBeVisible();
  await expect(blue(page)).toHaveCount(0);
  page.once("dialog", dialog => dialog.accept());
  await page.getByRole("button", { name: "Remove Half done" }).click();
  await writeLesson(page, "Follow up once");
  await expect(blue(page)).toHaveText(["Review course"]);
  await expect(card).not.toContainText("Before you can review");

  await sendBack(page); // One lesson, and nothing to compare it with.
  await expect(blue(page)).toHaveText(["Edit the lesson"]);
  await checkLayout(page, { axe });
  await back(page);
  await expect(card).toContainText("Version 1 was sent back");
  await expect(card).toContainText("“Say it shorter.” Change it below, then review it again.");
  await expect(blue(page)).toHaveText(["Edit the lesson"]);
  await expect(page.getByRole("link", { name: "See the course" })).toHaveCount(0);
  await writeLesson(page, "Plan a call");
  await expect(card).toContainText("“Say it shorter.” Only editors see this course.");
  await expect(blue(page)).toHaveText(["Review course"]);
  await sendBack(page); // Two lessons.
  await expect(blue(page)).toHaveText(["Edit the course"]);
  await blue(page).click();
  await expect(card).toContainText("Version 2 was sent back");
  await expect(blue(page)).toHaveCount(0); // It would lead to this page.
});

test("a published course says what changed, what waits, and what to do", async ({ page, browserName }) => {
  const axe = browserName !== "firefox";
  await start(page, { published: true });
  const card = standing(page);
  const see = card.getByRole("link", { name: "See the course" });
  await expect(card).toContainText("Published. Learners see version 1.");
  await expect(blue(page)).toHaveText(["Draft a lesson with AI"]);
  await expect(see).toBeVisible();

  await change(page, "Course summary", "");
  await expect(card).toContainText("You changed the course summary. Learners still see version 1.");
  await expect(card).toContainText("Before you can review it:");
  await expect(blue(page)).toHaveCount(0);
  await expect(see).toBeVisible();
  await change(page, "Course summary", "Follow up once.");
  await expect(blue(page)).toHaveText(["Review changes"]);
  await expect(see).toBeVisible();

  await openReview(page);
  await expect(page.getByText("has newer changes")).toHaveCount(0);
  await back(page);
  await expect(card).toContainText("Version 2 is waiting for a review");
  await expect(blue(page)).toHaveText(["Review version 2"]);
  await expect(see).toBeVisible();
  await change(page, "Course summary", "");
  await expect(card).toContainText("It doesn't have your latest changes.");
  await expect(card).toContainText("Before you can review them:");
  await expect(blue(page)).toHaveCount(0);
  await expect(card.getByRole("link", { name: "Review version 2" })).toBeVisible();
  await change(page, "Course summary", "Follow up twice.");
  await expect(card).toContainText("Reviewing them makes version 3, which replaces it.");
  await expect(blue(page)).toHaveText(["Review latest changes"]);
  await expect(see).toBeVisible();
  await checkLayout(page, { axe });
  await card.getByRole("link", { name: "Review version 2" }).click();
  await expect(page.getByText("The course has newer changes that are not in this version.")).toBeVisible();
  await checkLayout(page, { axe });
  await page.getByRole("link", { name: "The course", exact: true }).click();
  await openReview(page);
  await expect(page.getByRole("heading", { level: 1, name: "Review version 3" })).toBeVisible();
});

test("a published course that was sent back leads to what the note is about", async ({ page }) => {
  await start(page, { published: true });
  const card = standing(page);
  await change(page, "Course summary", "Follow up twice.");
  await sendBack(page); // Only the summary changed.
  const second = page.url();
  await expect(blue(page)).toHaveText(["Edit the title and summary"]);
  await blue(page).click();
  await expect(field(page, "Course summary")).toBeFocused();
  await expect(card).toContainText("Change it below, then review it again.");
  await expect(blue(page)).toHaveText(["Edit the title and summary"]);
  await page.getByText("Course title and summary").click(); // Closes it.
  await blue(page).click();
  await expect(field(page, "Course summary")).toBeFocused();
  await change(page, "Course summary", "");
  await expect(card).toContainText("Version 2 was sent back");
  await expect(blue(page)).toHaveCount(0);
  await change(page, "Course summary", "Follow up well.");
  await expect(card).toContainText("“Say it shorter.” You changed the course summary. Learners still see version 1.");
  await expect(blue(page)).toHaveText(["Review changes"]);
  await change(page, "Course summary", SUMMARY); // What learners see.
  await expect(card).toContainText("Published. Learners see version 1.");
  await field(page, "Course summary").blur();
  await expect(blue(page)).toHaveText(["Draft a lesson with AI"]);
  await change(page, "Course summary", "Follow up well.");
  await openReview(page);

  await page.goto(second); // Its note is no longer what to work on.
  await expect(page.getByRole("heading", { level: 1, name: "Version 2 was sent back" })).toBeVisible();
  await expect(blue(page)).toHaveCount(0);
});

test("a note is on the lessons that it can be about, and leads to one if it can", async ({ page }) => {
  await start(page, { published: false });
  await writeLesson(page, "Plan a call");
  await writeLesson(page, "Say thanks");
  await publish(page);
  const feedback = page.getByText("Feedback on version");

  await editLesson(page, "Plan a call", "Three questions are enough.");
  await sendBack(page);
  await expect(blue(page)).toHaveText(["Edit the lesson"]);
  await blue(page).click();
  await expect(page.getByRole("heading", { level: 1, name: "Plan a call" })).toBeVisible();
  await expect(feedback).toHaveText("Feedback on version 2: “Say it shorter.”");
  await back(page);
  await page.getByRole("link", { name: "Edit Say thanks" }).click();
  await expect(page.getByRole("heading", { level: 1, name: "Say thanks" })).toBeVisible();
  await expect(feedback).toHaveCount(0);

  await back(page);
  await editLesson(page, "Say thanks", "One line is enough.");
  await sendBack(page, "Not yet.");
  const third = page.url();
  await expect(blue(page)).toHaveText(["Edit the course"]);
  await blue(page).click();
  page.once("dialog", dialog => dialog.accept());
  await page.getByRole("button", { name: "Remove Plan a call" }).click();
  await expect(standing(page)).toContainText("removed “Plan a call”");
  await page.goto(third);
  await expect(blue(page)).toHaveText(["Edit the course"]); // The note may be about either of them.
});

test("undoing a change and reviewing at once makes no version", async ({ page }) => {
  await start(page, { published: true });
  const nothing = async (count: number) => {
    await review(page).click();
    await expect(status(page)).toHaveText("There is nothing new to review.");
    await expect(versions(page)).toHaveText(`Versions (${count})`);
  };
  await change(page, "Course summary", "Follow up once.");
  await field(page, "Course summary").fill(SUMMARY);
  await nothing(1);

  await change(page, "Course summary", "Follow up once.");
  await openReview(page);
  await back(page);
  await change(page, "Course summary", "Follow up twice.");
  await field(page, "Course summary").fill("Follow up once.");
  await nothing(2);
  await expect(standing(page)).toContainText("Version 2 is waiting for a review");

  await change(page, "Course summary", "Follow up twice.");
  await sendBack(page);
  await back(page);
  await change(page, "Course summary", "Follow up well.");
  await field(page, "Course summary").fill("Follow up twice."); // As it was sent back.
  await nothing(3);
  await change(page, "Course summary", "Follow up well.");
  await field(page, "Course summary").fill(SUMMARY); // As learners see it.
  await nothing(3);
});

test("a course that was taken down can be reviewed again at once", async ({ page }) => {
  await start(page, { published: true });
  await change(page, "Course summary", "Follow up once.");
  await change(page, "Course summary", SUMMARY);
  await takeDown(page);
  await expect(standing(page)).toContainText("Approving a new version shows it to learners again.");
  await expect(blue(page)).toHaveText(["Review course"]);
  await publish(page);
  await expect(standing(page)).toContainText("Published. Learners see version 2.");
  await takeDown(page);
  await change(page, "Course summary", "");
  await expect(standing(page)).toContainText("Before you can review it:");
  await field(page, "Course summary").focus();
  await expect(blue(page)).toHaveCount(0);
});

for (const how of ["pointer", "keyboard"] as const) {
  test(`the review button stays while someone presses it with the ${how}`, async ({ page }) => {
    await start(page, { published: true });
    await change(page, "Course summary", "Follow up once.");
    const finish = await holdSave(page);
    await field(page, "Course summary").fill(SUMMARY);
    await expect(status(page)).toHaveText("Saving…");
    const saving = page.waitForRequest(request => request.method() === "POST");
    await saving; // It saves by itself after a pause.
    if (how === "pointer") {
      await review(page).hover();
      await page.mouse.down();
    } else {
      await review(page).focus();
      await page.keyboard.down("Space");
    }
    finish();
    await expect(standing(page)).toContainText("Published. Learners see version 1.");
    await expect(review(page)).toBeVisible();
    await expect(blue(page)).toHaveText(["Draft a lesson with AI"]);
    const address = page.url();
    if (how === "pointer") await page.mouse.up();
    else await page.keyboard.up("Space");
    await expect(status(page)).toHaveText("There is nothing new to review.");
    await expect(versions(page)).toHaveText("Versions (1)");
    expect(page.url()).toBe(address);
    if (how === "keyboard") await expect(review(page)).toBeFocused();
    await field(page, "Course summary").focus();
    await expect(review(page)).toHaveCount(0);
  });
}

test("the field that someone types in stays where it is", async ({ page }) => {
  await openStudio(page);
  await createCourse(page);
  const summary = field(page, "Course summary");
  const top = () => summary.evaluate(element => Math.round(element.getBoundingClientRect().top));
  const check = async (text: string, lines: number) => {
    const before = await top();
    await summary.fill(text);
    await expect(status(page)).toHaveText("Saved");
    await expect(standing(page).getByRole("listitem")).toHaveCount(lines);
    await page.evaluate(() => new Promise(done => requestAnimationFrame(() => requestAnimationFrame(done))));
    await expect(summary).toBeFocused();
    expect(Math.abs((await top()) - before)).toBeLessThanOrEqual(1);
  };
  await summary.focus();
  await check(SUMMARY, 1); // The card gets smaller.
  await check("", 2); // And larger.
  await page.evaluate(() => scrollBy(0, 60));
  await check(SUMMARY, 1);
  await check("", 2);
});
