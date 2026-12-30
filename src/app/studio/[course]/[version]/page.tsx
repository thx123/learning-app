import type { Metadata } from "next";
import Link from "next/link";
import { findLearner, type Schemas } from "../../../../lib/api";
import { coursePath, draftPath, editLessonPath, lessonPath, versionPath } from "../../../../lib/paths";
import { findPlace, listChanges } from "../../../../lib/review";
import { readDraft, readVersion } from "../../../../lib/studio";
import { LessonBody } from "../../../courses/lesson-body";
import { temporalUi, WorkflowLink } from "../../workflow-link";
import { DecisionForm } from "./decision-form";
import { Heading } from "./heading";

export const metadata: Metadata = { title: "Review a version" };

const kinds = { new: "New", changed: "Changed", removed: "Removed" };
const marks = { same: " ", added: "+", removed: "−" };

function Lines({ lines }: { lines: Schemas["Difference"][] }) {
  return (
    <ul className="lines">
      {lines
        .filter(line => line.kind !== "same")
        .map((line, i) => (
          <li key={i} data-kind={line.kind}>
            <span aria-hidden="true">{marks[line.kind]} </span>
            <span className="hidden">{line.kind === "added" ? "Added: " : "Removed: "}</span>
            {line.text || "(an empty line)"}
          </li>
        ))}
    </ul>
  );
}

