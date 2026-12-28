import type { Metadata } from "next";
import Link from "next/link";
import Markdown from "react-markdown";
import remarkGfm from "remark-gfm";
import { findLearner } from "../../../../lib/api";
import { readLesson } from "../../../../lib/courses";
import { lessonPath, signInPath } from "../../../../lib/paths";
import { Quiz } from "../../quiz";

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
      <article>
        <Markdown remarkPlugins={[remarkGfm]}>{lesson.body}</Markdown>
      </article>
      <section aria-labelledby="exercises">
        <h2 id="exercises">Try it</h2>
        {!learner && (
          <p>
            <Link href={signInPath(page)}>Sign in</Link> to answer and keep your progress.
          </p>
        )}
        {lesson.exercises.map(exercise => (
          <Quiz key={exercise.id} exercise={exercise} page={page} learner={learner?.email} />
        ))}
      </section>
      {next ? (
        <Link className="next" href={lessonPath(course.id, next.id)}>
          Next: {next.title}
        </Link>
      ) : (
        <Link className="next" href={`/courses/${course.id}/`}>
          Back to all lessons
        </Link>
      )}
    </main>
  );
}
