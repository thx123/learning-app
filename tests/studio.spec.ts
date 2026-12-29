// An editor writes a course, reviews it and publishes it, and a learner answers it.
import { expect, test, type Page } from "@playwright/test";
import { checkLayout, openStudio, signUp, standing, status } from "./helpers";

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
  await page.getByRole("button", { name: "Write a lesson" }).click();
  await expect(page.getByLabel("Lesson title")).toBeFocused();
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

const outline = (page: Page) => page.locator(".outline > li");
const done = (page: Page) => page.getByRole("button", { name: "Done" }).click();
const openDetails = (page: Page) => page.locator("summary", { hasText: "Course title and summary" }).click();
const editLesson = (page: Page) => page.getByRole("link", { name: `Edit ${LESSON.title}` }).click();

// From the course's page.
async function publish(page: Page) {
  await page.getByRole("button", { name: /^Review (course|changes)$/ }).click();
  await page.getByRole("button", { name: "Approve and publish" }).click();
  await expect(page.getByRole("heading", { name: /^Version \d+: approved/ })).toBeVisible();
}

test("an editor writes a course, publishes it, and a learner answers it", async ({ page, browser }) => {
  await openStudio(page);
  await createCourse(page, "AI for sales");
  await expect(standing(page)).toContainText("Only editors see this course.");
  await page.getByRole("button", { name: "Review course" }).click();
  await expect(status(page)).toHaveText("Fix what is listed below first.");
  await expect(page.locator("summary", { hasText: "Before it can be reviewed" })).toBeFocused();
  await expect(page.getByText("The course needs a lesson.")).toBeVisible();

  await writeLesson(page);
  const preview = page.getByRole("region", { name: "Preview" });
  await expect(preview.getByRole("table")).toBeVisible();
  await preview.getByRole("radio", { name: LESSON.right }).check();
  await preview.getByRole("button", { name: "Check" }).click();
  await expect(preview.getByRole("status")).toContainText("Right. You are the one who signs");

  await page.getByRole("group", { name: "Choice 1", exact: true }).getByLabel("Why").fill("");
  await done(page);
  await page.getByRole("button", { name: "Review course" }).click();
  await page.getByRole("link", { name: "Lesson 1, question 1 needs a reason for each choice." }).click();
  await page.getByRole("group", { name: "Choice 1", exact: true }).getByLabel("Why").fill("It costs you their trust.");
  await done(page);
  await expect(page.getByText("Before it can be reviewed")).toHaveCount(0);
  await publish(page);
  await page.getByRole("link", { name: "See the course" }).click();
  await expect(page).toHaveURL(/\/courses\/ai-for-sales-/);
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
  const course = page.url();
  await writeLesson(page);
  await done(page);
  await publish(page);

  await page.goto(course);
  await editLesson(page);
  await page.getByLabel("Lesson text").fill(LESSON.body.replace("busy buyer", "busy person"));
  await done(page);
  await expect(standing(page)).toContainText(`You changed “${LESSON.title}”. Learners still see version 1.`);
  await expect(outline(page).getByText("Changed", { exact: true })).toBeVisible();
  await page.getByRole("button", { name: "Review changes" }).click();
  const changes = page.getByRole("region", { name: "Changes since version 1" });
  await expect(page.getByText("learners start it again")).toHaveCount(0);
  await expect(changes).toContainText("Added: A busy person reads the first line");
  await page.getByRole("button", { name: "Send back" }).click();
  await expect(page.getByText("Say what should change.")).toBeVisible();
  await page.getByLabel("Note to the author").fill("Say buyer, as elsewhere.");
  await page.getByRole("button", { name: "Send back" }).click();
  await expect(page.getByRole("heading", { name: "Version 2: sent back" })).toBeVisible();

  await page.goto(course);
  await expect(standing(page)).toContainText("Version 2 was sent back: “Say buyer, as elsewhere.”");
  await expect(page.getByRole("button", { name: "Review changes" })).toBeVisible();
  page.on("dialog", dialog => dialog.accept());
  const published = await page.getByRole("link", { name: "See the course" }).getAttribute("href");
  await page.locator("summary", { hasText: "Versions (2)" }).click();
  await page.getByRole("button", { name: "Take the course down" }).click();
  await expect(standing(page)).toContainText("Only editors see this course.");
  expect((await page.goto(published!))?.status()).toBe(404);
});

