// Changes to a course while an editor writes it. Plain functions, so that they can be tested.
import type { components } from "./api-types";

type Schemas = components["schemas"];
export type Content = Schemas["Content"];

// Each lesson and question has a key of its own in the browser, because a new one has no id until
// the API has saved it.
export type EditedQuestion = Schemas["Question"] & { id: string; key: string };
export type EditedLesson = Omit<Schemas["LessonDraft"], "exercises"> & {
  id: string;
  key: string;
  exercises: EditedQuestion[];
};
export type Edited = Omit<Content, "lessons"> & { lessons: EditedLesson[] };

const newKey = () => crypto.randomUUID();

export const emptyChoice = () => ({ text: "", why: "", correct: false });

export const emptyQuestion = (): EditedQuestion => ({
  id: "",
  key: newKey(),
  prompt: "",
  choices: [{ ...emptyChoice(), correct: true }, emptyChoice()],
});

export const emptyLesson = (): EditedLesson => ({
  id: "",
  key: newKey(),
  title: "",
  summary: "",
  body: "",
  exercises: [emptyQuestion()],
});

// The ids serve as the first keys, so that the server and the browser draw the same page.
export const startEditing = (content: Content): Edited => ({
  ...content,
  lessons: content.lessons.map(lesson => ({
    ...lesson,
    id: lesson.id ?? "",
    key: lesson.id ?? "",
    exercises: lesson.exercises.map(question => ({ ...question, id: question.id ?? "", key: question.id ?? "" })),
  })),
});

export const toContent = ({ lessons, ...course }: Edited): Content => ({
  ...course,
  lessons: lessons.map(({ id, title, summary, body, exercises }) => ({
    id,
    title,
    summary,
    body,
    exercises: exercises.map(({ id, prompt, choices }) => ({ id, prompt, choices })),
  })),
});

// Takes over the ids that the API gave to what was sent. The editor may have typed more, or moved
// or removed a lesson, while the answer was on its way.
export function takeIds(now: Edited, sent: Edited, saved: Content): Edited {
  const ids = new Map<string, string>();
  sent.lessons.forEach((lesson, i) => {
    ids.set(lesson.key, saved.lessons[i]?.id ?? "");
    lesson.exercises.forEach((question, j) => ids.set(question.key, saved.lessons[i]?.exercises[j]?.id ?? ""));
  });
  return {
    ...now,
    lessons: now.lessons.map(lesson => ({
      ...lesson,
      id: ids.get(lesson.key) ?? lesson.id,
      exercises: lesson.exercises.map(question => ({ ...question, id: ids.get(question.key) ?? question.id })),
    })),
  };
}

export function move<T>(items: T[], from: number, to: number): T[] {
  if (to < 0 || to >= items.length) return items;
  const moved = items.filter((_, i) => i !== from);
  moved.splice(to, 0, items[from] as T);
  return moved;
}

export const replaceAt = <T,>(items: T[], index: number, item: T): T[] => items.map((old, i) => (i === index ? item : old));

export const removeAt = <T,>(items: T[], index: number): T[] => items.filter((_, i) => i !== index);

type Changes = {
  marks: Map<string, "New" | "Changed">; // by lesson
  text: string; // Such as "You added “Follow up once”." Empty if nothing changed.
};

const lists = new Intl.ListFormat("en");

/** What learners don't see yet. Both come from the API, so equal parts are written the same way. */
export function findChanges(published: Content, draft: Content): Changes {
  const before = new Map(published.lessons.map(lesson => [lesson.id, JSON.stringify(lesson)]));
  const now = new Set(draft.lessons.map(lesson => lesson.id));
  const added = draft.lessons.filter(({ id }) => !before.has(id));
  const changed = draft.lessons.filter(lesson => before.has(lesson.id) && before.get(lesson.id) !== JSON.stringify(lesson));
  const removed = published.lessons.filter(({ id }) => !now.has(id));
  const order = (lessons: Content["lessons"]) =>
    lessons.flatMap(({ id }) => (before.has(id) && now.has(id) ? [id] : [])).join();

  const say = (verb: string, lessons: Content["lessons"]) =>
    lessons.length === 0
      ? []
      : [`${verb} ${lessons.length > 1 ? `${lessons.length} lessons` : lessons[0]!.title ? `“${lessons[0]!.title}”` : "a lesson"}`];
  const parts = [
    ...say("added", added),
    ...say("changed", changed),
    ...say("removed", removed),
    ...(order(published.lessons) === order(draft.lessons) ? [] : ["changed the order of the lessons"]),
    ...(published.title === draft.title ? [] : ["changed the course title"]),
    ...(published.summary === draft.summary ? [] : ["changed the course summary"]),
  ];
  return {
    marks: new Map([
      ...added.map(({ id }) => [id ?? "", "New"] as const),
      ...changed.map(({ id }) => [id ?? "", "Changed"] as const),
    ]),
    text: parts.length ? `You ${lists.format(parts)}.` : "",
  };
}

// Whether the preview can show a question. The API says what is missing.
export function isComplete({ prompt, choices }: Schemas["Question"]): boolean {
  const texts = choices.map(choice => choice.text.trim());
  return (
    !!prompt.trim() &&
    texts.length > 1 &&
    texts.every(Boolean) &&
    new Set(texts).size === texts.length &&
    choices.filter(choice => choice.correct).length === 1
  );
}
