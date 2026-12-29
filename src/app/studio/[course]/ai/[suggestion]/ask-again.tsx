"use client";

import { useState, useTransition } from "react";
import { askAgain, discardSuggestion } from "../../../actions";
import { FAILED } from "../../../states";

type Props = { course: string; id: string; round: number; notes: string[]; failed: boolean };

export function AskAgain({ course, id, round, notes, failed }: Props) {
  const [prepared] = notes; // Without an AI service, only this change works.
  const [note, setNote] = useState(prepared ?? "");
  const [problem, setProblem] = useState<string>();
  const [pending, startTransition] = useTransition();
  return (
    <form
      className="card fields"
      onSubmit={event => {
        event.preventDefault();
        startTransition(async () => setProblem((await askAgain(course, id, round, note).catch(() => FAILED)).problem));
      }}
    >
      <h2>{failed ? "Try again" : "Ask for another version"}</h2>
      <label>
        What should change?
        <textarea
          rows={2}
          value={note}
          maxLength={1_000}
          required={!failed}
          readOnly={!!prepared}
          onChange={event => setNote(event.target.value)}
        />
      </label>
      <button type="submit" className={failed ? undefined : "quiet"} disabled={pending}>
        {failed ? "Try again" : "Ask AI to change it"}
      </button>
      <p role="alert">{problem}</p>
    </form>
  );
}

export function Discard({ course, id, round }: { course: string; id: string; round: number }) {
  const [problem, setProblem] = useState<string>();
  const [pending, startTransition] = useTransition();
  return (
    <p>
      <button
        type="button"
        className="quiet"
        disabled={pending}
        onClick={() => {
          if (!confirm("Discard this lesson? It can't be brought back.")) return;
          startTransition(async () => setProblem((await discardSuggestion(course, id, round).catch(() => FAILED)).problem));
        }}
      >
        Discard
      </button>
      <span role="alert">{problem}</span>
    </p>
  );
}
