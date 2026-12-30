"use client";

import { useState, useTransition, type FormEvent } from "react";
import type { components } from "../../lib/api-types";
import { answer } from "../actions";

type Props = {
  exercise: components["schemas"]["ExerciseOut"];
} & (
  | { page: string; learner?: string; onSolved?: () => void; grade?: undefined } // Who may answer. A guest can only read.
  | { grade: (choice: string) => components["schemas"]["Result"]; page?: undefined; learner?: undefined; onSolved?: undefined } // A preview.
);

export function Quiz({ exercise: { id, prompt, choices, solved }, page, learner, onSolved, grade }: Props) {
  const [chosen, setChosen] = useState<{ id: string; choice: string }>();
  const [reply, setReply] = useState<Awaited<ReturnType<typeof answer>>>();
  const [pending, startTransition] = useTransition();
  const result = reply && "correct" in reply ? reply : undefined;

  const mayAnswer = !!learner || !!grade;

  function check(event: FormEvent) {
    event.preventDefault();
    // Nothing is disabled meanwhile, because that would take the keyboard's place on the page away.
    if (!chosen || pending) return;
    if (grade) return setReply(grade(chosen.choice));
    if (!learner) return;
    startTransition(async () => {
      const reply = await answer(id, { ...chosen, learner }, page);
      setReply(reply);
      if ("correct" in reply && reply.correct) onSolved?.();
    });
  }

  return (
    <form className="exercise" onSubmit={check}>
      <fieldset disabled={!mayAnswer || result?.correct}>
        <legend>{prompt}</legend>
        {choices.map(choice => (
          <label key={choice} data-result={result && choice === chosen?.choice ? (result.correct ? "right" : "wrong") : undefined}>
            <input
              type="radio"
              name={id}
              checked={choice === chosen?.choice}
              onChange={() => {
                if (pending) return; // The reply is about the choice that was sent.
                setChosen({ id: crypto.randomUUID(), choice }); // Trying again sends the same id.
                setReply(undefined);
              }}
            />
            <span>{choice}</span>
          </label>
        ))}
      </fieldset>
      {mayAnswer && !result?.correct && (
        <button type="submit" disabled={!chosen}>
          Check
        </button>
      )}
      <div role="status">
        {result && (
          <p>
            <strong>{result.correct ? "Right." : "Not quite."}</strong> {result.why}
          </p>
        )}
        {reply && "problem" in reply && <p>{reply.problem}</p>}
        {!reply && solved && <p className="done">You solved this before.</p>}
      </div>
    </form>
  );
}
