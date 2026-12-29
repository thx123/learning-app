"use client";

import { useRouter } from "next/navigation";
import { useEffect, useEffectEvent, useRef, useState } from "react";
import type { components } from "../../../lib/api-types";
import { emptyLesson, startEditing, takeIds, toContent, type Edited } from "../../../lib/draft";
import { editLessonPath } from "../../../lib/paths";
import { saveDraft } from "../actions";
import { FAILED } from "../states";

export type Draft = components["schemas"]["DraftOut"];

const AUTOSAVE = 1_500; // milliseconds

type Work = {
  content: Edited; // what is on the page
  stored: Edited; // The same object as the content once everything is saved.
  draft: Draft; // what the API last said
};

const begin = (draft: Draft): Work => {
  const content = startEditing(draft.content);
  return { content, stored: content, draft };
};

// The browser's Back button can't wait for a save. So the page that someone left hands over its work
// here, by course, and the next page about that course goes on with it. Only ever filled in the browser.
const handedOver = new Map<string, Promise<{ work: Work; problem: string }>>();

/** A course while an editor changes it. It saves itself, on the course's page and on a lesson's. */
export function useDraft(draft: Draft) {
  const router = useRouter();
  const [work, setWork] = useState(() => begin(draft));
  const [problem, setProblem] = useState("");
  const [wasSaved, setWasSaved] = useState(false);
  const [isLeaving, setLeaving] = useState(false);
  // The same as the states above, for code that runs after a wait.
  const latest = useRef({ work, problem });
  const saving = useRef<Promise<Draft | undefined>>(Promise.resolve(undefined));
  const isChanged = work.content !== work.stored;

  function show(next: Work) {
    latest.current.work = next;
    setWork(next);
  }

  function say(text: string) {
    latest.current.problem = text;
    setProblem(text);
  }

  const change = (content: Edited) => show({ ...latest.current.work, content });

  function edit(content: Edited) {
    change(content);
    say("");
  }

  // One at a time, because each save starts from the revision that the one before it made. Answers
  // what is saved now, or nothing if that isn't everything.
  function save(): Promise<Draft | undefined> {
    saving.current = saving.current.then(saveNow);
    return saving.current;
  }

  async function saveNow(): Promise<Draft | undefined> {
    const sent = latest.current.work;
    if (sent.content === sent.stored) return sent.draft;
    say("");
    const reply = await saveDraft(draft.id, sent.draft.revision, toContent(sent.content)).catch(() => FAILED);
    if ("problem" in reply) {
      say(reply.problem);
      return undefined;
    }
    const now = latest.current.work.content;
    const isLatest = now === sent.content; // More may have been typed meanwhile.
    const content = takeIds(now, sent.content, reply.content);
    show({ content, stored: isLatest ? content : sent.content, draft: reply });
    setWasSaved(true);
    return isLatest ? reply : undefined;
  }

  // Locks the page, so that what is saved is what the editor sees, and then goes to the address that
  // `find` answers. Stays here if there is none.
  async function leave(find: () => Promise<string | undefined>) {
    setLeaving(true);
    const address = await find();
    if (address) router.push(address);
    else setLeaving(false);
  }

  // A link in the app saves first, and stays here if that fails.
  const follow = (address: string) => leave(async () => ((await save()) ? address : undefined));

  // A new lesson has no address until the API has given it an id.
  const addLesson = () =>
    leave(async () => {
      const before = latest.current.work.content;
      change({ ...before, lessons: [...before.lessons, emptyLesson()] });
      const id = (await save())?.content.lessons.at(-1)?.id;
      if (id) return editLessonPath(draft.id, id);
      change(before);
    });

  // Saves by itself after a short pause. After a problem it waits for the next change, instead of
  // trying forever.
  const saveSoon = useEffectEvent(save);
  useEffect(() => {
    if (!isChanged || problem) return;
    const timer = setTimeout(() => saveSoon(), AUTOSAVE);
    return () => clearTimeout(timer);
  }, [work.content, isChanged, problem]);

  // The page can be older than the course: the browser keeps pages for its Back button. What
  // someone is changing here stays, and the API then says if it is too old.
  const catchUp = useEffectEvent(() => {
    const { content, stored, draft: known } = latest.current.work;
    if (draft.revision > known.revision && content === stored) show(begin(draft));
    // The same content, but it may be news that the course was taken down, or what a reviewer decided.
    else if (draft.revision === known.revision) show({ ...latest.current.work, draft });
  });
  useEffect(() => catchUp(), [draft]);

  const takeOver = useEffectEvent(async () => {
    const before = handedOver.get(draft.id);
    if (!before) return;
    setLeaving(true); // Until it is clear what to go on with.
    const { work: rest, problem } = await before;
    if (handedOver.get(draft.id) === before) handedOver.delete(draft.id);
    if (problem || rest.draft.revision > latest.current.work.draft.revision) show(rest);
    say(problem);
    setLeaving(false);
  });
  const handOver = useEffectEvent(() => {
    const { content, stored } = latest.current.work;
    if (content === stored) return;
    handedOver.set(draft.id, save().then(() => ({ ...latest.current })));
  });
  useEffect(() => {
    // eslint-disable-next-line react-hooks/set-state-in-effect -- The page is locked before anyone can type.
    takeOver();
    return () => handOver();
  }, []);

  // Closing the page asks first.
  const followLink = useEffectEvent(follow);
  useEffect(() => {
    if (!isChanged) return;
    const warn = (event: BeforeUnloadEvent) => event.preventDefault();
    const saveFirst = (event: MouseEvent) => {
      const link = event.target instanceof Element && event.target.closest("a");
      if (!link || link.target || link.origin !== location.origin) return;
      if (event.button || event.metaKey || event.ctrlKey || event.shiftKey || event.altKey) return;
      event.preventDefault(); // Next.js then leaves the click alone.
      followLink(link.pathname + link.search);
    };
    addEventListener("beforeunload", warn);
    document.addEventListener("click", saveFirst, { capture: true });
    return () => {
      removeEventListener("beforeunload", warn);
      document.removeEventListener("click", saveFirst, { capture: true });
    };
  }, [isChanged]);

  return {
    content: work.content,
    // The newest that is known. The page also hears about AI and reviews, which make no new revision.
    draft: work.draft.revision > draft.revision ? work.draft : draft,
    status: { problem, isChanged, wasSaved, onRetry: save },
    isLeaving,
    edit,
    save,
    say,
    leave,
    follow,
    addLesson,
  };
}
