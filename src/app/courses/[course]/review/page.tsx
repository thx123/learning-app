import type { Metadata } from "next";
import Link from "next/link";
import { redirect } from "next/navigation";
import { findLearner } from "../../../../lib/api";
import { readReview } from "../../../../lib/courses";
import { lessonPath, reviewPath, signInPath } from "../../../../lib/paths";
import { when } from "../../../../lib/when";
import { Quiz } from "../../quiz";
import { Skip } from "../../skip";

export const metadata: Metadata = { title: "Review" };

export default async function ReviewPage({ params }: PageProps<"/courses/[course]/review">) {
  const { course: id } = await params;
  const page = reviewPath(id);
  const [{ course, exercises, next_at, can_skip }, learner] = await Promise.all([readReview(id), findLearner()]);
  if (!learner) redirect(signInPath(page));
  return (
    <main>
      <p>
        <Link href={`/courses/${course.id}/`}>{course.title}</Link>
      </p>
      <h1>Review</h1>
      {exercises.length > 0 ? (
        <p>Answer from memory. What you know comes back later each time. What you miss comes back within a day.</p>
      ) : (
        <>
          <p>Nothing to review now.{next_at && ` The next question comes back ${when(next_at)}.`}</p>
          {can_skip && <Skip course={course.id} />}
        </>
      )}
      {exercises.map(({ lesson, ...exercise }) => (
        <section className="review" key={exercise.id} aria-label={exercise.prompt}>
          {/* It was solved before, but what counts here is today's answer. */}
          <Quiz exercise={{ ...exercise, solved: false }} page={page} learner={learner.email} />
          <p>
            From the lesson <Link href={lessonPath(course.id, lesson.id)}>{lesson.title}</Link>
          </p>
        </section>
      ))}
      <Link className="next" href={`/courses/${course.id}/`}>
        Back to the course
      </Link>
    </main>
  );
}
