import type { Metadata } from "next";
import Link from "next/link";
import { readCourse } from "../../../lib/courses";
import { lessonPath } from "../../../lib/paths";

type Props = PageProps<"/courses/[course]">;

export async function generateMetadata({ params }: Props): Promise<Metadata> {
  const { title, summary } = await readCourse((await params).course);
  return { title, description: summary };
}

export default async function CoursePage({ params }: Props) {
  const course = await readCourse((await params).course);
  return (
    <main>
      <header>
        <h1>{course.title}</h1>
        <p>{course.summary}</p>
      </header>
      <ol className="lessons">
        {course.lessons.map(({ id, title, summary, exercises, solved }) => (
          <li key={id}>
            <Link href={lessonPath(course.id, id)}>{title}</Link>
            <span>{summary}</span>
            <span className={solved === exercises ? "done" : undefined}>
              {solved === exercises ? "Done" : `${solved} of ${exercises} solved`}
            </span>
          </li>
        ))}
      </ol>
    </main>
  );
}
