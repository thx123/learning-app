import type { Metadata } from "next";
import Link from "next/link";
import { draftPath } from "../../../../lib/paths";
import { readAi, readDraft } from "../../../../lib/studio";
import { SourceForm } from "./source-form";

export const metadata: Metadata = { title: "Draft a lesson with AI" };

export default async function AiPage({ params }: PageProps<"/studio/[course]/ai">) {
  const { course } = await params;
  const [draft, ai] = await Promise.all([readDraft(course), readAi(course)]);
  return (
    <main className="narrow short">
      <p>
        <Link href={draftPath(course)}>Back to {draft.content.title || "the draft"}</Link>
      </p>
      <header>
        <h1>Draft a lesson with AI</h1>
        <p>
          Give it something that an expert wrote. AI drafts one lesson from it, and shows the passage behind each
          sentence. You decide what goes into the course.
        </p>
      </header>
      <SourceForm course={course} ai={ai} />
    </main>
  );
}
