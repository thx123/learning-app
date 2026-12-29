"use client";

import Link from "next/link";
import { useEffect, useRef, useState, useTransition, type ReactNode } from "react";
import type { components } from "../../../lib/api-types";
import { findChanges, move, removeAt, type Edited, type EditedLesson } from "../../../lib/draft";
import { aiPath, coursePath, editLessonPath, suggestionPath, versionPath } from "../../../lib/paths";
import { sendForReview, takeDown } from "../actions";
import { FAILED, isWorking, states, suggestionStates } from "../states";
import { Refresher } from "./refresher";
import { SaveStatus } from "./save-status";
import { useDraft, type Draft } from "./use-draft";

type Live = Pick<components["schemas"]["VersionOut"], "number" | "content">; // what learners see

export function Editor({ draft: opened, live }: { draft: Draft; live?: Live }) {
  const { content, draft, status, isLeaving, edit, save, say, leave, addLesson } = useDraft(opened);
  const { id, problems, versions, suggestions, published, unsent } = draft;
  const [tooEarly, setTooEarly] = useState(0); // How often it was sent before it was finished.
  const problemList = useRef<HTMLElement>(null);
  const lessonsHeading = useRef<HTMLHeadingElement>(null);
  const waiting = versions.find(({ state }) => state === "waiting")?.number;
  const changes = live && findChanges(live.content, draft.content);
  // The page has one blue button. Without anything to review, it is the one for AI.
  const canReview = published || waiting ? unsent : content.lessons.length > 0;
  const offersAi = !canReview && !waiting;

  // Moving and removing are done with one click, so they don't wait for a pause.
  const editLessons = (lessons: EditedLesson[]) => {
    edit({ ...content, lessons });
    save();
  };

  const review = () =>
    leave(async () => {
      const saved = await save();
      if (!saved) return;
      if (saved.problems.length) {
        setTooEarly(count => count + 1);
        say("Fix what is listed below first.");
        return;
      }
      const reply = await sendForReview(id, saved.revision).catch(() => FAILED);
      if ("number" in reply) return versionPath(id, reply.number);
      say(reply.problem);
    });

  useEffect(() => {
    if (tooEarly) problemList.current?.focus();
  }, [tooEarly]);

  return (
    <main className="narrow">
      <header>
        <h1>{content.title || "Untitled"}</h1>
      </header>
      <section className="card standing" aria-label="What learners see">
        <Standing draft={draft} live={live?.number} changes={changes?.text}>
          <SaveStatus {...status} />
        </Standing>
        <div className="row">
          {unsent && (
            <button type="button" className={canReview ? undefined : "quiet"} onClick={review} disabled={isLeaving}>
              {published ? "Review changes" : "Review course"}
            </button>
          )}
          {waiting && (
            <Link className={canReview ? "next quiet" : "next"} href={versionPath(id, waiting)}>
              Review version {waiting}
            </Link>
          )}
          {published && (
            <Link className="next quiet" href={coursePath(id)}>
              See the course
            </Link>
          )}
        </div>
      </section>
      {problems.length > 0 && (
        <details className="card" open>
          <summary ref={problemList}>Before it can be reviewed: {problems.length}</summary>
          <ul>
            {problems.map(problem => (
              <li key={problem}>
                <ProblemLink draft={draft} problem={problem} />
              </li>
            ))}
          </ul>
        </details>
      )}
      <div inert={isLeaving}>
        <section aria-labelledby="lessons">
          <h2 id="lessons" ref={lessonsHeading} tabIndex={-1}>
            Lessons
          </h2>
          <ol className="outline">
            {content.lessons.map((lesson, i) => {
              const name = lesson.title || `Lesson ${i + 1}`;
              const mark = changes?.marks.get(lesson.id);
              return (
                <li key={lesson.key}>
                  <span className="name">
                    {name} {mark && <span className="mark">{mark}</span>}
                  </span>
                  <span className="row">
                    <Link className="next quiet" href={editLessonPath(id, lesson.id)} aria-label={`Edit ${name}`}>
                      Edit
                    </Link>
                    <button
                      type="button"
                      className="quiet"
                      aria-label={`Move ${name} up`}
                      disabled={i === 0}
                      onClick={() => editLessons(move(content.lessons, i, i - 1))}
                    >
                      ↑
                    </button>
                    <button
                      type="button"
                      className="quiet"
                      aria-label={`Move ${name} down`}
                      disabled={i === content.lessons.length - 1}
                      onClick={() => editLessons(move(content.lessons, i, i + 1))}
                    >
                      ↓
                    </button>
                    <button
                      type="button"
                      className="quiet"
                      aria-label={`Remove ${name}`}
                      onClick={() => {
                        if (!confirm(`Remove "${name}" and its questions?`)) return;
                        editLessons(removeAt(content.lessons, i));
                        lessonsHeading.current?.focus(); // The button is gone.
                      }}
                    >
                      ✕
                    </button>
                  </span>
                </li>
              );
            })}
          </ol>
          {content.lessons.length < 30 && (
            <>
              <div className="row">
                <Link className={offersAi ? "next" : "next quiet"} href={aiPath(id)}>
                  Draft a lesson with AI
                </Link>
                <button type="button" className="quiet" onClick={addLesson}>
                  Write a lesson
                </button>
              </div>
              <p className="hint">AI drafts a lesson from an expert&apos;s notes. You choose what goes into the course.</p>
            </>
          )}
          {suggestions.some(({ state }) => isWorking(state)) && <Refresher />}
          {suggestions.length > 0 && (
            <ul className="lessons plain" aria-label="Lessons from AI">
              {suggestions.map(({ id: suggestion, title, state }) => (
                <li key={suggestion}>
                  <Link href={suggestionPath(id, suggestion)}>{title || "A new lesson"}</Link>
                  <span>{suggestionStates[state]}</span>
                </li>
              ))}
            </ul>
          )}
        </section>
        <CourseFields content={content} problem={status.isChanged ? status.problem : ""} onChange={edit} />
      </div>
      <History draft={draft} />
    </main>
  );
}

