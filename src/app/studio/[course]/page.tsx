import type { Metadata } from "next";
import { readDraft } from "../../../lib/studio";
import { Editor } from "./editor";

export const metadata: Metadata = { title: "Edit a course" };

export default async function DraftPage({ params }: PageProps<"/studio/[course]">) {
  const draft = await readDraft((await params).course);
  return <Editor draft={draft} />;
}
