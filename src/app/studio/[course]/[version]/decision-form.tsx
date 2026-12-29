"use client";

import { useActionState, useEffect, useRef, useState } from "react";
import { decide, type Problem } from "../../actions";

export function DecisionForm({ course, version }: { course: string; version: number }) {
  const [state, submit, pending] = useActionState((last: Partial<Problem>, form: FormData) => {
    if (form.get("decision") === "approve") form.delete("note"); // The note is for sending it back.
    return decide(course, version, last, form);
  }, {});
  const [note, setNote] = useState(""); // Kept here, because a form is emptied after each try.
  const sendBack = useRef<HTMLDetailsElement>(null);
  const field = useRef<HTMLTextAreaElement>(null);

  // Sent back without a note: go to where the note belongs.
  useEffect(() => {
    if (state.problem && sendBack.current?.open && !field.current?.value.trim()) field.current?.focus();
  }, [state]);

  return (
    <form className="fields" action={submit}>
      <button type="submit" name="decision" value="approve" disabled={pending}>
        Approve and publish
      </button>
      <details className="send-back" ref={sendBack}>
        <summary>Send back with a note</summary>
        <div className="fields">
          <label>
            Note to the author
            <textarea
              ref={field}
              name="note"
              rows={3}
              maxLength={2_000}
              value={note}
              onChange={event => setNote(event.target.value)}
              aria-describedby="problem"
            />
          </label>
          <button type="submit" name="decision" value="return" className="quiet" disabled={pending}>
            Send back
          </button>
        </div>
      </details>
      <p role="alert" id="problem">
        {state.problem}
      </p>
    </form>
  );
}
