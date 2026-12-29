export const COURSE = "/courses/ai-at-work/";

export const COURSES = "/courses/";

export const STUDIO = "/studio/";

export const coursePath = (course: string) => `/courses/${course}/`;

export const draftPath = (course: string) => `/studio/${course}/`;

export const editLessonPath = (course: string, lesson: string) =>
  `${draftPath(course)}lessons/${encodeURIComponent(lesson)}/`;

export const versionPath = (course: string, version: number) => `/studio/${course}/${version}/`;

export const aiPath = (course: string) => `/studio/${course}/ai/`;

export const suggestionPath = (course: string, id: string) => `${aiPath(course)}${id}/`;

export const lessonPath = (course: string, lesson: string) => `/courses/${course}/${lesson}/`;

export const reviewPath = (course: string) => `/courses/${course}/review/`;

export const signInPath = (next: string) => `/sign-in/?next=${encodeURIComponent(next)}`;

// Where to go after signing in. Anyone can put an address in a link to the sign-in page, so accept
// only pages of this app.
export function safeNext(next: unknown): string {
  if (typeof next !== "string" || !next.startsWith("/")) return COURSE;
  const here = "http://here.invalid";
  const url = URL.canParse(next, here) ? new URL(next, here) : undefined;
  // The second check is for addresses such as /.//example.com, which become //example.com.
  return url?.origin === here && !url.pathname.startsWith("//") ? url.pathname : COURSE;
}
