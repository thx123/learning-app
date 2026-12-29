import type { Metadata } from "next";
import { redirect } from "next/navigation";
import { editLessonPath } from "../../../lib/paths";
import { readDraft, readVersion } from "../../../lib/studio";
import { Editor } from "./editor";

export const metadata: Metadata = { title: "Edit a course" };

export default async function DraftPage({ params, searchParams }: PageProps<"/studio/[course]">) {
  const { course } = await params;
  const { lesson } = await searchParams; // From an old link. Lessons have pages of their own now.
  if (typeof lesson === "string") redirect(editLessonPath(course, lesson));
  const draft = await readDraft(course);
  const live = draft.published && draft.versions.find(({ state }) => state === "approved");
  return <Editor draft={draft} live={live ? await readVersion(course, String(live.number)) : undefined} />;
}
