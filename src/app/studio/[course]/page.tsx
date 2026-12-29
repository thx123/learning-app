import type { Metadata } from "next";
import { readDraft } from "../../../lib/studio";
import { Editor } from "./editor";

export const metadata: Metadata = { title: "Edit a course" };

export default async function DraftPage({ params, searchParams }: PageProps<"/studio/[course]">) {
  const draft = await readDraft((await params).course);
  const { lesson } = await searchParams; // Which one to open first.
  return <Editor draft={draft} open={typeof lesson === "string" ? lesson : undefined} />;
}
