"use client";

import { useRouter } from "next/navigation";
import { useState, useTransition } from "react";
import type { components } from "../../../../../lib/api-types";
import { addToCourse } from "../../../actions";
import { FAILED } from "../../../states";

type Schemas = components["schemas"];
type Props = { course: string; id: string; round: number; lesson: Schemas["SuggestedLesson"] };

// Each sentence with the passage behind it. What the checks flagged is left out, unless the editor
// decides that it is right.
export function KeepForm({ course, id, round, lesson: { blocks, questions } }: Props) {
  const all = blocks.flatMap(block => block.sentences);
  const [sentences, setSentences] = useState(() => all.flatMap(s => (s.number === null || s.flag ? [] : [s.number])));
  const [asked, setAsked] = useState(() => questions.flatMap(q => (q.flag ? [] : [q.number])));
  const router = useRouter();
  const [problem, setProblem] = useState("");
  const [pending, startTransition] = useTransition();
  const flags = [...all, ...questions].filter(part => part.flag).length;
  const toggle = (list: number[], number: number) =>
    list.includes(number) ? list.filter(other => other !== number) : [...list, number];

  return (
    <form
      onSubmit={event => {
        event.preventDefault();
        startTransition(async () => {
          const reply = await addToCourse(course, id, { round, sentences, questions: asked }).catch(() => FAILED);
          if ("next" in reply) router.push(reply.next);
          else setProblem(reply.problem);
        });
      }}
    >
      <section aria-labelledby="sentences">
        <h2 id="sentences">Choose what to keep</h2>
        <p>
          {flags === 0
            ? "The checks found nothing wrong. Read it before you add it."
            : `${flags === 1 ? "One part needs" : `${flags} parts need`} your judgment, and ${flags === 1 ? "is" : "are"} left out unless you tick ${flags === 1 ? "it" : "them"}.`}
        </p>
        {blocks.map((block, i) =>
          block.kind === "heading" ? (
            <h3 key={i}>{block.sentences.map(sentence => sentence.text).join(" ")}</h3>
          ) : (
            <ul className="keep" key={i}>
              {block.sentences.map(({ number, text, quote, flag }) => (
                <li
                  key={number}
                  // Without a source, the link at the top of the page can lead here and move focus.
                  id={quote ? undefined : `sentence-${number}`}
                  tabIndex={quote ? undefined : -1}
                  data-flag={!!flag || undefined}
                  data-unsourced={!quote || undefined}
                >
                  {!quote && <p className="unsourced">Not in the source. These are the AI&apos;s own words.</p>}
                  <label>
                    <input
                      type="checkbox"
                      checked={sentences.includes(number!)}
                      onChange={() => setSentences(toggle(sentences, number!))}
                    />
                    {text}
                  </label>
                  {flag && <p className="flag">Check this: {flag}</p>}
                  {quote && <p className="hint">Source: “{quote}”</p>}
                </li>
              ))}
            </ul>
          ),
        )}
      </section>
      <section aria-labelledby="questions">
        <h2 id="questions">Questions</h2>
        <ul className="keep">
          {questions.map(({ number, prompt, quote, choices, flag }) => (
            <li key={number} data-flag={!!flag || undefined}>
              <label>
                <input type="checkbox" checked={asked.includes(number)} onChange={() => setAsked(toggle(asked, number))} />
                {prompt}
              </label>
              {flag && <p className="flag">Check this: {flag}</p>}
              <ul className="answers">
                {choices.map((choice, i) => (
                  <li key={i}>
                    <strong className={choice.correct ? "done" : undefined}>{choice.correct ? "Right" : "Wrong"}:</strong>{" "}
                    {choice.text}
                    <span>{choice.why}</span>
                  </li>
                ))}
              </ul>
              {quote && <p className="hint">Source: “{quote}”</p>}
            </li>
          ))}
        </ul>
      </section>
      <button type="submit" disabled={pending || sentences.length === 0}>
        Add to the course
      </button>
      <p className="hint">You can edit it there. Learners see nothing until a version is approved.</p>
      <p role="alert">{problem}</p>
    </form>
  );
}
