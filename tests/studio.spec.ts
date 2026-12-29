// An editor writes a course, reviews it and publishes it, and a learner answers it.
import { expect, test, type Page } from "@playwright/test";
import { checkLayout, openStudio, SAVED, signUp } from "./helpers";

test.skip(!!process.env.APP_URL, "Would make accounts and courses in a deployed copy");

const LESSON = {
  title: "Write a first email that gets a reply",
  summary: "Turn what you know about a buyer into three honest sentences.",
  body: "A busy buyer reads the first line and decides.\n\n## Start with them\n\nGive the assistant **one true detail** about the buyer. If you leave it out, it may invent one.\n\n| Give it | Leave out |\n|---|---|\n| What they announced | What you hope they need |",
  prompt: "The draft says the buyer is opening an office in Leeds. You never told the assistant that. What do you do?",
  right: "Check it, and cut it if you can't confirm it",
  wrong: "Keep it, because details get replies",
};

async function createCourse(page: Page, title: string) {
  await page.getByLabel("Title of a new course").fill(title);
  await page.getByRole("button", { name: "Create" }).click();
  await expect(page.getByRole("heading", { level: 1, name: title })).toBeVisible();
}

async function writeLesson(page: Page) {
  await page.getByLabel("Course summary").fill("Use AI to prepare, write and follow up, without making things up.");
  await page.getByRole("button", { name: "Add a lesson" }).click();
  await page.getByLabel("Lesson title").fill(LESSON.title);
  await page.getByLabel("Lesson summary").fill(LESSON.summary);
  await page.getByLabel("Lesson text").fill(LESSON.body);
  await page.getByLabel("Question", { exact: true }).fill(LESSON.prompt);
  const [first, second] = [1, 2].map(n => page.getByRole("group", { name: `Choice ${n}`, exact: true }));
  await first!.getByLabel("Choice", { exact: true }).fill(LESSON.wrong);
  await first!.getByLabel("Why").fill("A made up detail costs you the buyer's trust.");
  await second!.getByLabel("Choice", { exact: true }).fill(LESSON.right);
  await second!.getByLabel("Why").fill("You are the one who signs the email.");
  await second!.getByLabel("Right answer").check();
}

// In the lesson that was just added.
async function writeSecondLesson(page: Page) {
  await page.getByLabel("Lesson title").fill("Follow up once");
  await page.getByLabel("Lesson summary").fill("Ask again, politely.");
  await page.getByLabel("Lesson text").fill("One short follow up is enough.");
  await page.getByLabel("Question", { exact: true }).fill("No reply after a week. What now?");
  const [first, second] = [1, 2].map(n => page.getByRole("group", { name: `Choice ${n}`, exact: true }));
  await first!.getByLabel("Choice", { exact: true }).fill("Send one short note");
  await first!.getByLabel("Why").fill("It is easy to answer.");
  await first!.getByLabel("Right answer").check();
  await second!.getByLabel("Choice", { exact: true }).fill("Write every day");
  await second!.getByLabel("Why").fill("It loses the buyer.");
}

const status = (page: Page) => page.locator(".save").getByRole("status");

async function publish(page: Page) {
  await page.getByRole("button", { name: "Send for review" }).click();
  await expect(page.getByRole("heading", { level: 1, name: /^Review version/ })).toBeVisible();
  await page.getByRole("button", { name: "Approve and publish" }).click();
  await expect(page.getByRole("heading", { level: 1, name: /^Version \d+ is live$/ })).toBeVisible();
}

