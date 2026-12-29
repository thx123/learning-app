import type { Metadata } from "next";
import { notFound } from "next/navigation";
import { editLessonPath } from "../../../../../lib/paths";
import { readDraft } from "../../../../../lib/studio";
import { LessonEditor } from "./lesson-editor";

export const metadata: Metadata = { title: "Edit a lesson" };

export default async function LessonPage({ params }: PageProps<"/studio/[course]/lessons/[lesson]">) {
  const { course, lesson } = await params;
  const draft = await readDraft(course, editLessonPath(course, lesson));
  if (!draft.content.lessons.some(({ id }) => id === lesson)) notFound();
  return <LessonEditor key={lesson} draft={draft} id={lesson} />;
}
