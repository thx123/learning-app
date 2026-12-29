import type { Metadata } from "next";
import Link from "next/link";
import { readCourses } from "../../lib/courses";
import { coursePath } from "../../lib/paths";

export const metadata: Metadata = { title: "Courses" };

export default async function CoursesPage() {
  const courses = await readCourses();
  return (
    <main>
      <header>
        <h1>Courses</h1>
        <p>Free to read. With an account, you can answer the exercises and keep your progress.</p>
      </header>
      <ul className="lessons plain">
        {courses.map(({ id, title, summary, lessons }) => (
          <li key={id}>
            <Link href={coursePath(id)}>{title}</Link>
            <span>{summary}</span>
            <span>{lessons === 1 ? "1 lesson" : `${lessons} lessons`}</span>
          </li>
        ))}
      </ul>
    </main>
  );
}
