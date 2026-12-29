"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useEffect, useEffectEvent, useRef, useState, useTransition } from "react";
import type { components } from "../../../lib/api-types";
import {
  emptyLesson,
  move,
  removeAt,
  replaceAt,
  startEditing,
  takeIds,
  toContent,
  type Edited,
  type EditedLesson,
} from "../../../lib/draft";
import { aiPath, coursePath, suggestionPath, versionPath } from "../../../lib/paths";
import { saveDraft, sendForReview, takeDown } from "../actions";
import { FAILED, isWorking, states, suggestionStates } from "../states";
import { Refresher } from "./refresher";
import { LessonFields } from "./lesson-fields";
import { Preview } from "./preview";

type Draft = components["schemas"]["DraftOut"];

const AUTOSAVE = 1_500; // milliseconds

export function Editor({ draft, open, isGuest }: { draft: Draft; open?: string; isGuest: boolean }) {
  const router = useRouter();
  const [content, setContent] = useState(() => startEditing(draft.content));
  const [saved, setSaved] = useState(draft); // What the API last said.
  const [isChanged, setChanged] = useState(false);
  const [isSending, setSending] = useState(false);
  const [chosen, setChosen] = useState((content.lessons.find(lesson => lesson.id === open) ?? content.lessons[0])?.key);
  const [message, setMessage] = useState("");
  const [tooEarly, setTooEarly] = useState(0); // How often it was sent before it was finished.
  const problemList = useRef<HTMLElement>(null);
  const bar = useRef<HTMLDivElement>(null);
  const changed = useRef<Element>(null); // The field that was changed last. Safari doesn't focus a clicked choice.
  const [pending, startTransition] = useTransition();
  // The same as the states above, for code that runs after a wait.
  const latest = useRef({ content, stored: content, draft });
  const saving = useRef<Promise<boolean>>(Promise.resolve(true));

  function edit(next: Edited) {
    latest.current.content = next;
    setContent(next);
    setChanged(true);
    setMessage("");
  }
  const editLessons = (lessons: EditedLesson[]) => edit({ ...content, lessons });

  // One at a time, because each save starts from the revision that the one before it made. Answers
  // whether everything is saved now.
  function save(): Promise<boolean> {
    saving.current = saving.current.then(saveNow);
    return saving.current;
  }

  async function saveNow(): Promise<boolean> {
    const now = latest.current;
    const sent = now.content;
    if (sent === now.stored) return true;
    const reply = await saveDraft(draft.id, now.draft.revision, toContent(sent)).catch(() => FAILED);
    if ("problem" in reply) {
      setMessage(reply.problem);
      return false;
    }
    const isLatest = now.content === sent; // More may have been typed meanwhile.
    now.draft = reply;
    now.content = takeIds(now.content, sent, reply.content);
    if (isLatest) now.stored = now.content;
    setSaved(reply);
    setContent(now.content);
    setChanged(!isLatest);
    if (isLatest) setMessage(reply.unsent ? "Saved. To publish it, send it for review." : "Saved.");
    return isLatest;
  }

  const onSave = () =>
    startTransition(async () => {
      await save();
    });

  // The fields are locked meanwhile, so that what is sent is what the editor sees.
  const onSend = () => {
    setSending(true);
    startTransition(async () => {
      const problem = await send();
      if (!problem) return;
      setMessage(problem);
      setSending(false);
    });
  };

  async function send(): Promise<string | undefined> {
    if (!(await save())) return "Your changes aren't saved, so nothing was sent. Try again.";
    const { problems, revision } = latest.current.draft;
    if (problems.length) {
      setTooEarly(count => count + 1);
      return "Fix what is listed above first.";
    }
    const reply = await sendForReview(draft.id, revision).catch(() => FAILED);
    if ("problem" in reply) return reply.problem;
    router.push(versionPath(draft.id, reply.number));
  }

  // The list is at the top of a long page, and the button at the bottom of the window.
  useEffect(() => {
    if (tooEarly) problemList.current?.focus();
  }, [tooEarly]);

  // Saves by itself after a short pause. After a problem it waits for the next change, instead of
  // trying forever.
  const saveSoon = useEffectEvent(onSave);
  useEffect(() => {
    if (!isChanged || pending || message) return;
    const timer = setTimeout(() => saveSoon(), AUTOSAVE);
    return () => clearTimeout(timer);
  }, [content, isChanged, pending, message]);

  // Closing the page asks first. A link in the app saves first, and stays here if that fails.
  const follow = useEffectEvent((address: string) =>
    startTransition(async () => {
      if (await save()) router.push(address);
    }),
  );
  useEffect(() => {
    if (!isChanged) return;
    const warn = (event: BeforeUnloadEvent) => event.preventDefault();
    const saveFirst = (event: MouseEvent) => {
      const link = event.target instanceof Element && event.target.closest("a");
      if (!link || link.target || link.origin !== location.origin) return;
      if (event.button || event.metaKey || event.ctrlKey || event.shiftKey || event.altKey) return;
      event.preventDefault(); // Next.js then leaves the click alone.
      follow(link.pathname + link.search);
    };
    addEventListener("beforeunload", warn);
    document.addEventListener("click", saveFirst, { capture: true });
    return () => {
      removeEventListener("beforeunload", warn);
      document.removeEventListener("click", saveFirst, { capture: true });
    };
  }, [isChanged]);

  const index = content.lessons.findIndex(lesson => lesson.key === chosen);
  const lesson = content.lessons[index];
  const hasNews = isChanged || saved.unsent; // Something that learners, or the reviewer, don't have yet.
  const canPublish = saved.unsent && saved.problems.length === 0;

  // The bar appears with the first change, and could cover the choice that someone just clicked.
  useEffect(() => {
    if (!hasNews || !changed.current || !bar.current) return;
    const isCovered = changed.current.getBoundingClientRect().bottom > bar.current.getBoundingClientRect().top;
    if (isCovered) changed.current.scrollIntoView({ block: "nearest" });
  }, [hasNews]);

  // What a demo is about, until the guest has done it.
  const showsNextStep = isGuest && content.lessons.length < 2 && draft.suggestions.length === 0;

  return (
    <main>
      <header>
        <h1>{content.title || "Untitled"}</h1>
        <Standing draft={draft} unsent={saved.unsent} />
      </header>
      {showsNextStep && (
        <section className="card" aria-labelledby="next-step">
          <h2 id="next-step">Let AI draft a lesson</h2>
          <p>An expert&apos;s notes are ready for it. You check what it writes before it goes into the course.</p>
          <Link className={canPublish ? "next quiet" : "next"} href={aiPath(draft.id)}>
            Draft a lesson with AI
          </Link>
        </section>
      )}
      {saved.problems.length > 0 && (
        <details className="card" open>
          <summary ref={problemList}>Before it can be reviewed: {saved.problems.length}</summary>
          <ul>
            {saved.problems.map(problem => (
              <li key={problem}>{problem}</li>
            ))}
          </ul>
        </details>
      )}
      <div className="panes" inert={isSending} onChange={event => (changed.current = event.target as Element)}>
        <div>
          <section className="fields" aria-labelledby="course">
            <h2 id="course">Course</h2>
            <label>
              Course title
              <input
                value={content.title}
                maxLength={300}
                onChange={event => edit({ ...content, title: event.target.value })}
              />
            </label>
            <label>
              Course summary
              <input
                value={content.summary}
                maxLength={300}
                onChange={event => edit({ ...content, summary: event.target.value })}
              />
            </label>
          </section>
          <section aria-labelledby="lessons">
            <h2 id="lessons">Lessons</h2>
            <ol className="outline">
              {content.lessons.map((item, i) => {
                const name = item.title || `Lesson ${i + 1}`;
                return (
                  <li key={item.key}>
                    <button
                      type="button"
                      className="quiet name"
                      aria-pressed={item.key === chosen}
                      onClick={() => setChosen(item.key)}
                    >
                      {name}
                    </button>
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
                        const rest = removeAt(content.lessons, i);
                        editLessons(rest);
                        if (item.key === chosen) setChosen(rest[Math.min(i, rest.length - 1)]?.key);
                      }}
                    >
                      ✕
                    </button>
                  </li>
                );
              })}
            </ol>
            <div className="row">
              <button
                type="button"
                className="quiet"
                disabled={content.lessons.length >= 30}
                onClick={() => {
                  const added = emptyLesson();
                  editLessons([...content.lessons, added]);
                  setChosen(added.key);
                }}
              >
                Add a lesson
              </button>
              {content.lessons.length < 30 && !showsNextStep && (
                <Link className="next quiet" href={aiPath(draft.id)}>
                  Draft a lesson with AI
                </Link>
              )}
            </div>
            {/* From the page and not from the last save, so that a refresh shows how far AI is. */}
            {draft.suggestions.some(({ state }) => isWorking(state)) && <Refresher />}
            {draft.suggestions.length > 0 && (
              <ul className="lessons plain" aria-label="Lessons from AI">
                {draft.suggestions.map(({ id, title, state }) => (
                  <li key={id}>
                    <Link href={suggestionPath(draft.id, id)}>{title || "A new lesson"}</Link>
                    <span>{suggestionStates[state]}</span>
                  </li>
                ))}
              </ul>
            )}
          </section>
          {lesson && (
            <LessonFields
              key={lesson.key}
              lesson={lesson}
              onChange={changed => editLessons(replaceAt(content.lessons, index, changed))}
            />
          )}
        </div>
        {lesson && <Preview key={lesson.key} lesson={lesson} />}
      </div>
      <History draft={draft} />
      {/* Last on the page, so that nothing moves when the buttons appear. It stays at the bottom of the window. */}
      <div className="save" ref={bar}>
        <p role="status">
          {message || (isChanged ? "You have changes that aren't saved." : saved.unsent ? "Not published yet." : "")}
        </p>
        {hasNews && (
          <div className="row">
            <button type="button" onClick={onSave} disabled={pending || !isChanged}>
              Save
            </button>
            <button type="button" className={canPublish ? undefined : "quiet"} onClick={onSend} disabled={pending}>
              Send for review
            </button>
          </div>
        )}
      </div>
    </main>
  );
}

// Where the course is on its way to learners, and what to do next.
function Standing({ draft: { id, versions, published }, unsent }: { draft: Draft; unsent: boolean }) {
  const waiting = versions.find(({ state }) => state === "waiting")?.number;
  let text = "Not published. Only editors see this. To publish it, send it for review.";
  if (waiting) {
    text = `Version ${waiting} is waiting for a review.`;
    if (unsent) text += " It doesn't have your latest changes. To include them, send it for review again.";
  } else if (published) {
    text = unsent
      ? "Learners don't see your latest changes yet. To publish them, send the course for review."
      : "Published. Learners see exactly this. Change anything below, then send it for review.";
  }
  return (
    <p>
      {text} {waiting && <Link href={versionPath(id, waiting)}>Review version {waiting}</Link>}{" "}
      {published && <Link href={coursePath(id)}>See the course</Link>}
    </p>
  );
}

function History({ draft: { id, versions, published } }: { draft: Draft }) {
  const [problem, setProblem] = useState<string>();
  const [pending, startTransition] = useTransition();
  if (versions.length === 0) return null;
  return (
    <section aria-labelledby="versions">
      <h2 id="versions">Versions</h2>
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
    </section>
  );
}