test("an editor writes a course, publishes it, and a learner answers it", async ({ page, browser }) => {
  await openStudio(page);
  await createCourse(page, "AI for sales");
  await page.getByRole("button", { name: "Send for review" }).click();
  await expect(status(page)).toHaveText("Fix what is listed above first.");
  await expect(page.locator("summary", { hasText: "Before it can be reviewed" })).toBeFocused();
  await expect(page.getByText("The course needs a lesson.")).toBeVisible();

  await writeLesson(page);
  const preview = page.getByRole("region", { name: "Preview" });
  await expect(preview.getByRole("table")).toBeVisible();
  await preview.getByRole("radio", { name: LESSON.right }).check();
  await preview.getByRole("button", { name: "Check" }).click();
  await expect(preview.getByRole("status")).toContainText("Right. You are the one who signs");

  await publish(page);
  await page.getByRole("link", { name: "Try the new lesson" }).click();
  await expect(page.getByRole("heading", { level: 1, name: LESSON.title })).toBeVisible();
  await page.getByRole("main").getByRole("link", { name: "AI for sales" }).click();
  await expect(page).toHaveURL(/\/courses\/ai-for-sales-[^/]+\/$/);
  const address = page.url();

  const guest = await (await browser.newContext()).newPage();
  await guest.goto(`/sign-up/?next=${new URL(address).pathname}`);
  await signUp(guest);
  await expect(guest.getByRole("link", { name: "Studio" })).toHaveCount(0);
  await guest.getByRole("listitem").getByRole("link", { name: LESSON.title }).click();
  await guest.getByRole("radio", { name: LESSON.wrong }).check();
  await guest.getByRole("button", { name: "Check" }).click();
  await expect(guest.getByRole("status")).toContainText("Not quite.");
  await guest.getByRole("radio", { name: LESSON.right }).check();
  await guest.getByRole("button", { name: "Check" }).click();
  await expect(guest.getByRole("status")).toContainText("Right.");
  await guest.context().close();
});

test("a course that was sent back is changed, and the reviewer sees the difference", async ({ page }) => {
  await openStudio(page);
  await createCourse(page, "AI for sales");
  await writeLesson(page);
  await publish(page);

  await page.getByRole("link", { name: "Back to AI for sales" }).click();
  await page.getByLabel("Lesson text").fill(LESSON.body.replace("busy buyer", "busy person"));
  await page.getByRole("button", { name: "Send for review" }).click();
  const changes = page.getByRole("region", { name: "Changes since version 1" });
  await expect(page.getByText("learners start it again")).toHaveCount(0);
  await expect(changes).toContainText("Added: A busy person reads the first line");
  await expect(changes.getByRole("region", { name: LESSON.title })).toContainText("Changed");
  const note = page.getByLabel("Note to the author");
  await expect(note).toBeHidden();
  await page.getByText("Send back with a note").click();
  await page.getByRole("button", { name: "Send back", exact: true }).click();
  await expect(page.getByText("Say what should change.")).toBeVisible();
  await expect(note).toBeFocused();
  await note.fill("Say buyer, as elsewhere.");
  await page.getByRole("button", { name: "Send back", exact: true }).click();
  await expect(page.getByRole("heading", { level: 1, name: "Version 2 was sent back" })).toBeFocused();
  await expect(page.getByText("“Say buyer, as elsewhere.”")).toBeVisible();
  await expect(page.getByRole("button", { name: "Approve and publish" })).toHaveCount(0);

  await page.getByRole("link", { name: "Back to AI for sales" }).click();
  await expect(page.getByText("“Say buyer, as elsewhere.”")).toBeVisible();
  // Not by label: after a reload, the label's text includes what is in the field.
  await page.getByRole("textbox", { name: "Question", exact: true }).fill("Which line should open the email?");
  await page.getByRole("button", { name: "Send for review" }).click();
  await expect(page.getByText("learners start it again: “Which line should open the email?”")).toBeVisible();
  await page.getByRole("button", { name: "Approve and publish" }).click();
  await expect(page.getByRole("link", { name: "Try the changed lesson" })).toBeVisible();
  await page.getByRole("link", { name: "Back to AI for sales" }).click();
  page.on("dialog", dialog => dialog.accept());
  const course = await page.getByRole("link", { name: "See the course" }).getAttribute("href");
  await page.getByRole("button", { name: "Take the course down" }).click();
  await expect(page.getByText("Not published. Only editors see this.")).toBeVisible();
  expect((await page.goto(course!))?.status()).toBe(404);
});