test("the course's page says what learners see, and what to do next", async ({ page }) => {
  await openStudio(page);
  await createCourse(page, "AI for sales");
  const course = page.url();
  const intro = standing(page);
  const ai = page.getByRole("link", { name: "Draft a lesson with AI" });
  await expect(ai).not.toHaveClass(/quiet/); // The one blue button, until there is something to review.
  await writeLesson(page);
  await done(page);
  await expect(ai).toHaveClass(/quiet/);
  await publish(page);
  await page.goto(course);
  await expect(intro).toContainText("Published. Learners see version 1.");
  await expect(ai).not.toHaveClass(/quiet/);

  await openDetails(page);
  await page.getByLabel("Course title").fill("AI for sales teams");
  await expect(status(page)).toHaveText("Saved");
  await expect(intro).toContainText("You changed the course title. Learners still see version 1.");
  await page.getByLabel("Course title").fill("AI for sales");
  await expect(intro).toContainText("Published. Learners see version 1."); // Back to what learners see.
  await expect(page.getByRole("button", { name: "Review changes" })).toHaveCount(0);

  await page.getByLabel("Course title").fill("AI for sales teams");
  await expect(page.getByRole("button", { name: "Review changes" })).not.toHaveClass("quiet");
  await page.getByRole("button", { name: "Review changes" }).click();
  await expect(page).toHaveURL(/\/2\/$/);
  await page.goBack(); // Shows the draft as it is now, not as it was when it was opened.
  await expect(intro).toContainText("Version 2 is waiting for a review");
  await expect(page.getByRole("heading", { level: 1, name: "AI for sales teams" })).toBeVisible();
  await expect(intro).not.toContainText("latest changes");
  await expect(page.getByRole("button", { name: "Review changes" })).toHaveCount(0);
  await openDetails(page);
  await page.getByLabel("Course summary").fill("Sell without making things up.");
  await expect(intro).toContainText("It doesn't have your latest changes.");
  await expect(page.getByRole("button", { name: "Review changes" })).toBeVisible();
  await intro.getByRole("link", { name: "Review version 2" }).click();
  await expect(page).toHaveURL(/\/2\/$/);
  await page.goBack();
  await openDetails(page);
  await expect(page.getByLabel("Course summary")).toHaveValue("Sell without making things up.");
});

test("buttons format the lesson, for those who don't know Markdown", async ({ page, browserName }) => {
  await openStudio(page);
  await createCourse(page, "AI for sales");
  await page.getByRole("button", { name: "Write a lesson" }).click();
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
  await expect(status(page)).toHaveText("Saved");
  await page.reload();
  await expect(preview.getByRole("columnheader")).toHaveText(["Give it", "Second column"]);
});

test("work saves itself, and an old tab can't overwrite it", async ({ page, context }) => {
  await openStudio(page);
  await createCourse(page, "AI for sales");
  const old = await context.newPage();
  await old.goto(page.url());

  await writeLesson(page);
  await done(page);
  await page.getByRole("button", { name: "Write a lesson" }).click();
  await page.getByLabel("Lesson title").fill("Follow up once");
  await expect(status(page)).toHaveText("Saved");
  await page.getByLabel("Lesson summary").fill("Typed after the first save");
  await expect(status(page)).toHaveText("Saved");
  await page.reload();
  await expect(page.getByLabel("Lesson summary")).toHaveValue("Typed after the first save");
  await page.getByRole("link", { name: "Back to AI for sales" }).click();
  await page.getByRole("button", { name: "Move Follow up once up" }).click();
  await expect(outline(page)).toContainText(["Follow up once", LESSON.title]);
  await expect(status(page)).toHaveText("Saved");
  await page.reload();
  await expect(outline(page)).toContainText(["Follow up once", LESSON.title]);
  page.on("dialog", dialog => dialog.accept());
  await page.getByRole("button", { name: "Remove Follow up once" }).click();
  await expect(page.getByRole("heading", { name: "Lessons" })).toBeFocused();
  await expect(outline(page)).toHaveCount(1);
  await expect(status(page)).toHaveText("Saved");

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
  await openDetails(page);
  await page.getByLabel("Course summary").fill("Typed while signed out");
  await page.getByRole("link", { name: "Studio" }).click();
  await expect(status(page)).toContainText("You are signed out.");
  await expect(page.getByLabel("Course summary")).toHaveValue("Typed while signed out");
  await context.addCookies(cookies);
  await page.getByRole("button", { name: "Try again" }).click();
  await expect(status(page)).toHaveText("Saved");
});

