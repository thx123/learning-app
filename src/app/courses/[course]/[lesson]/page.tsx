import type { Metadata } from "next";
import Link from "next/link";
import { findLearner } from "../../../../lib/api";
import { readLesson } from "../../../../lib/courses";
import { lessonPath, signInPath } from "../../../../lib/paths";
import { LessonBody } from "../../lesson-body";
import { Questions } from "../../questions";

type Props = PageProps<"/courses/[course]/[lesson]">;

async function open({ params }: Props) {
  const { course, lesson } = await params;
  return readLesson(course, lesson);
}

export async function generateMetadata(props: Props): Promise<Metadata> {
  return { title: (await open(props)).title };
}

export default async function LessonPage(props: Props) {
  const [lesson, learner] = await Promise.all([open(props), findLearner()]);
  const { course, next } = lesson;
  const page = lessonPath(course.id, lesson.id);
  return (
    <main>
      <p>
        <Link href={`/courses/${course.id}/`}>{course.title}</Link>
      </p>
      <h1>{lesson.title}</h1>
      <LessonBody text={lesson.body} />
      <section aria-labelledby="exercises">
        <h2 id="exercises">Try it</h2>
        {!learner && (
          <p>
            <Link href={signInPath(page)}>Sign in</Link> to answer and keep your progress.
          </p>
        )}
        <Questions key={lesson.id} exercises={lesson.exercises} page={page} learner={learner?.email}>
          {next ? (
            <Link className="next" href={lessonPath(course.id, next.id)}>
              Next: {next.title}
            </Link>
          ) : (
            <Link className="next" href={`/courses/${course.id}/`}>
              Back to all lessons
            </Link>
          )}
        </Questions>
      </section>
    </main>
  );
}
