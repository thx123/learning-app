import type { Metadata } from "next";
import Link from "next/link";
import { COURSES, draftPath, versionPath } from "../../lib/paths";
import { readDrafts } from "../../lib/studio";
import { NewCourse } from "./new-course";

export const metadata: Metadata = { title: "Studio" };

export default async function StudioPage() {
  const drafts = await readDrafts();
  if (!drafts) {
    return (
      <main className="narrow">
        <h1>Your account can&apos;t edit courses yet</h1>
        <p>
          You are signed in, but only editors can use the studio. Ask the person who runs this app to make you an
          editor, then reload this page.
        </p>
        <p>If you run it yourself, the README shows how, under &ldquo;The studio&rdquo;.</p>
        <p>
          <Link href={COURSES}>See the courses</Link>
        </p>
      </main>
    );
  }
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
            {/* Not prefetched, because the list can be long. */}
            <Link href={draftPath(id)} prefetch={false}>
              {title || "Untitled"}
            </Link>
            <span>
              {lessons === 1 ? "1 lesson" : `${lessons} lessons`}
              {published ? ", published" : ", not published"}
            </span>
            {waiting && (
              <Link className="waiting" href={versionPath(id, waiting)} prefetch={false}>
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
