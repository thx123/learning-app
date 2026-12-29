import type { Metadata } from "next";
import Link from "next/link";
import { findLearner, type Schemas } from "../../../../lib/api";
import { coursePath, draftPath } from "../../../../lib/paths";
import { readVersion } from "../../../../lib/studio";
import { LessonBody } from "../../../courses/lesson-body";
import { states } from "../../states";
import { DecisionForm } from "./decision-form";

export const metadata: Metadata = { title: "Review a version" };

const kinds = { new: "New", changed: "Changed", same: "No changes", removed: "Removed" };
const marks = { same: " ", added: "+", removed: "−" };

function Changes({ since, changes }: { since: number; changes: Schemas["LessonChange"][] }) {
  return (
    <section className="card" aria-labelledby="changes">
      <h2 id="changes">Changes since version {since}</h2>
      <ul className="lessons plain">
        {changes.map(({ title, kind, lines }, i) => (
          <li key={i}>
            <strong>{title}</strong>
            <span>{kinds[kind]}</span>
            {lines.length > 0 && (
              <details open>
                <summary>What changed</summary>
                <ul className="lines">
                  {lines
                    .filter(line => line.kind !== "same")
                    .map((line, j) => (
                      <li key={j} data-kind={line.kind}>
                        <span aria-hidden="true">{marks[line.kind]} </span>
                        <span className="hidden">{line.kind === "added" ? "Added: " : "Removed: "}</span>
                        {line.text || "(an empty line)"}
                      </li>
                    ))}
                </ul>
              </details>
            )}
          </li>
        ))}
      </ul>
    </section>
  );
}

export default async function VersionPage({ params }: PageProps<"/studio/[course]/[version]">) {
  const { course, version: asked } = await params;
  const [version, learner] = await Promise.all([readVersion(course, asked), findLearner()]);
  const { number, state, content, sent_by, decided_by, note, compared_with, changes, restarts } = version;
  return (
    <main className="narrow">
      <p>
        <Link href={draftPath(course)}>Back to the draft</Link>
      </p>
      <header>
        <h1>{content.title}</h1>
        <p>{content.summary}</p>
      </header>
      <section className="card" aria-labelledby="state">
        <h2 id="state">
          Version {number}: {states[state].toLowerCase()}
        </h2>
        <p>Sent by {sent_by ?? "a deleted account"}.</p>
        {state !== "waiting" && state !== "replaced" && (
          <p>
            {state === "approved" ? "Approved" : "Sent back"} by {decided_by ?? "a deleted account"}.
          </p>
        )}
        {note && <p>“{note}”</p>}
        {state === "waiting" && (
          <>
            <p>
              {learner?.guest_until
                ? "In this demo, you are the reviewer too. Approve it to publish it."
                : "Learners see it once an editor approves it. You can do that too."}
            </p>
            <DecisionForm course={course} version={number} />
          </>
        )}
        {state === "approved" && (
          <p>
            <Link href={coursePath(course)}>See the course</Link>
          </p>
        )}
      </section>
      {compared_with && <Changes since={compared_with} changes={changes} />}
      {content.lessons.map((lesson, i) => (
        <section className="review-lesson" key={lesson.id} aria-label={lesson.title}>
          <h2>
            {i + 1}. {lesson.title}
          </h2>
          <p>{lesson.summary}</p>
          <LessonBody text={lesson.body} />
          {lesson.exercises.map(question => (
            <div className="card" key={question.id}>
              <h3>{question.prompt}</h3>
              {question.id && restarts.includes(question.id) && (
                <p className="hint">This now asks something else, so learners start it again.</p>
              )}
              <ul className="answers">
                {question.choices.map(choice => (
                  <li key={choice.text}>
                    <strong className={choice.correct ? "done" : undefined}>{choice.correct ? "Right" : "Wrong"}:</strong>{" "}
                    {choice.text}
                    <span>{choice.why}</span>
                  </li>
                ))}
              </ul>
            </div>
          ))}
        </section>
      ))}
    </main>
  );
}