test("leaving a lesson right after typing loses nothing, also with the browser's own buttons", async ({ page, context }) => {
  await openStudio(page);
  await createCourse(page, "AI for sales");
  await writeLesson(page);
  await done(page);
  await publish(page);
  await page.getByRole("link", { name: /^Back to/ }).click();
  await editLesson(page);
  const summary = page.getByLabel("Lesson summary");
  await summary.fill("Typed before the link");
  await page.getByRole("link", { name: "Back to AI for sales" }).click();
  await expect(standing(page)).toContainText(`You changed “${LESSON.title}”.`);
  await editLesson(page);
  await expect(summary).toHaveValue("Typed before the link");

  await page.getByLabel("Lesson title").fill("Typed before Back");
  await page.goBack();
  await expect(outline(page)).toContainText("Typed before Back");
  await expect(standing(page)).toContainText("You changed “Typed before Back”.");
  await page.goForward();
  await expect(page.getByLabel("Lesson title")).toHaveValue("Typed before Back");

  // What can't be saved comes along, and can be tried again.
  const cookies = await context.cookies();
  await page.route("**/studio/**", route => (route.request().method() === "POST" ? route.abort() : route.continue()));
  await summary.fill("Typed without a connection");
  await page.goBack();
  await expect(status(page)).toHaveText("That didn't work. Check your connection, then try again.");
  await page.unroute("**/studio/**");
  await page.getByRole("button", { name: "Try again" }).click();
  await expect(status(page)).toHaveText("Saved");
  await page.getByRole("link", { name: "Edit Typed before Back" }).click();
  await expect(summary).toHaveValue("Typed without a connection");

  await context.clearCookies();
  await summary.fill("Typed while signed out");
  await done(page);
  await expect(status(page)).toContainText("You are signed out.");
  await expect(summary).toHaveValue("Typed while signed out");
  await context.addCookies(cookies);
  await page.getByRole("button", { name: "Try again" }).click();
  await expect(status(page)).toHaveText("Saved");
});

test("old links to a lesson lead to its page, and unknown lessons nowhere", async ({ page }) => {
  await openStudio(page);
  await createCourse(page, "AI for sales");
  const course = page.url();
  await writeLesson(page);
  await expect(status(page)).toHaveText("Saved");
  const lesson = page.url();
  await page.goto(`${course}?lesson=${new URL(lesson).pathname.split("/").at(-2)}`);
  await expect(page).toHaveURL(lesson);
  await expect(page.getByLabel("Lesson title")).toHaveValue(LESSON.title);
  expect((await page.goto(`${course}lessons/nothing/`))?.status()).toBe(404);
});

test("a lesson that can't be saved is not added", async ({ page }) => {
  await openStudio(page);
  await createCourse(page, "AI for sales");
  await page.route("**/studio/**", route => (route.request().method() === "POST" ? route.abort() : route.continue()));
  await page.getByRole("button", { name: "Write a lesson" }).click();
  await expect(status(page)).toHaveText("That didn't work. Check your connection, then try again.");
  await expect(outline(page)).toHaveCount(0);
  await page.unroute("**/studio/**");
  await page.getByRole("button", { name: "Write a lesson" }).click();
  await expect(page.getByRole("heading", { level: 1, name: "New lesson" })).toBeVisible();
});

test("a course can't be changed while it is being sent", async ({ page }) => {
  await openStudio(page);
  await createCourse(page, "AI for sales");
  await writeLesson(page);
  await done(page);
  await openDetails(page);
  let letGo = () => {};
  const held = new Promise<void>(resolve => (letGo = resolve));
  await page.route("**/studio/**", async route => {
    if (route.request().method() === "POST") await held;
    await route.continue();
  });
  await page.getByRole("button", { name: "Review course" }).click();
  await expect(page.locator("[inert]").getByLabel("Course title")).toBeVisible();
  letGo();
  await expect(page).toHaveURL(/\/1\/$/);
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
    if (place !== preview) {
      await done(page);
      await publish(page);
    }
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
    const course = page.url();
    await checkLayout(page, { axe });
    await writeLesson(page);
    await expect(status(page)).toHaveText("Saved");
    await checkLayout(page, { axe });
    await done(page);
    await publish(page);
    await checkLayout(page, { axe });
    await page.goto(course);
    await editLesson(page);
    await page.getByLabel("Lesson summary").fill("Something else");
    await done(page);
    await expect(standing(page)).toContainText("Learners still see version 1.");
    await openDetails(page);
    await page.locator("summary", { hasText: "Versions" }).click();
    await checkLayout(page, { axe });
    await page.getByRole("button", { name: "Review changes" }).click();
    await expect(page.getByRole("region", { name: "Changes since version 1" })).toBeVisible();
    await checkLayout(page, { axe });
    for (const path of ["/studio/", "/courses/"]) {
      await page.goto(path);
      await checkLayout(page, { axe });
    }
  });
}
