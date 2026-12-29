"use client";

import { useActionState } from "react";
import { decide } from "../../actions";

export function DecisionForm({ course, version }: { course: string; version: number }) {
  const [state, submit, pending] = useActionState(decide.bind(null, course, version), {});
  return (
    <form className="fields" action={submit}>
      <label>
        Note to the author
        <textarea name="note" rows={3} maxLength={2_000} />
      </label>
      <div className="row">
        <button type="submit" name="decision" value="approve" disabled={pending}>
          Approve and publish
        </button>
        <button type="submit" name="decision" value="return" className="quiet" disabled={pending}>
          Send back
        </button>
      </div>
      <p role="alert">{state.problem}</p>
    </form>
  );
}
