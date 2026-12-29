"use client";

import { useState, type FormEvent } from "react";
import { labLink, type Exercise } from "../lib/exercise";
import { InlineCode } from "./inline-code";

export function FirstExercise({ exercise }: { exercise: Exercise }) {
  const { id, title, hint, code, choices, answer, why } = exercise;
  const [chosen, setChosen] = useState<string>();
  const [checked, setChecked] = useState<string>();
  const solved = checked === answer;

  function check(event: FormEvent) {
    event.preventDefault();
    setChecked(chosen);
  }

  return (
    <section className="exercise" aria-labelledby="exercise">
      <h3 id="exercise">{title}</h3>
      <pre>
        <code>{code}</code>
      </pre>
      <form onSubmit={check}>
        <fieldset disabled={solved}>
          <legend>What does this print?</legend>
          {choices.map(choice => (
            <label key={choice} data-result={choice === checked ? (solved ? "right" : "wrong") : undefined}>
              <input
                type="radio"
                name="choice"
                value={choice}
                checked={choice === chosen}
                onChange={() => {
                  setChosen(choice);
                  setChecked(undefined);
                }}
              />
              <code>{choice}</code>
            </label>
          ))}
        </fieldset>
        {!solved && (
          <button type="submit" disabled={!chosen}>
            Check
          </button>
        )}
      </form>
      <div role="status">
        {solved && (
          <p>
            <strong>Right.</strong> <InlineCode text={why} />
          </p>
        )}
        {checked && !solved && (
          <p>
            <strong>Not quite.</strong> <InlineCode text={hint} />
          </p>
        )}
      </div>
      {solved && (
        <a className="next" href={labLink(`practice/${id}/2`)}>
          Try a variation in Python Lab
        </a>
      )}
    </section>
  );
}
