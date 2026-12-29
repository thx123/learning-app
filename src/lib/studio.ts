import "server-only";
import { notFound, redirect } from "next/navigation";
import { api, ApiError, type Schemas } from "./api";
import { aiPath, draftPath, signInPath, STUDIO, suggestionPath } from "./paths";

// The API decides who is an editor. Everyone else is told so on the studio's first page.
async function read<T>(path: string, page: string): Promise<T> {
  try {
    return await api<T>(path);
  } catch (error) {
    if (error instanceof ApiError && error.status === 401) redirect(signInPath(page));
    if (error instanceof ApiError && error.status === 403 && page !== STUDIO) redirect(STUDIO);
    if (error instanceof ApiError && [404, 422].includes(error.status)) notFound();
    throw error;
  }
}

const address = (course: string) => `/studio/courses/${encodeURIComponent(course)}`;

/** Null if the learner isn't an editor. */
export async function readDrafts() {
  try {
    return await read<Schemas["DraftLink"][]>("/studio/courses", STUDIO);
  } catch (error) {
    if (error instanceof ApiError && error.status === 403) return null;
    throw error;
  }
}

// `page` is where to go after signing in.
export const readDraft = (course: string, page = draftPath(course)) => read<Schemas["DraftOut"]>(address(course), page);

export const readVersion = (course: string, version: string) =>
  read<Schemas["VersionOut"]>(`${address(course)}/versions/${encodeURIComponent(version)}`, `${draftPath(course)}${version}/`);

export const readAi = (course: string) => read<Schemas["AiInfo"]>("/studio/ai", aiPath(course));

export const readSuggestion = (course: string, id: string) =>
  read<Schemas["SuggestionOut"]>(`${address(course)}/suggestions/${encodeURIComponent(id)}`, suggestionPath(course, id));