function WholeLesson({ lesson }: { lesson: Schemas["LessonDraft"] }) {
  return (
    <>
      <p>{lesson.summary}</p>
      <LessonBody text={lesson.body} />
      {lesson.exercises.map(question => (
        <div className="card" key={question.id}>
          <h3>{question.prompt}</h3>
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
    </>
  );
}

type LessonProps = {
  lesson: Schemas["LessonDraft"];
  number: number;
  change?: Schemas["LessonChange"]; // None if there is nothing to compare with.
  restarts: string[];
};

function Lesson({ lesson, number, change, restarts }: LessonProps) {
  return (
    <section className="review-lesson" aria-label={lesson.title}>
      <h3>
        {number}. {lesson.title}{" "}
        {change && change.kind !== "same" && <span className="tag">{kinds[change.kind]}</span>}
      </h3>
      {lesson.exercises
        .filter(question => question.id && restarts.includes(question.id))
        .map(question => (
          <p className="hint" key={question.id}>
            This now asks something else, so learners start it again: “{question.prompt}”
          </p>
        ))}
      {change?.kind === "changed" ? (
        <>
          <Lines lines={change.lines} />
          <details>
            <summary>The whole lesson</summary>
            <WholeLesson lesson={lesson} />
          </details>
        </>
      ) : (
        <WholeLesson lesson={lesson} />
      )}
    </section>
  );
}

export default async function VersionPage({ params }: PageProps<"/studio/[course]/[version]">) {
  const { course, version: asked } = await params;
  const version = await readVersion(course, asked); // First, so that signing in leads back here.
  const [draft, learner] = await Promise.all([readDraft(course), findLearner()]);
  const { number, state, content, sent_by, decided_by, note, compared_with, restarts, workflow_id } = version;
  const isGuest = !!learner?.guest_until;

  const { course: courseChange, removed, ...listed } = listChanges(version);
  const lessons = listed.lessons.map(one => ({ ...one, restarts }));
  const same = lessons.filter(({ change }) => change?.kind === "same");
  const shown = lessons.filter(({ change }) => change?.kind !== "same");

  // Learners see the latest approved version, unless the course was taken down.
  const latest = draft.versions.find(one => one.state === "approved")?.number; // The newest comes first.
  const live = state === "approved" && draft.published && number === latest;

  let heading = `Review version ${number}`;
  let standing = "Learners don't see this yet.";
  let newer: number | undefined;
  if (state === "returned") {
    heading = `Version ${number} was sent back`;
    standing = "Learners don't see it.";
  } else if (state === "replaced") {
    heading = `Version ${number} was replaced`;
    standing = "A newer version was sent before anyone decided on this one. Learners never saw it.";
    newer = draft.versions[0]?.number;
  } else if (live) {
    heading = `Version ${number} is live`;
    standing = "Learners see it now.";
  } else if (state === "approved") {
    heading = `Version ${number} was approved`;
    standing = "The course was taken down, so learners don't see it.";
    if (draft.published) standing = `Learners see version ${latest} now.`;
    if (number !== latest) newer = latest;
  }

  // Where to go once it is live: to what is new, to the one thing that changed, or else to the course.
  const added = compared_with
    ? lessons.find(({ change }) => change?.kind === "new")
    : lessons.length === 1
      ? lessons[0]
      : undefined;
  const changed = lessons.filter(({ change }) => change?.kind === "changed");
  let next = { href: coursePath(course), label: "See the course" };
  if (added) next = { href: lessonPath(course, added.lesson.id), label: "Try the new lesson" };
  else if (changed.length === 1) {
    next = { href: lessonPath(course, changed[0]!.lesson.id), label: "Try the changed lesson" };
  }

  // Where to make the changes that the note asks for. An older note is no longer what to work on.
  const canEdit = state === "returned" && number === draft.versions[0]?.number;
  const place = findPlace(version, draft.content);
  let edit = draftPath(course);
  if (place?.lesson) edit = editLessonPath(course, place.lesson);
  else if (place?.field) edit += `#${place.field}`;

  return (
    <main className="narrow version">
      <p>
        <Link href={draftPath(course)}>Back to {content.title}</Link>
      </p>
      <header>
        <Heading text={heading} />
        <p>{standing}</p>
        {state === "waiting" && draft.unsent && (
          <p>
            <Link href={draftPath(course)}>The course</Link> has newer changes that are not in this version.
          </p>
        )}
      </header>
      {state !== "waiting" && (
        <div className="outcome">
          {note && <p>“{note}”</p>}
          {canEdit && (
            <>
              <p>
                <Link className="next" href={edit}>
                  {place?.label ?? "Edit the course"}
                </Link>
              </p>
              <p className="hint">You edit the draft. Version {number} stays as it was.</p>
            </>
          )}
          {live && (
            <p>
              <Link className="next" href={next.href}>
                {next.label}
              </Link>
            </p>
          )}
          {newer && (
            <p>
              <Link href={versionPath(course, newer)}>See version {newer}</Link>
            </p>
          )}
          {!isGuest && (
            <p className="hint">
              Sent by {sent_by ?? "a deleted account"}.
              {state !== "replaced" &&
                ` ${state === "approved" ? "Approved" : "Sent back"} by ${decided_by ?? "a deleted account"}.`}
            </p>
          )}
          {temporalUi() && (
            <p className="hint">
              {state === "replaced" ? "A Temporal workflow waited for a decision." : "A Temporal workflow waited for this decision."} <WorkflowLink id={workflow_id} />
            </p>
          )}
        </div>
      )}
      <section aria-labelledby="content">
        {compared_with ? (
          <h2 id="content">Changes since version {compared_with}</h2>
        ) : (
          <>
            <h2 id="content">{content.title}</h2>
            <p>{content.summary}</p>
          </>
        )}
        {compared_with && !courseChange && !removed.length && shown.length === 0 && <p>Nothing has changed.</p>}
        {shown.map(one => (
          <Lesson key={one.lesson.id} {...one} />
        ))}
        {removed.map((change, i) => (
          <section className="review-lesson" key={i} aria-label={change.title}>
            <h3>
              {change.title} <span className="tag">{kinds.removed}</span>
            </h3>
          </section>
        ))}
        {courseChange && (
          <section className="review-lesson" aria-label={courseChange.title}>
            <h3>
              {courseChange.title} <span className="tag">{kinds.changed}</span>
            </h3>
            <Lines lines={courseChange.lines} />
          </section>
        )}
        {same.length > 0 && (
          <details className="unchanged">
            <summary>{same.length === 1 ? "1 lesson" : `${same.length} lessons`} without changes</summary>
            {same.map(one => (
              <Lesson key={one.lesson.id} {...one} />
            ))}
          </details>
        )}
      </section>
      {state === "waiting" && (
        <section className="card" aria-labelledby="decision">
          <h2 id="decision">Your decision</h2>
          {isGuest ? (
            <p>Usually, another person reviews and approves your changes. In this demo, you do it yourself.</p>
          ) : (
            <>
              <p>Learners see it once an editor approves it. You can do that too.</p>
              <p className="hint">Sent by {sent_by ?? "a deleted account"}.</p>
            </>
          )}
          {temporalUi() && (
            <p className="workflow">
              A Temporal workflow is waiting for your decision. <WorkflowLink id={workflow_id} />
            </p>
          )}
          <DecisionForm course={course} version={number} />
        </section>
      )}
    </main>
  );
}
