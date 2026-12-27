import { expect, test } from "vitest";
import { labLink } from "./exercise";
import { firstExercise, labSize } from "./lab";

test("the first exercise has one right answer, and it isn't listed first", () => {
  const { choices, answer } = firstExercise();
  expect(choices.filter(choice => choice === answer)).toHaveLength(1);
  expect(choices[0]).not.toBe(answer);
});

test("links point into the lab", () => {
  expect(labLink()).toBe("/python/");
  expect(labLink("review")).toBe("/python/#review");
});

test("the lab's size comes from its content", () => {
  expect(labSize.topics).toBeGreaterThan(0);
  expect(labSize.cards).toBeGreaterThan(labSize.topics);
  expect(labSize.exercises).toBeGreaterThan(labSize.topics);
});
