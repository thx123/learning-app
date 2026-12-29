import type { Metadata } from "next";
import Link from "next/link";
import { readCourse } from "../../../lib/courses";
import type { Schemas } from "../../../lib/api";
import { lessonPath, reviewPath } from "../../../lib/paths";
import { when } from "../../../lib/when";
import { Skip } from "../skip";

type Props = PageProps<"/courses/[course]">;

export async function generateMetadata({ params }: Props): Promise<Metadata> {
  const { title, summary } = await readCourse((await params).course);
  return { title, description: summary };
}

type NextProps = { course: string; next: NonNullable<Schemas["CourseOut"]["next"]>; canSkip: boolean };

function NextStep({ course, next, canSkip }: NextProps) {
  return (
    <section className="card" aria-labelledby="next">
      <h2 id="next">What to do next</h2>
      {next.kind === "review" && (
        <>
          <p>
            {next.exercises === 1 ? "1 question is" : `${next.exercises} questions are`} due for review. Answer before you
            forget.
          </p>
          <Link className="next" href={reviewPath(course)}>
            Start the review
          </Link>
        </>
      )}
      {next.kind === "lesson" && (
        <>
          <p>This is the first lesson you haven&apos;t finished.</p>
          <Link className="next" href={lessonPath(course, next.lesson.id)}>
            {next.lesson.title}
          </Link>
        </>
      )}
      {next.kind === "rest" && <p>You&apos;ve solved every exercise. The next review is {when(next.review_at)}.</p>}
      {canSkip && <Skip course={course} quiet={next.kind === "lesson"} />}
    </section>
  );
}

function progress({ solved, exercises, mastery }: Schemas["LessonSummary"]) {
  if (mastery === 1) return "Mastered";
  const state = solved === exercises ? "Done" : `${solved} of ${exercises} solved`;
  return `${state}${mastery > 0 ? `, ${Math.round(mastery * 100)}% mastered` : ""}`;
}

export default async function CoursePage({ params }: Props) {
  const course = await readCourse((await params).course);
  return (
    <main>
      <header>
        <h1>{course.title}</h1>
        <p>{course.summary}</p>
      </header>
      {course.next && <NextStep course={course.id} next={course.next} canSkip={course.can_skip} />}
      <ol className="lessons">
        {course.lessons.map(lesson => (
          <li key={lesson.id}>
            <Link href={lessonPath(course.id, lesson.id)}>{lesson.title}</Link>
            <span>{lesson.summary}</span>
            <span className={lesson.solved === lesson.exercises ? "done" : undefined}>{progress(lesson)}</span>
          </li>
        ))}
      </ol>
      {course.next && (
        <p className="hint">
          To master a lesson, answer each question right three times in a row. After the first time, an answer counts only when
          the question is due for review.
        </p>
      )}
    </main>
  );
}
