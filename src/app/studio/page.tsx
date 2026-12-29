import type { Metadata } from "next";
import Link from "next/link";
import { draftPath, versionPath } from "../../lib/paths";
import { readDrafts } from "../../lib/studio";
import { NewCourse } from "./new-course";

export const metadata: Metadata = { title: "Studio" };

export default async function StudioPage() {
  const drafts = await readDrafts();
  return (
    <main>
      <header>
        <h1>Studio</h1>
        <p>Write a course, check it, and publish it. Learners see a version only after an editor approves it.</p>
      </header>
      <NewCourse />
      <ul className="lessons plain">
        {drafts.map(({ id, title, lessons, waiting, published }) => (
          <li key={id}>
            <Link href={draftPath(id)}>{title || "Untitled"}</Link>
            <span>
              {lessons === 1 ? "1 lesson" : `${lessons} lessons`}
              {published ? ", published" : ", not published"}
            </span>
            {waiting && (
              <Link className="waiting" href={versionPath(id, waiting)}>
                Review version {waiting}
              </Link>
            )}
          </li>
        ))}
      </ul>
      {drafts.length === 0 && <p>No courses yet. The course from the files isn&apos;t listed here.</p>}
    </main>
  );
}
