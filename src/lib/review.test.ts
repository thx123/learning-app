import { expect, test } from "vitest";
import type { components } from "./api-types";
import type { Content } from "./draft";
import { findPlace, isAbout, judge, listChanges, SUMMARY, TITLE } from "./review";

type Schemas = components["schemas"];
type State = Schemas["VersionLink"]["state"];

const lesson = (id: string, title = id) => ({ id, title, summary: "", body: "", exercises: [] });
const course = (...lessons: Content["lessons"]): Content => ({ title: "AI for sales", summary: "Sell", lessons });
const one = course(lesson("one"));
const two = course(lesson("one"), lesson("two"));

const draft = (content: Content, about: Partial<Schemas["DraftOut"]>, ...states: State[]): Schemas["DraftOut"] => ({
  id: "ai-for-sales",
  revision: 1,
  content,
  problems: [],
  versions: states.map((state, i) => ({ number: states.length - i, state, sent_at: "", note: "" })),
  suggestions: [],
  published: false,
  unsent: true,
  ...about,
});
const problems = ["The course needs a summary."];
const published = true;
const unsent = false;

test.each([
  ["new and empty", draft(course(), { problems }), "draft", "ai"],
  ["half-written", draft(one, { problems }), "draft", undefined],
  ["ready", draft(one, {}), "draft", "review"],
  ["published", draft(one, { published, unsent }, "approved"), "live", "ai"],
  ["published, ready changes", draft(two, { published }, "approved"), "draft", "review"],
  ["published, unfinished changes", draft(two, { published, problems }, "approved"), "draft", undefined],
  ["published, every lesson removed", draft(course(), { published, problems }, "approved"), "draft", undefined],
  ["waiting", draft(two, { published, unsent }, "waiting", "approved"), "waiting", "decide"],
  ["waiting, never published", draft(two, { unsent }, "waiting"), "waiting", "decide"],
  ["waiting, newer changes", draft(one, {}, "waiting"), "waiting", "review"],
  ["waiting, unfinished changes", draft(one, { problems }, "waiting"), "waiting", undefined],
  ["sent back", draft(two, { published }, "returned", "approved"), "returned", "edit"],
  ["sent back, never published", draft(two, {}, "returned"), "returned", "edit"],
  ["sent back, changed", draft(one, {}, "returned"), "returned", "review"],
  ["sent back, unfinished changes", draft(one, { problems }, "returned"), "returned", undefined],
  ["sent back, then as learners see it", draft(one, { published, unsent }, "returned", "approved"), "live", "ai"],
  ["taken down", draft(one, {}, "approved"), "draft", "review"],
  ["taken down, unfinished", draft(one, { problems }, "approved"), "draft", undefined],
])("what comes next for a course that is %s", (_, course, state, next) => {
  const returned = { number: course.versions.length, content: two };
  const { canReview, ...found } = judge(course, returned);
  expect(found).toMatchObject({ state, next });
  expect(canReview).toBe(next === "review");
});

const change = (kind: Schemas["LessonChange"]["kind"], title = "", ...added: string[]) => ({
  title,
  kind,
  lines: added.map(text => ({ kind: "added" as const, text })),
});
const version = (content: Content, compared_with: number | null, ...changes: Schemas["LessonChange"][]) => ({
  number: 2,
  note: "Shorter.",
  content,
  compared_with,
  changes,
});

test("a note leads to the one place that it can be about", () => {
  const edited = version(two, 1, change("same"), change("changed"));
  expect(findPlace(edited, two)).toEqual({ label: "Edit the lesson", lesson: "two" });
  expect(findPlace(edited, one)).toBeUndefined(); // It was removed since.
  expect(findPlace(version(two, 1, change("changed"), change("new")), one)).toBeUndefined(); // Still two places.
  expect(findPlace(version(one, 1, change("changed"), change("removed")), one)).toBeUndefined();

  const itself = "The course itself";
  const field = (...lines: string[]) => findPlace(version(one, 1, change("changed", itself, ...lines), change("same")), one)?.field;
  expect(field("Title: AI", "Summary: Sell more")).toBe(TITLE);
  expect(field("Summary: Sell more")).toBe(SUMMARY);
  expect(field("Order: one / two")).toBeUndefined();
  expect(findPlace(version(one, 1, change("changed", itself, "Title: AI"), change("new")), one)).toBeUndefined();

  expect(findPlace(version(one, null), one)).toEqual({ label: "Edit the lesson", lesson: "one" }); // A first version.
  expect(findPlace(version(two, null), two)).toBeUndefined();
});

test("a note is only about lessons that the version added or changed", () => {
  const edited = version(two, 1, change("changed", "The course itself"), change("same"), change("new"), change("removed"));
  expect(isAbout(edited, "one")).toBe(false);
  expect(isAbout(edited, "two")).toBe(true);
  expect(isAbout(version(two, null), "one")).toBe(true);
  expect(isAbout(edited, "three")).toBe(false);
  expect(listChanges(edited).removed).toHaveLength(1);
});
