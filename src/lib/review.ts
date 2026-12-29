// Where a course is on its way to learners. Plain functions, so that they can be tested.
import type { components } from "./api-types";
import { findChanges, type Content } from "./draft";

type Schemas = components["schemas"];
type Draft = Schemas["DraftOut"];
type Version = Pick<Schemas["VersionOut"], "number" | "content" | "note" | "compared_with" | "changes">;

const isSame = (one: Content, other: Content) => !findChanges(one, other).text;

/** What the course's page suggests, and what its card says. `returned` is the newest version, if it was sent back. */
export function judge(draft: Draft, returned?: Pick<Version, "number" | "content">) {
  const { content, problems, published, unsent, versions } = draft;
  const [latest] = versions; // The newest comes first.
  const isUnchanged =
    latest?.state === "returned" && returned?.number === latest.number && isSame(returned.content, draft.content);
  const canReview = unsent && problems.length === 0 && !isUnchanged;

  let state: "live" | "waiting" | "returned" | "draft" = "draft";
  if (latest?.state === "waiting") state = "waiting";
  else if (published && !unsent) state = "live";
  else if (latest?.state === "returned") state = "returned";

  // The one blue button of the page, if there is a next step that works now.
  let next: "ai" | "review" | "decide" | "edit" | undefined;
  if (canReview) next = "review";
  else if (state === "live" || (!latest && content.lessons.length === 0)) next = "ai";
  else if (state === "waiting" && !unsent) next = "decide";
  else if (isUnchanged) next = "edit";
  return { state, next, canReview, isUnchanged };
}

/** A version's lessons, each with what the API says about it. There is nothing to compare a first version with. */
export function listChanges({ content, changes }: Pick<Version, "content" | "changes">) {
  // The API lists the course itself first, if that changed, then each lesson in order, then the removed ones.
  const kept = changes.filter(({ kind }) => kind !== "removed");
  const course = kept.length > content.lessons.length ? kept.shift() : undefined;
  return {
    course,
    lessons: content.lessons.map((lesson, i) => ({ lesson, number: i + 1, change: kept[i] })),
    removed: changes.filter(({ kind }) => kind === "removed"),
  };
}

// The fields on the course's page, which an address can point at.
export const TITLE = "course-title";
export const SUMMARY = "course-summary";

/** The one place that a note can be about, going by what that version changed. None if there are several. */
export function findPlace(version: Version, draft: Content) {
  const { course, lessons, removed } = listChanges(version);
  const touched = lessons.filter(({ change }) => change?.kind !== "same");
  if (removed.length) return undefined;
  if (course) {
    const lines = course.lines.filter(({ kind }) => kind !== "same").map(({ text }) => text);
    if (touched.length || lines.some(line => line.startsWith("Order: "))) return undefined;
    const field = lines.some(line => line.startsWith("Title: ")) ? TITLE : SUMMARY;
    return { label: "Edit the title and summary", field };
  }
  const id = touched.length === 1 ? touched[0]!.lesson.id : undefined;
  return id && draft.lessons.some(lesson => lesson.id === id) ? { label: "Edit the lesson", lesson: id } : undefined;
}

/** Whether a note can be about this lesson, because that version added or changed it. */
export const isAbout = (version: Version, lesson: string) =>
  listChanges(version).lessons.some(one => one.lesson.id === lesson && one.change?.kind !== "same");
