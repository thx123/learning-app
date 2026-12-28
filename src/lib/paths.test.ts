import { expect, test } from "vitest";
import { COURSE, lessonPath, safeNext, signInPath } from "./paths";

test("signing in returns to the page it started from", () => {
  const lesson = lessonPath("ai-at-work", "choose-the-task");
  const next = new URL(signInPath(lesson), "http://localhost").searchParams.get("next");
  expect(safeNext(next)).toBe(lesson);
});

test.each([
  undefined,
  ["/a", "/b"],
  "",
  "https://example.com/",
  "//example.com",
  "/\\example.com",
  "/\t/example.com",
  "/.//example.com",
  "javascript:alert(1)",
])("signing in never leads to %j", next => {
  expect(safeNext(next)).toBe(COURSE);
});
