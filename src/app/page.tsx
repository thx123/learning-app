import Link from "next/link";
import { connection } from "next/server";
import { labLink } from "../lib/exercise";
import { firstExercise, labSize } from "../lib/lab";
import { COURSE, COURSES } from "../lib/paths";
import { FirstExercise } from "./first-exercise";

export default async function Home() {
  await connection(); // Reads DEMO_LINK on each visit, and not when the app is built.
  // Whoever has a demo link can come in, so it only shows here if DEMO_LINK says so, as `make dev` does.
  const demo = process.env.DEMO_LINK;
  const action = demo ? "next quiet" : "next"; // The studio stands out where it is offered.
  return (
    <main>
      <header>
        <h1>Learning App</h1>
        <p>
          {demo
            ? "Practice Python, learn how to use AI at work, or try making a course."
            : "Practice Python, and learn how to use AI at work."}
        </p>
      </header>
      {/* Preloading would ask the API for these pages on every visit to this one. */}
      <div className="choices">
        {demo && (
          <section className="card wide" aria-labelledby="studio">
            <h2 id="studio">Try making a course</h2>
            <p>
              Start with a sample course, check a lesson that AI drafted from an expert&apos;s notes, and publish it in
              your own private demo. No account needed.
            </p>
            <Link className="next" href={new URL(demo).pathname} prefetch={false}>
              Try the studio
            </Link>
          </section>
        )}
        <section className="card" aria-labelledby="ai">
          <h2 id="ai">Learn to use AI at work</h2>
          <p>
            Six short lessons on when to use AI, how to tell it what you need, and how to catch its mistakes. Free to
            read.
          </p>
          <Link className={action} href={COURSE} prefetch={false}>
            See the lessons
          </Link>
        </section>
        <section className="card" aria-labelledby="lab">
          <h2 id="lab">Practice Python</h2>
          <p>
            {labSize.topics} topics and {labSize.exercises} exercises. Python runs in your browser, and your progress is
            saved only there.
          </p>
          <a className={action} href={labLink()}>
            Open Python Lab
          </a>
        </section>
      </div>
      <p>
        <Link href={COURSES} prefetch={false}>
          All courses
        </Link>
      </p>
      <section className="sample" aria-labelledby="sample">
        <h2 id="sample">Try a Python question</h2>
        <FirstExercise exercise={firstExercise()} />
      </section>
    </main>
  );
}