test("a new lesson is shown before the decision, and opens once it is live", async ({ page }) => {
  await openStudio(page);
  await createCourse(page, "AI for sales");
  await writeLesson(page);
  await publish(page);
  await page.getByRole("link", { name: "Back to AI for sales" }).click();
  await page.getByRole("button", { name: "Add a lesson" }).click();
  await writeSecondLesson(page);
  await page.getByRole("button", { name: "Send for review" }).click();

  const changes = page.getByRole("region", { name: "Changes since version 1" });
  const added = changes.getByRole("region", { name: "Follow up once" });
  await expect(added).toContainText("New");
  await expect(added.getByRole("article")).toContainText("One short follow up is enough.");
  const same = changes.getByRole("region", { name: LESSON.title });
  await expect(same).toBeHidden();
  await changes.getByText("1 lesson without changes").click();
  await expect(same).toBeVisible();
  await expect(page.getByRole("main")).toHaveText(/Changes since version 1.*Follow up once.*Approve and publish/s);

  await page.getByRole("button", { name: "Approve and publish" }).click();
  await expect(page.getByRole("heading", { level: 1, name: "Version 2 is live" })).toBeFocused();
  expect(await page.evaluate(() => scrollY)).toBe(0);
  await page.getByRole("link", { name: "Try the new lesson" }).click();
  await expect(page.getByRole("heading", { level: 1, name: "Follow up once" })).toBeVisible();
});

test("only the version that learners see says it is live", async ({ page }) => {
  await openStudio(page);
  await createCourse(page, "AI for sales");
  await writeLesson(page);
  await publish(page);
  const first = page.url();
  await page.getByRole("link", { name: "Back to AI for sales" }).click();
  await page.getByLabel("Course title").fill("AI for sales teams");
  await page.getByRole("button", { name: "Send for review" }).click();
  await expect(page.getByRole("heading", { level: 1, name: "Review version 2" })).toBeVisible();
  const second = page.url();
  await expect(page.getByRole("region", { name: "The course itself" })).toContainText("Added: Title: AI for sales teams");
  await page.getByRole("link", { name: "Back to AI for sales teams" }).click();
  await page.getByLabel("Course title").fill("AI for selling");
  await page.getByRole("button", { name: "Send for review" }).click();
  await expect(page.getByRole("heading", { level: 1, name: "Review version 3" })).toBeVisible();

  await page.goto(second);
  await expect(page.getByRole("heading", { level: 1, name: "Version 2 was replaced" })).toBeVisible();
  await page.getByRole("link", { name: "See version 3" }).click();
  await page.getByRole("button", { name: "Approve and publish" }).click();
  await expect(page.getByRole("heading", { level: 1, name: "Version 3 is live" })).toBeVisible();
  await expect(page.getByRole("link", { name: "See the course" })).toBeVisible(); // No lesson to point at.

  await page.goto(first);
  await expect(page.getByRole("heading", { level: 1, name: "Version 1 was approved" })).toBeVisible();
  await expect(page.getByText("Learners see version 3 now.")).toBeVisible();
  await expect(page.getByText("is live")).toHaveCount(0);

  await page.getByRole("link", { name: "Back to AI for sales" }).click();
  page.on("dialog", dialog => dialog.accept());
  await page.getByRole("button", { name: "Take the course down" }).click();
  await expect(page.getByText("Not published. Only editors see this.")).toBeVisible();
  await page.getByRole("link", { name: "Version 3" }).click();
  await expect(page.getByRole("heading", { level: 1, name: "Version 3 was approved" })).toBeVisible();
  await expect(page.getByText("The course was taken down, so learners don't see it.")).toBeVisible();
});

