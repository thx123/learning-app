"use client";

import Link from "next/link";
import { replaceAt } from "../../../../../lib/draft";
import { draftPath } from "../../../../../lib/paths";
import { LessonFields } from "../../lesson-fields";
import { Preview } from "../../preview";
import { SaveStatus } from "../../save-status";
import { useDraft, type Draft } from "../../use-draft";

type Props = { draft: Draft; id: string; feedback?: { number: number; note: string } };

export function LessonEditor({ draft, id, feedback }: Props) {
  const { content, status, isLeaving, edit, follow } = useDraft(draft);
  const course = draftPath(draft.id);
  const index = content.lessons.findIndex(lesson => lesson.id === id);
  const lesson = content.lessons[index];
  if (!lesson) return null; // Only while the 404 page is on its way.
  return (
    <main>
      <p>
        <Link href={course}>Back to {content.title || "the course"}</Link>
      </p>
      <header>
        <h1>{lesson.title || "New lesson"}</h1>
      </header>
      {feedback && (
        <p className="card">
          Feedback on version {feedback.number}: “{feedback.note}”
        </p>
      )}
      <div className="panes" inert={isLeaving}>
        <LessonFields
          lesson={lesson}
          onChange={changed => edit({ ...content, lessons: replaceAt(content.lessons, index, changed) })}
        />
        <Preview lesson={lesson} />
      </div>
      {/* It stays at the bottom of the window. */}
      <div className="save">
        <SaveStatus {...status} />
        <button type="button" onClick={() => follow(course)} disabled={isLeaving}>
          Done
        </button>
      </div>
    </main>
  );
}
