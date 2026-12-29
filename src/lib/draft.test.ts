import { expect, test } from "vitest";
import { emptyLesson, emptyQuestion, isComplete, move, startEditing, takeIds, toContent, type Content } from "./draft";

const choices = [
  { text: "Yes", why: "It is", correct: true },
  { text: "No", why: "It isn't", correct: false },
];
const content: Content = {
  title: "AI for sales",
  summary: "Sell",
  lessons: [{ id: "one", title: "One", summary: "First", body: "Text", exercises: [{ id: "q", prompt: "Is it?", choices }] }],
};

test("editing nothing changes nothing", () => {
  expect(toContent(startEditing(content))).toEqual(content);
});

test("new parts get their ids, even if they moved or were removed while saving", () => {
  const added = { ...emptyLesson(), title: "Two" };
  const extra = emptyQuestion();
  const start = startEditing(content);
  const first = { ...start.lessons[0]!, exercises: [...start.lessons[0]!.exercises, extra] };
  const sent = { ...start, lessons: [first, added] };
  const saved = toContent(sent);
  saved.lessons[1]!.id = "two";
  saved.lessons[0]!.exercises[1]!.id = "q2";
  saved.lessons[1]!.exercises[0]!.id = "q3";

  const later = emptyLesson();
  const now = { ...sent, title: "Typed later", lessons: [later, { ...added, title: "Two!" }, first] };
  const result = takeIds(now, sent, saved);
  expect(result.title).toBe("Typed later");
  expect(result.lessons.map(lesson => [lesson.id, lesson.title])).toEqual([
    ["", ""],
    ["two", "Two!"],
    ["one", "One"],
  ]);
  expect(result.lessons.map(lesson => lesson.exercises.map(question => question.id))).toEqual([[""], ["q3"], ["q", "q2"]]);
});

test("moving stops at the ends", () => {
  expect(move(["a", "b", "c"], 2, 0)).toEqual(["c", "a", "b"]);
  expect(move(["a", "b", "c"], 0, 1)).toEqual(["b", "a", "c"]);
  expect(move(["a", "b"], 0, -1)).toEqual(["a", "b"]);
  expect(move(["a", "b"], 1, 2)).toEqual(["a", "b"]);
});

test("the preview only shows questions that can be answered", () => {
  const question = { id: "q", prompt: "Is it?", choices };
  expect(isComplete(question)).toBe(true);
  expect(isComplete(emptyQuestion())).toBe(false);
  expect(isComplete({ ...question, prompt: " " })).toBe(false);
  expect(isComplete({ ...question, choices: choices.slice(1) })).toBe(false);
  expect(isComplete({ ...question, choices: [choices[0]!, choices[0]!] })).toBe(false);
  expect(isComplete({ ...question, choices: choices.map(choice => ({ ...choice, correct: false })) })).toBe(false);
});
