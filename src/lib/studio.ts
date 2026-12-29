import "server-only";
import { notFound, redirect } from "next/navigation";
import { api, ApiError, type Schemas } from "./api";
import { draftPath, signInPath, STUDIO } from "./paths";

// The API decides who is an editor. To everyone else, these pages don't exist.
async function read<T>(path: string, page: string): Promise<T> {
  try {
    return await api<T>(path);
  } catch (error) {
    if (error instanceof ApiError && error.status === 401) redirect(signInPath(page));
    if (error instanceof ApiError && [403, 404, 422].includes(error.status)) notFound();
    throw error;
  }
}

const address = (course: string) => `/studio/courses/${encodeURIComponent(course)}`;

export const readDrafts = () => read<Schemas["DraftLink"][]>("/studio/courses", STUDIO);

export const readDraft = (course: string) => read<Schemas["DraftOut"]>(address(course), draftPath(course));

export const readVersion = (course: string, version: string) =>
  read<Schemas["VersionOut"]>(`${address(course)}/versions/${encodeURIComponent(version)}`, `${draftPath(course)}${version}/`);