test("the draft says what learners see, and what to do next", async ({ page }) => {
  await openStudio(page);
  await createCourse(page, "AI for sales");
  await writeLesson(page);
  const intro = page.locator("main > header");
  await expect(intro).toContainText("To publish it, send it for review.");
  await publish(page);
  await page.getByRole("link", { name: "Back to AI for sales" }).click();
  await expect(intro).toContainText("Published. Learners see exactly this.");

  await page.getByLabel("Course title").fill("AI for sales teams");
  await expect(status(page)).toHaveText(SAVED);
  await expect(intro).toContainText("Learners don't see your latest changes yet.");
  await page.getByLabel("Course title").fill("AI for sales");
  await expect(status(page)).toHaveText("Saved."); // Back to what learners see.
  await expect(page.getByRole("button", { name: "Send for review" })).toHaveCount(0);
  await expect(intro).toContainText("Published. Learners see exactly this.");

  await page.getByLabel("Course title").fill("AI for sales teams");
  await page.getByRole("button", { name: "Send for review" }).click();
  await expect(page.getByText("Learners see it once an editor approves it. You can do that too.")).toBeVisible();
  await page.goBack(); // Shows the draft as it is now, not as it was when it was opened.
  await expect(intro).toContainText("Version 2 is waiting for a review.");
  await expect(page.getByLabel("Course title")).toHaveValue("AI for sales teams");
  await expect(intro).not.toContainText("latest changes");
  await page.getByLabel("Course summary").fill("Sell without making things up.");
  await expect(intro).toContainText("It doesn't have your latest changes.");
  await intro.getByRole("link", { name: "Review version 2" }).click();
  await expect(page.getByRole("heading", { level: 1, name: "Review version 2" })).toBeVisible();
  await page.goBack();
  await expect(page.getByLabel("Course summary")).toHaveValue("Sell without making things up.");
});

test("buttons format the lesson, for those who don't know Markdown", async ({ page, browserName }) => {
  await openStudio(page);
  await createCourse(page, "AI for sales");
  await page.getByRole("button", { name: "Add a lesson" }).click();
  const text = page.getByLabel("Lesson text");
  const preview = page.getByRole("region", { name: "Preview" }).getByRole("article");
  const press = (name: string) => page.getByRole("group", { name: "Formatting" }).getByRole("button", { name }).click();

  await press("Heading");
  await page.keyboard.type("Start with them"); // Over the sample, which is selected.
  await expect(preview.getByRole("heading", { name: "Start with them" })).toBeVisible();
  await page.keyboard.press("Enter");
  await page.keyboard.type("One true detail");
  await text.press("ControlOrMeta+a");
  await press("List");
  await expect(text).toHaveValue("- Start with them\n- One true detail");
  await expect(preview.getByRole("listitem")).toHaveCount(2);
  // Safari's engine undoes everything in this field at once, also after typing without a button.
  if (browserName !== "webkit") {
    await page.keyboard.press("ControlOrMeta+z");
    await expect(text).toHaveValue("## Start with them\nOne true detail");
  }

  await text.evaluate((area: HTMLTextAreaElement) => area.setSelectionRange(area.value.length, area.value.length));
  await text.press("ControlOrMeta+b");
  await page.keyboard.type("now");
  await expect(preview.locator("strong")).toHaveText("now");
  await press("Table");
  await page.keyboard.type("Give it");
  await expect(preview.getByRole("columnheader")).toHaveText(["Give it", "Second column"]);
  await expect(status(page)).toHaveText(SAVED);
  await page.reload();
  await expect(preview.getByRole("columnheader")).toHaveText(["Give it", "Second column"]);
});

test("work saves itself, and an old tab can't overwrite it", async ({ page, context }) => {
  await openStudio(page);
  await createCourse(page, "AI for sales");
  const old = await context.newPage();
  await old.goto(page.url());

  await writeLesson(page);
  await page.getByRole("button", { name: "Add a lesson" }).click();
  await page.getByLabel("Lesson title").fill("Follow up once");
  await page.getByRole("button", { name: "Move Follow up once up" }).click();
  await expect(status(page)).toHaveText(SAVED);
  await page.getByLabel("Lesson summary").fill("Typed after the first save");
  await expect(status(page)).toHaveText(SAVED);
  await page.reload();
  await expect(page.locator(".outline .name")).toHaveText(["Follow up once", LESSON.title]);
  await expect(page.getByLabel("Lesson summary")).toHaveValue("Typed after the first save");

  await old.getByLabel("Course summary").fill("From an old tab");
  await expect(status(old)).toHaveText("Someone else has changed this course since you opened it.");
});

