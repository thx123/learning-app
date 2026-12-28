import { expect, test } from "vitest";
import { when } from "./when";

test.each([
  ["2026-01-01T20:59:00Z", "within an hour"], // Came due while the page loaded.
  ["2026-01-01T21:05:00Z", "within an hour"],
  ["2026-01-02T13:00:00Z", "in 16 hours"],
  ["2026-01-02T22:00:00Z", "in 25 hours"],
  ["2026-01-04T13:00:00Z", "in 3 days"],
  ["2026-01-08T13:00:00Z", "in 7 days"],
])("%s is described as %s", (time, words) => {
  expect(when(time, Date.parse("2026-01-01T21:00:00Z"))).toBe(words);
});
