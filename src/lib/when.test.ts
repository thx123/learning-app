import { expect, test } from "vitest";
import { when } from "./when";

test("a time is described by whole days", () => {
  const now = Date.parse("2026-01-01T21:00:00Z");
  expect(when("2026-01-02T13:00:00Z", now)).toBe("within a day");
  expect(when("2026-01-04T13:00:00Z", now)).toBe("in 3 days");
  expect(when("2026-01-01T20:00:00Z", now)).toBe("within a day"); // Came due while the page loaded.
});
