"use client";

import { useActionState } from "react";
import { skipToReview } from "../actions";

// Only for a guest of a demo, who has a clock of their own.
export function Skip({ course, quiet }: { course: string; quiet?: boolean }) {
  const [state, submit, pending] = useActionState(skipToReview.bind(null, course), {});
  return (
    <form className="skip" action={submit}>
      <p>What you answered comes back for review later. In this demo, you don&apos;t have to wait.</p>
      <button type="submit" className={quiet ? "quiet" : undefined} disabled={pending}>
        Skip to the next review
      </button>
      <p role="alert">{state.problem}</p>
    </form>
  );
}