test("leaving right after typing, or while signed out, loses nothing", async ({ page, context }) => {
  await openStudio(page);
  await createCourse(page, "AI for sales");
  const draft = page.url();
  await page.getByLabel("Course summary").fill("Typed just before leaving");
  await page.getByRole("link", { name: "Studio" }).click();
  await expect(page.getByRole("heading", { level: 1, name: "Studio" })).toBeVisible();
  await page.goto(draft);
  await expect(page.getByLabel("Course summary")).toHaveValue("Typed just before leaving");

  const cookies = await context.cookies();
  await context.clearCookies();
  await page.getByLabel("Course summary").fill("Typed while signed out");
  await page.getByRole("link", { name: "Studio" }).click();
  await expect(status(page)).toContainText("You are signed out.");
  await expect(page.getByLabel("Course summary")).toHaveValue("Typed while signed out");
  await context.addCookies(cookies);
  await page.getByRole("button", { name: "Save" }).click();
  await expect(status(page)).toHaveText(SAVED);
});

test("a course can't be changed while it is being sent", async ({ page }) => {
  await openStudio(page);
  await createCourse(page, "AI for sales");
  await writeLesson(page);
  let letGo = () => {};
  const held = new Promise<void>(resolve => (letGo = resolve));
  await page.route("**/studio/**", async route => {
    if (route.request().method() === "POST") await held;
    await route.continue();
  });
  await page.getByRole("button", { name: "Send for review" }).click();
  await expect(page.locator(".panes")).toHaveAttribute("inert");
  letGo();
  await expect(page.getByRole("heading", { level: 1, name: "Review version 1" })).toBeVisible();
});

test("what an editor writes can't run or load anything", async ({ page }) => {
  const requests: string[] = [];
  page.on("request", request => requests.push(request.url()));
  await openStudio(page);
  await createCourse(page, "<img src=x onerror=alert(1)>");
  await writeLesson(page);
  await page
    .getByLabel("Lesson text")
    .fill('<script>window.ran = 1</script><b onclick="window.ran = 1">x</b>\n\n![x](https://images.example.com/a.png)\n\n[Go](javascript:window.ran=1)');
  const preview = page.getByRole("region", { name: "Preview" });
  await expect(preview.getByText("Go")).toBeVisible();
  for (const place of [preview, page.locator(".review-lesson")]) {
    if (place !== preview) await publish(page);
    await expect(place.locator("article img, article script, article b")).toHaveCount(0);
    await expect(place.locator("article a")).not.toHaveAttribute("href", /javascript/);
  }
  expect(await page.evaluate(() => "ran" in window)).toBe(false);
  expect(requests.filter(url => url.includes("images.example.com"))).toEqual([]);
});

test("someone who signs up from the studio is told that only editors can use it", async ({ page }) => {
  const refused = page.getByRole("heading", { name: "Your account can't edit courses yet" });
  await page.goto("/studio/");
  await expect(page).toHaveURL(/\/sign-in\/\?next=%2Fstudio%2F$/);
  await page.getByRole("link", { name: "Create an account" }).click();
  await signUp(page);
  await expect(refused).toBeVisible();
  await expect(page.getByLabel("Title of a new course")).toHaveCount(0);
  await page.goto("/studio/some-course/");
  await expect(page).toHaveURL(/\/studio\/$/);
  await expect(refused).toBeVisible();
  await page.goto("/courses/");
  await expect(page.getByRole("link", { name: "AI skills for work" })).toBeVisible();
});

for (const colorScheme of ["light", "dark"] as const) {
  test(`the studio is accessible and fits in ${colorScheme} mode`, async ({ page, browserName }) => {
    // Playwright's Firefox 159 crashes when axe looks at these pages, as in courses.spec.ts.
    const axe = browserName !== "firefox";
    await page.emulateMedia({ colorScheme });
    await openStudio(page);
    await createCourse(page, "AI for sales");
    await writeLesson(page);
    await expect(status(page)).toHaveText(SAVED);
    await checkLayout(page, { axe });
    const draft = page.url();
    await publish(page);
    await checkLayout(page, { axe });
    await page.goto(draft);
    await page.getByLabel("Lesson summary").fill("Something else");
    await page.getByRole("button", { name: "Send for review" }).click();
    await expect(page.getByRole("region", { name: "Changes since version 1" })).toBeVisible();
    await page.getByText("The whole lesson").click();
    await page.getByText("Send back with a note").click();
    await checkLayout(page, { axe });
    for (const path of ["/studio/", "/courses/"]) {
      await page.goto(path);
      await checkLayout(page, { axe });
    }
  });
}
