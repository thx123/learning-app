import "server-only";
import { notFound, redirect } from "next/navigation";
import { api, ApiError, type Schemas } from "./api";
import { draftPath, signInPath, STUDIO } from "./paths";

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

export const readDraft = (course: string) => read<Schemas["DraftOut"]>(address(course), draftPath(course));

export const readVersion = (course: string, version: string) =>
  read<Schemas["VersionOut"]>(`${address(course)}/versions/${encodeURIComponent(version)}`, `${draftPath(course)}${version}/`);
