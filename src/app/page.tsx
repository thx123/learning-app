import Link from "next/link";
import { connection } from "next/server";
import { labLink } from "../lib/exercise";
import { firstExercise, labSize } from "../lib/lab";
import { COURSE, COURSES } from "../lib/paths";
import { FirstExercise } from "./first-exercise";

const views = [
  { view: "learn", name: "Learn", text: `${labSize.topics} topics with short examples to run and change.` },
  { view: "review", name: "Review", text: `${labSize.cards} cards that come back after 1, 3, 7 and 21 days.` },
  { view: "practice", name: "Practice", text: `${labSize.exercises} exercises: predict, find the bug, write code.` },
  { view: "test", name: "Test", text: "Mixed questions, with a score for each topic." },
];

// Whoever has a demo link can come in, so it only shows here if DEMO_LINK says so, as `make dev` does.
function Demo({ link }: { link: string }) {
  return (
    <section className="card" aria-labelledby="demo">
      <h2 id="demo">Try the course studio</h2>
      <p>
        Turn an expert&apos;s notes into a lesson with AI, check where each sentence comes from, and publish it. Then
        take it as a learner. There is no account to create.
      </p>
      <Link className="next" href={link} prefetch={false}>
        Try the studio
      </Link>
    </section>
  );
}

export default async function Home() {
  await connection(); // Reads DEMO_LINK on each visit, and not when the app is built.
  const demo = process.env.DEMO_LINK;
  return (
    <main>
      <header>
        <h1>Learning App</h1>
        <p>Practice Python, and learn how to use AI at work.</p>
      </header>
      {demo && <Demo link={new URL(demo).pathname} />}
      <FirstExercise exercise={firstExercise()} />
      <section aria-labelledby="lab">
        <h2 id="lab">Python Lab</h2>
        <p>Python runs in your browser. There is nothing to install and no account to create.</p>
        <ul className="views">
          {views.map(({ view, name, text }) => (
            <li key={view}>
              <a href={labLink(view)}>{name}</a>
              <span>{text}</span>
            </li>
          ))}
        </ul>
      </section>
      <section aria-labelledby="ai">
        <h2 id="ai">AI skills for work</h2>
        <p>Six short lessons on when to use AI, how to tell it what you need, and how to catch its mistakes. Free to read. Create an account to save your answers.</p>
        {/* Preloading would ask the API for the course on every visit to this page. */}
        <Link className="next" href={COURSE} prefetch={false}>
          See the lessons
        </Link>
        <p>
          <Link href={COURSES} prefetch={false}>
            All courses
          </Link>
        </p>
      </section>
      <footer>Your progress in Python Lab is saved only in this browser.</footer>
    </main>
  );
}
