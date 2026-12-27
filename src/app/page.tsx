import { labLink } from "../lib/exercise";
import { firstExercise, labSize } from "../lib/lab";
import { FirstExercise } from "./first-exercise";

const views = [
  { view: "learn", name: "Learn", text: `${labSize.topics} topics with short examples to run and change.` },
  { view: "review", name: "Review", text: `${labSize.cards} cards that come back after 1, 3, 7 and 21 days.` },
  { view: "practice", name: "Practice", text: `${labSize.exercises} exercises: predict, find the bug, write code.` },
  { view: "test", name: "Test", text: "Mixed questions, with a score for each topic." },
];

export default function Home() {
  return (
    <main>
      <header>
        <h1>Learning App</h1>
        <p>Learn Python by working things out, then see each idea again before you forget it.</p>
      </header>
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
      <footer>Your progress is saved only in this browser.</footer>
    </main>
  );
}
