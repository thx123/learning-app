import type { Metadata } from "next";
import Link from "next/link";
import { findLearner, type Schemas } from "../../../lib/api";
import { readCourse } from "../../../lib/courses";
import { COURSES, lessonPath, STUDIO } from "../../../lib/paths";

type Props = PageProps<"/courses/[course]">;

export async function generateMetadata({ params }: Props): Promise<Metadata> {
  const { title, summary } = await readCourse((await params).course);
  return { title, description: summary };
}

type NextProps = {
  course: string;
  next: NonNullable<Schemas["CourseOut"]["next"]>;
  isEditor: boolean;
};

function NextStep({ course, next, isEditor }: NextProps) {
  if (next.kind === "finished") {
    return (
      <section className="card finished" aria-labelledby="next">
        <h2 id="next">Congratulations!</h2>
        <p>You finished the course.</p>
        <Link className="next" href={isEditor ? STUDIO : COURSES}>
          {isEditor ? "Back to the studio" : "See all courses"}
        </Link>
      </section>
    );
  }
  return (
    <section className="card" aria-labelledby="next">
      <h2 id="next">What to do next</h2>
      <p>This is the first lesson you haven&apos;t finished.</p>
      <Link className="next" href={lessonPath(course, next.lesson.id)}>
        {next.lesson.title}
      </Link>
    </section>
  );
}

const progress = ({ solved, exercises }: Schemas["LessonSummary"]) =>
  solved === exercises ? "Done" : `${solved} of ${exercises} solved`;

export default async function CoursePage({ params }: Props) {
  const [course, learner] = await Promise.all([readCourse((await params).course), findLearner()]);
  return (
    <main>
      <header>
        <h1>{course.title}</h1>
        <p>{course.summary}</p>
      </header>
      {course.next && <NextStep course={course.id} next={course.next} isEditor={!!learner?.editor} />}
      <ol className="lessons">
        {course.lessons.map(lesson => (
          <li key={lesson.id}>
            <Link href={lessonPath(course.id, lesson.id)}>{lesson.title}</Link>
            <span>{lesson.summary}</span>
            <span className={lesson.solved === lesson.exercises ? "done" : undefined}>{progress(lesson)}</span>
          </li>
        ))}
      </ol>
    </main>
  );
}
