// Reads what the home page needs from Python Lab's own content, so the two can't disagree.
// Import it only in server code: it loads every topic.
import comprehensions from "../../public/python/content/topics/comprehensions.js";
import { topics } from "../../public/python/content/topics/index.js";
import type { Exercise } from "./exercise";

const count = (lists: (readonly unknown[])[]) => lists.reduce((sum, list) => sum + list.length, 0);

export const labSize = {
  topics: topics.length,
  cards: count(topics.map(topic => topic.cards)),
  exercises: count(topics.map(topic => topic.exercises)),
};

// The exercise that greets a new visitor. It needs no download, because nothing has to run.
export function firstExercise(): Exercise {
  const id = "read-comprehension";
  const exercise = comprehensions.exercises.find(item => item.id === id);
  const version = exercise?.versions[0];
  const hint = exercise?.hints[0];
  if (!exercise || !hint || !version || !("choices" in version) || !version.choices) {
    throw new Error(`Python Lab no longer has a multiple choice exercise called ${id}.`);
  }
  const { code, choices, why } = version;
  const answer = choices[0]; // The lab always lists the right choice first.
  if (!answer) throw new Error(`${id} has no choices.`);
  // Sorted, not shuffled: the server and the browser must draw the same order.
  return { id, title: exercise.title, hint, code, choices: choices.toSorted(), answer, why };
}
