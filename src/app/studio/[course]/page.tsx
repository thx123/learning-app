import type { Metadata } from "next";
import { findLearner } from "../../../lib/api";
import { readDraft } from "../../../lib/studio";
import { Editor } from "./editor";

export const metadata: Metadata = { title: "Edit a course" };

export default async function DraftPage({ params, searchParams }: PageProps<"/studio/[course]">) {
  const { course } = await params;
  const { lesson } = await searchParams; // Which one to open first.
  const [draft, learner] = await Promise.all([readDraft(course), findLearner()]);
  return (
    <Editor draft={draft} open={typeof lesson === "string" ? lesson : undefined} isGuest={!!learner?.guest_until} />
  );
}
