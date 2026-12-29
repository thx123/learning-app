"use client";

import Link from "next/link";
import { useEffect, useRef, useState, useTransition, type ReactNode } from "react";
import type { components } from "../../../lib/api-types";
import { findChanges, move, removeAt, type Edited, type EditedLesson } from "../../../lib/draft";
import { aiPath, coursePath, editLessonPath, suggestionPath, versionPath } from "../../../lib/paths";
import { findPlace, judge, SUMMARY, TITLE } from "../../../lib/review";
import { sendForReview, takeDown } from "../actions";
import { FAILED, isWorking, states, suggestionStates } from "../states";
import { Refresher } from "./refresher";
import { SaveStatus } from "./save-status";
import { ReviewButton, StandingCard } from "./standing-card";
import { useDraft, type Draft } from "./use-draft";

type Version = components["schemas"]["VersionOut"];

type Props = {
  draft: Draft;
  live?: Version; // what learners see
  returned?: Version; // The newest version, if it was sent back.
};

export function Editor({ draft: opened, live, returned }: Props) {
  const { content, draft, status, isLeaving, edit, save, say, leave, addLesson } = useDraft(opened);
  const { id, problems, versions, suggestions, published } = draft;
  const [tooEarly, setTooEarly] = useState(0); // How often it was sent before it was finished.
  const problemList = useRef<HTMLParagraphElement>(null);
  const lessonsHeading = useRef<HTMLHeadingElement>(null);
  const changes = live && findChanges(live.content, draft.content);
  const { state, next, canReview } = judge(draft, returned);
  const waiting = state === "waiting" ? versions[0]?.number : undefined;
  const place = next === "edit" && returned ? findPlace(returned, draft.content) : undefined;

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
        say("Fix what is listed first.");
        return;
      }
      if (!judge(saved, returned).canReview) {
        say("There is nothing new to review.");
        return;
      }
      const reply = await sendForReview(id, saved.revision).catch(() => FAILED);
      if ("number" in reply) return versionPath(id, reply.number);
      say(reply.problem);
    });

  useEffect(() => {
    if (tooEarly) problemList.current?.focus();
  }, [tooEarly]);

  // From a version that was sent back, whose note is about this field.
  useEffect(() => {
    const field = location.hash.slice(1);
    if (field === TITLE || field === SUMMARY) openField(field);
  }, []);

  return (
    <main className="narrow">
      <header>
        <h1>{content.title || "Untitled"}</h1>
      </header>
      <StandingCard>
        <Standing draft={draft} returned={returned} live={live?.number} changes={changes?.text}>
          <SaveStatus {...status} />
        </Standing>
        {problems.length > 0 && (
          <div className="missing">
            <p ref={problemList} tabIndex={-1}>
              Before you can review {waiting ? "them" : "it"}:
            </p>
            <ul>
              {problems.map(problem => (
                <li key={problem}>
                  <Problem draft={draft} text={problem} />
                </li>
              ))}
            </ul>
          </div>
        )}
        <div className="row">
          {published && (
            <Link className="next quiet" href={coursePath(id)}>
              See the course
            </Link>
          )}
          {waiting && (
            <Link className={next === "decide" ? "next" : "next quiet"} href={versionPath(id, waiting)}>
              Review version {waiting}
            </Link>
          )}
          {place?.lesson && (
            <Link className="next" href={editLessonPath(id, place.lesson)}>
              {place.label}
            </Link>
          )}
          {place?.field && (
            <button type="button" onClick={() => openField(place.field)}>
              {place.label}
            </button>
          )}
          {/* The last one, so that nothing next to it moves when it comes and goes. */}
          <ReviewButton canReview={canReview} isLeaving={isLeaving} onReview={review}>
            {waiting ? "Review latest changes" : published ? "Review changes" : "Review course"}
          </ReviewButton>
        </div>
      </StandingCard>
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
                    {name} {mark && <span className="tag">{mark}</span>}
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
                <Link className={next === "ai" ? "next" : "next quiet"} href={aiPath(id)}>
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

type StandingProps = Pick<Props, "draft" | "returned"> & { live?: number; changes?: string; children: ReactNode };

function Standing({ draft, returned, live, changes, children }: StandingProps) {
  const { published, unsent, versions } = draft;
  const [latest] = versions;
  const { state, canReview, isUnchanged } = judge(draft, returned);
  let heading = published ? "Changes to publish" : "Not published";
  let text = published ? `${changes} Learners still see version ${live}.` : "Only editors see this course.";
  if (state === "live") {
    heading = "What learners see";
    text = `Published. Learners see version ${live}.`;
  } else if (latest?.state === "waiting") {
    heading = `Version ${latest.number} is waiting for a review`;
    if (unsent) text = "It doesn't have your latest changes.";
    if (canReview) text += ` Reviewing them makes version ${latest.number + 1}, which replaces it.`;
  } else if (latest?.state === "returned") {
    heading = `Version ${latest.number} was sent back`;
    text = `“${latest.note}” ${isUnchanged ? "Change it below, then review it again." : text}`;
  } else if (latest?.state === "approved" && !published) {
    text += " Approving a new version shows it to learners again.";
  }
  return (
    <>
      <div className="heading">
        <h2>{heading}</h2>
        {children}
      </div>
      <p>{text}</p>
    </>
  );
}

function openField(id: string) {
  const field = document.getElementById(id);
  field?.closest("details")?.setAttribute("open", "");
  field?.focus();
}

const fields: Record<string, string> = { "The course needs a title.": TITLE, "The course needs a summary.": SUMMARY };

// Leads to where it can be fixed. The API names a lesson by its place.
function Problem({ draft: { id, content }, text }: { draft: Draft; text: string }) {
  const lesson = content.lessons[Number(/^Lesson (\d+)/.exec(text)?.[1]) - 1];
  if (lesson?.id) return <Link href={editLessonPath(id, lesson.id)}>{text}</Link>;
  const field = fields[text];
  if (!field) return text;
  return (
    <button type="button" className="as-link" onClick={() => openField(field)}>
      {text}
    </button>
  );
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
          <input
            id={TITLE}
            value={title}
            maxLength={300}
            onChange={event => onChange({ ...content, title: event.target.value })}
          />
        </label>
        <label>
          Course summary
          <input
            id={SUMMARY}
            value={summary}
            maxLength={300}
            onChange={event => onChange({ ...content, summary: event.target.value })}
          />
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
