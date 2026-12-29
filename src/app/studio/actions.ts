"use server";

import { refresh } from "next/cache";
import { redirect } from "next/navigation";
import { api, ApiError, type Schemas } from "../../lib/api";
import { draftPath, suggestionPath } from "../../lib/paths";

export type Problem = { problem: string };

// The API checks who is asking, each time.
async function change<T>(path: string, body: unknown): Promise<T | Problem> {
  try {
    return await api<T>(path, body);
  } catch (error) {
    if (!(error instanceof ApiError)) return { problem: "That didn't work. Try again in a moment." };
    // No redirect to the sign-in page, because the work on this one isn't saved yet.
    if (error.status === 401) return { problem: "You are signed out. Sign in again in another tab, then try again here." };
    if (error.status === 422) return { problem: "That text is too long, or has a character that can't be saved." };
    return { problem: error.message };
  }
}

const address = (course: string) => `/studio/courses/${encodeURIComponent(course)}`;

export async function createCourse(_: Partial<Problem>, form: FormData): Promise<Partial<Problem>> {
  const title = String(form.get("title") ?? "");
  const reply = await change<Schemas["DraftOut"]>("/studio/courses", { title });
  if ("problem" in reply) return reply;
  redirect(draftPath(reply.id));
}

// Without this, the browser's Back button shows the draft as it was before.
async function refreshAfterwards<T extends object>(work: Promise<T | Problem>): Promise<T | Problem> {
  const reply = await work;
  if (!("problem" in reply)) refresh();
  return reply;
}

export async function saveDraft(course: string, revision: number, content: Schemas["Content"]) {
  return refreshAfterwards(change<Schemas["DraftOut"]>(address(course), { revision, content }));
}

export async function sendForReview(course: string, revision: number) {
  return refreshAfterwards(change<Schemas["VersionLink"]>(`${address(course)}/versions`, { revision }));
}

export async function decide(course: string, version: number, _: Partial<Problem>, form: FormData): Promise<Partial<Problem>> {
  const reply = await change<Schemas["VersionOut"]>(
    `${address(course)}/versions/${encodeURIComponent(version)}/decision`,
    { approve: form.get("decision") === "approve", note: String(form.get("note") ?? "") },
  );
  refresh();
  return "problem" in reply ? reply : {};
}

export async function takeDown(course: string): Promise<Partial<Problem>> {
  const reply = await change<Schemas["DraftOut"]>(`${address(course)}/take-down`, {});
  refresh();
  return "problem" in reply ? reply : {};
}

const suggestion = (course: string, id: string) => `${address(course)}/suggestions/${encodeURIComponent(id)}`;

// These two answer where to go, instead of redirecting, so that the form can tell a lost connection
// from a success.
export async function suggestLesson(course: string, form: Schemas["NewSuggestion"]): Promise<Problem | { next: string }> {
  const reply = await change<Schemas["SuggestionOut"]>(`${address(course)}/suggestions`, form);
  return "id" in reply ? { next: suggestionPath(course, reply.id) } : reply;
}

export async function addToCourse(
  course: string,
  id: string,
  keep: Schemas["Keep"],
): Promise<Problem | { next: string }> {
  const reply = await change<Schemas["Added"]>(`${suggestion(course, id)}/add`, keep);
  if ("problem" in reply) return reply;
  return { next: `${draftPath(course)}?lesson=${encodeURIComponent(reply.lesson_id)}` };
}

export async function askAgain(course: string, id: string, round: number, note: string): Promise<Partial<Problem>> {
  return refreshAfter(`${suggestion(course, id)}/again`, { round, note });
}

export async function discardSuggestion(course: string, id: string, round: number): Promise<Partial<Problem>> {
  return refreshAfter(`${suggestion(course, id)}/discard`, { round });
}

async function refreshAfter(path: string, body: unknown): Promise<Partial<Problem>> {
  const reply = await change<Schemas["SuggestionOut"]>(path, body);
  refresh();
  return "id" in reply ? {} : reply;
}