// Where the course is on its way to learners.
type StandingProps = { draft: Draft; live?: number; changes?: string; children: ReactNode };

function Standing({ draft: { versions, published, unsent }, live, changes, children }: StandingProps) {
  const [latest] = versions;
  const isWaiting = latest?.state === "waiting";
  const isLive = published && !unsent && !isWaiting;
  let heading = "Not published";
  if (isLive) heading = "What learners see";
  else if (isWaiting) heading = `Version ${latest.number} is waiting for a review`;
  else if (published) heading = "Changes to publish";
  return (
    <>
      <div className="heading">
        <h2>{heading}</h2>
        {children}
      </div>
      {isLive ? (
        <p>Published. Learners see version {live}.</p>
      ) : (
        <p>
          {isWaiting && unsent && "It doesn't have your latest changes. "}
          {latest?.state === "returned" && `Version ${latest.number} was sent back: “${latest.note}” `}
          {published ? `${changes} Learners still see version ${live}.` : "Only editors see this course."}
        </p>
      )}
    </>
  );
}

// The API names a lesson by its place.
function ProblemLink({ draft: { id, content }, problem }: { draft: Draft; problem: string }) {
  const lesson = content.lessons[Number(/^Lesson (\d+)/.exec(problem)?.[1]) - 1];
  return lesson?.id ? <Link href={editLessonPath(id, lesson.id)}>{problem}</Link> : problem;
}

type FieldsProps = { content: Edited; problem: string; onChange: (content: Edited) => void };

function CourseFields({ content, problem, onChange }: FieldsProps) {
  const { title, summary } = content;
  const [isOpen] = useState(!title || !summary); // As it was at first, so that it doesn't close while someone types.
  return (
    <details className="card" open={isOpen}>
      <summary>Course title and summary</summary>
      <div className="fields">
        <label>
          Course title
          <input value={title} maxLength={300} onChange={event => onChange({ ...content, title: event.target.value })} />
        </label>
        <label>
          Course summary
          <input value={summary} maxLength={300} onChange={event => onChange({ ...content, summary: event.target.value })} />
        </label>
        {/* Also at the top of the page, which may be out of sight. */}
        {problem && <p className="problem">Not saved. {problem}</p>}
      </div>
    </details>
  );
}

function History({ draft: { id, versions, published } }: { draft: Draft }) {
  const [problem, setProblem] = useState<string>();
  const [pending, startTransition] = useTransition();
  if (versions.length === 0) return null;
  return (
    <details className="card">
      <summary>Versions ({versions.length})</summary>
      <ul className="lessons plain">
        {versions.map(({ number, state, note }) => (
          <li key={number}>
            <Link href={versionPath(id, number)}>Version {number}</Link>
            <span>{states[state]}</span>
            {note && <span>“{note}”</span>}
          </li>
        ))}
      </ul>
      {published && (
        <p>
          <button
            type="button"
            className="quiet"
            disabled={pending}
            onClick={() => {
              if (!confirm("Hide this course from learners now? Approving another version shows it again.")) return;
              startTransition(async () => setProblem((await takeDown(id)).problem));
            }}
          >
            Take the course down
          </button>
        </p>
      )}
      <p role="alert">{problem}</p>
    </details>
  );
}
